"""Straightforward comparison using an exact identifier and the latest reported value."""
from benchmark.scenarios import RULE_FIELDS


def predict(rule, report):
    if not report:
        return "INSUFFICIENT_EVIDENCE"
    row = next((a for a in report["accounts"] if a.get("identifier") == rule["account"]), None)
    if rule["type"] == "ACCOUNT_MUST_BE_ABSENT":
        passed = row is None
    elif rule["type"] == "ACCOUNT_MUST_REMAIN_PRESENT":
        passed = row is not None
    else:
        field = RULE_FIELDS[rule["type"]]
        if row is None or row.get(field) is None:
            return "INSUFFICIENT_EVIDENCE"
        passed = row[field] == rule["expected"]
    return "PASS" if passed else "FAIL"
