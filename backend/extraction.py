"""Read local evidence and retain the exact source line for each recognized value."""
import re
import hmac
import secrets
from datetime import datetime
from pathlib import Path
from uuid import uuid4

import pymupdf

MAX_BYTES = 12 * 1024 * 1024
MAX_PAGES = 160
MAX_TEXT = 1_000_000
EPHEMERAL_KEY = secrets.token_bytes(32)
LABELS = {
    "bureau": ["bureau", "credit bureau"],
    "date": ["report date", "date of report", "date of issue", "document date", "date reported in report", "report generation date", "date of request"],
    "borrower": ["borrower", "consumer name", "customer name", "applicant name", "member name of consumer"],
    "coverage_marker": ["coverage", "account coverage"],
    "count": ["total accounts", "number of accounts", "total number of accounts"],
    "lender": ["lender", "lender name", "member name", "institution name", "credit grantor", "credit grantor name", "subscriber name"],
    "identifier": ["account number", "account no", "account no.", "account identifier", "loan number", "account #"],
    "type": ["account type", "loan type", "credit type"],
    "ownership": ["ownership", "account ownership", "ownership indicator"],
    "opened": ["date opened", "date opened/disbursed", "opening date", "date of opening", "open date"],
    "closed": ["date closed", "closing date", "closure date", "date of closure"],
    "reported": ["date reported", "date reported and certified", "last reported date", "date reported/certified"],
    "amount": ["sanctioned amount", "loan amount", "high credit / sanctioned amount", "high credit", "sanctioned loan amount"],
    "limit": ["credit limit"],
    "balance": ["current balance", "outstanding balance", "balance"],
    "overdue": ["amount overdue", "overdue amount", "overdue"],
    "status": ["account status", "status"],
    "settlement": ["settlement status", "written-off and settled status", "written-off status", "written-off/settled status"],
    "payment_history": ["payment history", "monthly payment history", "days past due", "dpd"],
    "enquiry": ["enquiry reference", "enquiry identifier"],
    "enquiry_count": ["total enquiries"],
    "enquiry_coverage": ["enquiry coverage"],
}
ALIASES = {label: key for key, labels in LABELS.items() for label in labels}
HEADER = {"bureau", "date", "borrower", "coverage_marker", "count", "enquiry", "enquiry_count", "enquiry_coverage"}
MARKERS = {"unavailable", "n/a", "na", "-", "--", "unknown", "not reported", "not disclosed", ""}
DATE_KEYS = {"date", "opened", "closed", "reported"}
MONEY_KEYS = {"amount", "limit", "balance", "overdue"}


class InputError(ValueError):
    pass


def normalize(key, raw):
    value = str(raw).strip()
    if value.lower() in MARKERS:
        return None
    if key in DATE_KEYS:
        for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%d-%b-%Y", "%d %b %Y", "%d %B %Y"):
            try:
                return datetime.strptime(value, fmt).date().isoformat()
            except ValueError:
                pass
        return None
    if key in MONEY_KEYS | {"count"}:
        number = re.sub(r"^(?:INR|Rs\.?|₹)\s*", "", value, flags=re.I).replace(",", "")
        if not re.fullmatch(r"-?\d{1,14}(?:\.\d{1,2})?", number):
            return None
        return int(number) if "." not in number else float(number)
    if key == "bureau":
        for name in ("CIBIL", "Experian", "CRIF", "Equifax"):
            if name.casefold() in value.casefold():
                return name
    return value


def mask(value):
    return re.sub(r"\b\d{8,}\b", lambda m: "X" * (len(m[0])-4) + m[0][-4:], value)


def read_pages(data, name):
    suffix = Path(name).suffix.lower()
    if not data or len(data) > MAX_BYTES:
        raise InputError("Provide a nonempty file of at most 12 MiB.")
    if suffix == ".txt":
        if b"\x00" in data or data.startswith(b"%PDF"):
            raise InputError("The file does not contain plain text.")
        try:
            lines = data.decode("utf-8-sig").splitlines()
        except UnicodeDecodeError as exc:
            raise InputError("Text documents must be UTF-8.") from exc
        if len(data) > MAX_TEXT:
            raise InputError("Text document exceeds the extraction limit.")
        return [[(line.strip(), None) for line in lines]], "text"
    if suffix != ".pdf" or not data.startswith(b"%PDF-"):
        raise InputError("Upload a text-based PDF or UTF-8 .txt file.")
    try:
        with pymupdf.open(stream=data, filetype="pdf") as pdf:
            if pdf.needs_pass:
                raise InputError("This PDF is encrypted. Provide an unlocked copy.")
            if not 1 <= len(pdf) <= MAX_PAGES:
                raise InputError("PDF exceeds the supported page limit.")
            pages = []
            total = 0
            for page in pdf:
                lines = []
                for block in page.get_text("dict", flags=pymupdf.TEXTFLAGS_TEXT, sort=True)["blocks"]:
                    for line in block.get("lines", []):
                        line_text = "".join(span["text"] for span in line["spans"]).strip()
                        if line_text:
                            total += len(line_text)
                            if total > MAX_TEXT:
                                raise InputError("PDF exceeds the extraction limit.")
                            lines.append((line_text, list(line["bbox"])))
                pages.append(lines)
            if not any(pages):
                raise InputError("No searchable text found. Provide a text PDF or a locally transcribed copy.")
            return pages, "pdf_text"
    except InputError:
        raise
    except (RuntimeError, ValueError) as exc:
        raise InputError("PDF could not be read. Export a fresh copy.") from exc


def detect_kind(body):
    title = body[:600].lower()
    if re.search(r"credit (?:information )?report|consumer credit profile|cibil report|experian credit", title):
        return "report"
    if re.search(r"no objection|no.dues|closure certificate|\bnoc\b", title):
        return "noc"
    if "receipt" in title:
        return "receipt"
    if "complaint" in title and "confirm" not in title:
        return "complaint"
    if re.search(r"lender|confirm|incorrectly linked|will be removed", title):
        return "lender_letter"
    return "other"


def extract(data: bytes, name: str, identity_key: bytes | None=None) -> dict:
    page_lines, method = read_pages(data, name)
    pages = [{"number": n, "text": mask("\n".join(t for t, _ in lines))}
             for n, lines in enumerate(page_lines, 1)]
    body = "\n".join(p["text"] for p in pages)
    doc = dict(id=uuid4().hex, name=Path(name.replace("\\", "/")).name[:160], kind=detect_kind(body),
               method=method, date=None, bureau=None, borrower=None, coverage="unknown", pages=pages,
               accounts=[], fields=[], enquiries=[], error=None)
    current = {}
    for page_no, lines in enumerate(page_lines, 1):
        skip = False
        for index, (line, box) in enumerate(lines):
            if skip:
                skip = False
                continue
            pair = re.split(r"\s*[:=]\s*|\s{2,}", line, maxsplit=1)
            label = pair[0].lower().strip(" :")
            key = ALIASES.get(label)
            if not key:
                continue
            raw = pair[1].strip() if len(pair) == 2 else ""
            quote = line
            if not raw and index + 1 < len(lines):
                following = lines[index+1][0].strip()
                if following.split(":")[0].lower() not in ALIASES:
                    raw, quote, skip = following, line + "\n" + following, True
            value = normalize(key, raw)
            if isinstance(value, str):
                value = mask(value)
            idx = -1
            if key in HEADER:
                if key == "enquiry":
                    doc["enquiries"].append(value)
                else:
                    if doc.get(key) is not None and doc[key] != value:
                        doc["error"] = "Conflicting report header fields require review."
                    doc[key] = value
            else:
                if key in current and key in {"lender", "identifier"}:
                    doc["accounts"].append(current)
                    current = {}
                current[key] = value
                if key == "identifier" and re.fullmatch(r"\d{8,}",raw):
                    current["identity_tag"] = hmac.digest(identity_key or EPHEMERAL_KEY,raw.encode(),"sha256").hex()
                idx = len(doc["accounts"])
            doc["fields"].append(dict(key=key, value=value, original=mask(raw), page=page_no,
                                      quote=mask(quote), bbox=box, account_index=idx,
                                      method=method,status="extracted" if value is not None else "unknown"))
    if current:
        doc["accounts"].append(current)
    if doc["kind"] == "report":
        doc["enquiries_complete"] = (str(doc.get("enquiry_count","")) == str(len(doc["enquiries"])) and
                                     str(doc.get("enquiry_coverage","")).casefold() == "all enquiries")
        if not doc["bureau"]:
            match = re.search(r"\b(CIBIL|Experian|Equifax|CRIF)\b", body, re.I)
            if match:
                doc["bureau"] = normalize("bureau", match[1])
                page = next(p for p in pages if match[0].casefold() in p["text"].casefold())
                doc["fields"].append(dict(key="bureau",value=doc["bureau"],original=match[0],
                     page=page["number"],quote=match[0],bbox=None,account_index=-1,method=method,status="extracted"))
        refresh_coverage(doc)
    return doc


def refresh_coverage(doc):
    count = doc.get("count")
    rows = doc["accounts"]
    marker = str(doc.get("coverage_marker", "")).lower()
    if count is not None and count != len(rows):
        doc["coverage"] = "incomplete"
        doc["coverage_error"] = "The stated total and parsed account count differ."
    elif any(not a.get("identifier") or not a.get("lender") for a in rows):
        doc["coverage"] = "incomplete"
        doc["coverage_error"] = "An account row lacks an identifier or lender."
    elif marker in {"open accounts", "partial", "incomplete", "open accounts only"}:
        doc["coverage"] = "incomplete"
        doc["coverage_error"] = "Only part of the account history is present."
    elif marker in {"all accounts", "complete", "all accounts including closed"} and count == len(rows):
        doc["coverage"] = "complete"
        doc.pop("coverage_error",None)
    else:
        doc["coverage"] = "unknown"
        doc.pop("coverage_error",None)

