"""Deterministic comparisons. No model output is executed."""
import os
import unicodedata
from datetime import date, timedelta
from rapidfuzz.fuzz import ratio

from .extraction import normalize

RULE_FIELDS = {
    "ACCOUNT_STATUS_EQUALS": "status", "OUTSTANDING_BALANCE_EQUALS": "balance",
    "OVERDUE_AMOUNT_EQUALS": "overdue", "CLOSURE_DATE_EQUALS": "closed",
    "PAYMENT_HISTORY_EQUALS": "payment_history",
}
TYPES = set(RULE_FIELDS) | {"ACCOUNT_MUST_BE_ABSENT", "ACCOUNT_MUST_REMAIN_PRESENT",
        "INCORRECT_ENQUIRY_MUST_BE_ABSENT", "FIELD_MUST_MATCH_VERIFIED_EVIDENCE"}
FIELDS = {"type","ownership","opened","closed","reported","status","amount","limit","balance","overdue","settlement","payment_history"}
POLICY_SOURCE = "https://www.rbi.org.in/scripts/NotificationUser.aspx?Id=12764"


def canon(value):
    text = unicodedata.normalize("NFKC",str(value if value is not None else "")).casefold()
    return "".join(c for c in text if c.isalnum() or unicodedata.category(c).startswith("M"))


def match(origin, accounts, links):
    exact, possible = [], []
    old = canon(origin.get("identifier"))
    for current in accounts:
        new = canon(current.get("identifier"))
        linked = any(canon(link.get("old_identifier")) == old and canon(link.get("new_identifier")) == new
                     for link in links)
        lender = canon(origin.get("lender"))
        other = canon(current.get("lender"))
        same_lender = bool(lender and other and lender == other)
        nearby = same_lender or bool(lender and other and ratio(lender,other) >= 80)
        corroboration = [k for k in ("type","opened","amount","ownership") if origin.get(k) is not None
                         and current.get(k) is not None and canon(origin[k]) == canon(current[k])]
        conflict = any(origin.get(k) and current.get(k) and canon(origin[k]) != canon(current[k])
                       for k in ("opened","ownership"))
        conflict |= bool(origin.get("identity_tag") and current.get("identity_tag")
                         and origin["identity_tag"] != current["identity_tag"])
        if linked or (old and old == new and same_lender and corroboration and not conflict):
            exact.append(current)
        elif (old and new and old[-4:] == new[-4:]) or (nearby and len(corroboration) >= 2):
            possible.append(current)
    if len(exact) == 1:
        return exact[0], False
    return None, bool(exact or possible)


def scoped(rule, report):
    for key in ("bureau", "borrower"):
        if not canon(rule.get(key)) or not canon(report.get(key)):
            return "INSUFFICIENT_EVIDENCE", f"The rule and report must both establish the {key}."
        if rule.get(key) and canon(normalize(key,rule[key])) != canon(normalize(key,report[key])):
            return "NOT_APPLICABLE", f"The {key} differs from the approved scope."
    return None


def verify(rule, report, origin, links, prior_pass=None):
    def result(outcome, reason):
        return dict(outcome=outcome,reason=reason)
    if rule.get("status","approved") != "approved":
        return result("NEEDS_HUMAN_REVIEW","An advisor must approve the rule first.")
    if report.get("kind","report") != "report":
        return result("NOT_APPLICABLE","This document is not a credit report.")
    if not report.get("date") or report.get("error"):
        return result("INSUFFICIENT_EVIDENCE",report.get("error") or "A dated report is required.")
    if mismatch := scoped(rule,report):
        return result(*mismatch)
    if rule.get("source_date") and report["date"] < rule["source_date"]:
        return result("NOT_APPLICABLE","This snapshot predates the supporting document.")
    due = rule.get("effective_date")
    if due and report["date"] < due:
        return result("PENDING_REPORTING_UPDATE","The report predates the approved effective date.")
    if rule.get("source_date") and not due:
        grace = int(rule.get("reporting_window_days", os.getenv("CG_REPORTING_WINDOW_DAYS","0")))
        if grace and date.fromisoformat(report["date"]) < date.fromisoformat(rule["source_date"])+timedelta(days=grace):
            return result("PENDING_REPORTING_UPDATE","The configured review window is still open.")
    typ = rule.get("type",rule.get("rule_type"))
    if typ not in TYPES:
        return result("NEEDS_HUMAN_REVIEW","Unsupported rule type.")
    if typ == "INCORRECT_ENQUIRY_MUST_BE_ABSENT":
        found = any(canon(x)==canon(rule.get("account")) for x in report.get("enquiries",[]))
        if not found and not report.get("enquiries_complete"):
            return result("INSUFFICIENT_EVIDENCE","Full enquiry-section coverage has not been established.")
        passed = not found
        reason = "The enquiry is absent from a complete enquiry section." if passed else "The disputed enquiry is still listed."
    else:
        if not origin or not origin.get("identifier"):
            return result("INSUFFICIENT_EVIDENCE","The original account identity has not been established.")
        found, ambiguous = match(origin, report.get("accounts",[]), links)
        if ambiguous:
            return result("AMBIGUOUS_MATCH","A possible match needs review. Different identifiers require a document linking them.")
        if not found and report.get("coverage") != "complete":
            return result("INSUFFICIENT_EVIDENCE","Absence cannot be verified from this account section.")
        if typ == "ACCOUNT_MUST_BE_ABSENT":
            passed = found is None
            reason = "The disputed account is absent from the complete account section." if passed else "The disputed account is listed on this report."
        elif typ == "ACCOUNT_MUST_REMAIN_PRESENT":
            passed = found is not None
            reason = "The verified account remains listed." if passed else "A complete report no longer lists the verified account."
        else:
            key = RULE_FIELDS.get(typ,rule.get("field"))
            if key not in FIELDS or not found or found.get(key) is None or rule.get("expected") is None:
                return result("INSUFFICIENT_EVIDENCE","A matched account, verified expectation and reported field are required.")
            observed = found[key]
            expected = normalize(key,rule["expected"])
            if expected is None:
                return result("INSUFFICIENT_EVIDENCE","The expected value cannot be validated.")
            passed = observed == expected if isinstance(observed,(int,float)) else str(observed).casefold() == str(expected).casefold()
            reason = f"Reported {key}: {observed}. Approved expectation: {expected}."
    if passed:
        return result("PASS",reason)
    if prior_pass and prior_pass.get("date","") < report["date"] and report.get("coverage") == "complete":
        return result("REGRESSION_DETECTED",reason+" An earlier comparable report passed the same rule.")
    return result("FAIL",reason)


def compare(left,right,links):
    changes = []
    def add(a,key,before,after,category,reason):
        changes.append(dict(lender=a.get("lender"),identifier=a.get("identifier"),field=key,
                            before=before,after=after,category=category,reason=reason))
    seen = set()
    for account in left["accounts"]:
        item, ambiguous = match(account,right["accounts"],links)
        if ambiguous:
            add(account,"account",account.get("identifier"),None,"insufficient_evidence","Possible match needs advisor review.")
            continue
        if item is None:
            complete = right["coverage"] == "complete"
            add(account,"account",account.get("identifier"),None,"potential_discrepancy" if complete else "insufficient_evidence",
                "Account is absent from this snapshot." if complete else "Coverage is incomplete or unknown.")
            continue
        seen.add(id(item))
        for field in sorted(FIELDS-{"reported"}):
            a,b = account.get(field),item.get(field)
            if a == b:
                continue
            category = "insufficient_evidence" if None in (a,b) else "expected" if field in {"balance","limit"} else "potential_discrepancy"
            add(item,field,a,b,category,"Compare the reported values and supporting documentation.")
    for item in right["accounts"]:
        if id(item) not in seen:
            previous, ambiguous = match(item,left["accounts"],links)
            if previous is None and not ambiguous:
                add(item,"account",None,item.get("identifier"),"added","Account appears in the later snapshot.")
    return changes

