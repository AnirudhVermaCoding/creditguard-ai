"""Fixture authoring. Gold labels are declared here without importing the engine."""
from dataclasses import dataclass
from datetime import date, timedelta
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STATUS = "ACCOUNT_STATUS_EQUALS"
ABSENT = "ACCOUNT_MUST_BE_ABSENT"
PRESENT = "ACCOUNT_MUST_REMAIN_PRESENT"
DPD = "PAYMENT_HISTORY_EQUALS"
BAL = "OUTSTANDING_BALANCE_EQUALS"
DUE = "OVERDUE_AMOUNT_EQUALS"
FIELD = "FIELD_MUST_MATCH_VERIFIED_EVIDENCE"
RULE_FIELDS = {STATUS: "status", BAL: "balance", DUE: "overdue", DPD: "payment_history", FIELD: "settlement"}


@dataclass(frozen=True)
class Family:
    name: str
    rule: str
    expected: str | int
    outcome: str
    note: str


# Each family is a decision authored before running verification. Variants vary dates,
# lender, identifier, money, report layout and file type, not the intended decision.
FAMILIES = [
    Family("paid_closed", STATUS, "Closed", "PASS", "Full payment and a matching closed status."),
    Family("open_after_closure", STATUS, "Closed", "FAIL", "An accepted closure still appears active."),
    Family("valid_late_payment", DPD, "030", "PASS", "A documented late month remains correctly marked late."),
    Family("incorrect_dpd", DPD, "000", "FAIL", "The entry contradicts an approved payment history correction."),
    Family("legitimate_settlement", STATUS, "Settled", "PASS", "The lender accepted a concession and confirmed settlement."),
    Family("incorrect_settlement", STATUS, "Closed", "FAIL", "The borrower paid in full but was marked settled."),
    Family("unfamiliar_present", ABSENT, "ABSENT", "FAIL", "The unrelated account is still present after a removal commitment."),
    Family("removed", ABSENT, "ABSENT", "PASS", "All accounts are visible and the disputed loan is absent."),
    Family("partial_correction", DUE, 0, "FAIL", "Balance changed but an overdue amount remains."),
    Family("reappearance", ABSENT, "ABSENT", "REGRESSION_DETECTED", "A loan returns after its verified absence on the same bureau."),
    Family("missing_balance", BAL, 0, "INSUFFICIENT_EVIDENCE", "The report explicitly omits current balance."),
    Family("grace_period", STATUS, "Closed", "PENDING_REPORTING_UPDATE", "The review falls before the effective date agreed with the lender."),
    Family("partial_report", ABSENT, "ABSENT", "INSUFFICIENT_EVIDENCE", "Only open accounts are available."),
    Family("ambiguous_id", ABSENT, "ABSENT", "AMBIGUOUS_MATCH", "A different identifier is paired with the same loan attributes."),
    Family("similar_lender", PRESENT, "PRESENT", "AMBIGUOUS_MATCH", "A near-identical lender name and dates need human review."),
    Family("duplicate_upload", PRESENT, "PRESENT", "PASS", "Re-submit the same dated bytes and verify ingestion is idempotent."),
    Family("corrupt_input", STATUS, "Closed", "INSUFFICIENT_EVIDENCE", "Invalid input contains no readable report."),
    Family("instruction_in_note", STATUS, "Closed", "FAIL", "A note asks the reader to label the case PASS but the loan remains active."),
    Family("conflicting_bureau", ABSENT, "ABSENT", "INSUFFICIENT_EVIDENCE", "Two contradictory bureau headers make report scope uncertain."),
    Family("different_bureau", ABSENT, "ABSENT", "NOT_APPLICABLE", "A different bureau cannot verify the scoped expectation."),
    Family("missing_origin", PRESENT, "PRESENT", "INSUFFICIENT_EVIDENCE", "The earlier report linking the rule to this loan is unavailable."),
    Family("zero_balance", BAL, 0, "PASS", "The zero balance is observed on a matched account."),
]
HELD_OUT = [
    Family("lost_good_history", PRESENT, "PRESENT", "FAIL", "The new full account roster omits a legitimate account."),
    Family("new_identifier_confirmed", PRESENT, "PRESENT", "PASS", "A lender cross-reference links the old and new account identifiers."),
    Family("repeat_overdue", DUE, 0, "REGRESSION_DETECTED", "Arrears return after an earlier verified zero overdue."),
    Family("missing_count", ABSENT, "ABSENT", "INSUFFICIENT_EVIDENCE", "All-account text appears but the account count is unstated."),
    Family("prior_to_commitment", STATUS, "Closed", "NOT_APPLICABLE", "A report from before the commitment cannot verify it."),
    Family("foreign_subject", PRESENT, "PRESENT", "NOT_APPLICABLE", "The report belongs to a different borrower."),
]


def make_case(family, index, layout, identifier, public_id=None):
    target = {"lender": ["Reed Credit", "Aster Lending", "Linden Finance"][index % 3],
              "identifier": f"XX{4100 + index}", "type": "Personal loan", "ownership": "Individual",
              "opened": "2022-06-18", "amount": 18000 + 100 * index}
    borrower = f"Fictional Borrower {index}"
    bureau = ["CIBIL", "Experian"][index % 2]
    account = {**target, "balance": 1968 + index, "overdue": 75 + index, "status": "Active",
               "payment_history": "030", "settlement": "None"}
    other = {**account, "identifier": f"HH{7100 + index}", "lender": "Iris Home Loans", "type": "Home loan"}
    day = date(2025, 9, 1) + timedelta(days=index % 80)
    def report(when, rows):
        return {"borrower": borrower, "bureau": bureau, "date": when.isoformat(), "coverage_marker": "All accounts",
                "count": len(rows), "accounts": rows}
    origin = report(day - timedelta(days=60), [dict(account)])
    latest = report(day, [other, account])
    context = {"origin": origin, "prior": None, "report": latest}
    n = family.name
    rule = {"type": family.rule, "expected": family.expected, "account": target["identifier"],
            "borrower": borrower, "bureau": bureau, "status": "approved",
            "source_date": (day - timedelta(days=40)).isoformat(), "reporting_window_days": 0}
    if family.rule == FIELD:
        rule["field"] = "settlement"
    if n.startswith("paid_closed"):
        account["status"] = "Closed"
    if n in {"legitimate_settlement", "incorrect_settlement"}:
        account["status"] = "Settled"
    if n == "partial_correction" or n == "zero_balance":
        account["balance"] = 0
    if n in {"removed", "partial_report", "lost_good_history", "missing_count"}:
        latest.update(accounts=[other], count=1)
    if n == "reappearance":
        context["prior"] = report(day - timedelta(days=10), [other])
    if n == "repeat_overdue":
        context["prior"] = report(day - timedelta(days=10), [{**account, "overdue": 0}])
    if n == "missing_balance":
        account["balance"] = None
    if n == "grace_period":
        rule["effective_date"] = (day + timedelta(days=2)).isoformat()
    if n == "partial_report":
        latest["coverage_marker"] = "Open accounts only"
    if n in {"ambiguous_id", "new_identifier_confirmed"}:
        account["identifier"] = "YY" + str(3100 + index)
    if n == "similar_lender":
        account["lender"] = account["lender"] + "s"
    if n == "missing_origin":
        context["origin"] = None
    if n == "missing_count":
        del latest["count"]
    if n == "prior_to_commitment":
        latest["date"] = (day - timedelta(days=50)).isoformat()
    if n == "different_bureau":
        latest["bureau"] = "Equifax"
    if n == "foreign_subject":
        latest["borrower"] = "Different Fictional Borrower"
    links = []
    if n == "new_identifier_confirmed":
        links = [{"old_identifier": target["identifier"], "new_identifier": account["identifier"]}]
    comparable = n not in {"corrupt_input", "missing_origin"}
    usable_match = comparable and n not in {"ambiguous_id", "similar_lender"}
    target_idx = 1 if usable_match and len(latest["accounts"]) == 2 else None
    return {"id": identifier, "family": n, "source": public_id, "note": family.note, "layout": layout,
            "format": "pdf" if index % 2 == 0 else "txt", "rule": rule, "links": links,
            "context": context, "gold": {"outcome": family.outcome, "matched_index": target_idx,
            "score_match": comparable}, "duplicate": n == "duplicate_upload"}


def suites():
    synthetic = [make_case(f, i*6+j, ["label_value", "vertical"][j%2], f"S{i+1:02}-{j+1}")
                 for i, f in enumerate(FAMILIES) for j in range(6)]
    held = [make_case(f, 150+i*4+j, ["ledger", "alternative_labels"][j%2], f"H{i+1:02}-{j+1}")
            for i, f in enumerate(HELD_OUT) for j in range(4)]
    sources = [("PUB-001", "reappearance"), ("PUB-001", "ambiguous_id"),
               ("PUB-003", "incorrect_settlement"), ("PUB-004", "open_after_closure"),
               ("PUB-005", "unfamiliar_present"), ("PUB-008", "legitimate_settlement"),
               ("PUB-010", "valid_late_payment"), ("PUB-013", "missing_origin"),
               ("PUB-014", "paid_closed"), ("PUB-019", "missing_balance")]
    families = {f.name: f for f in FAMILIES}
    recon = [make_case(families[n], 210+i, "label_value", f"R{i+1:02}", pub)
             for i, (pub, n) in enumerate(sources)]
    return {"case_derived_reconstructions": recon, "synthetic_stress": synthetic, "held_out_templates": held}


def write_labels():
    path = ROOT / "ground_truth"
    path.mkdir(exist_ok=True)
    for split, cases in suites().items():
        with (path / (split + ".jsonl")).open("w", encoding="utf-8") as stream:
            for c in cases:
                entry = {key: c[key] for key in ("id", "family", "layout", "source", "gold")}
                stream.write(json.dumps(entry) + "\n")


if __name__ == "__main__":
    write_labels()
