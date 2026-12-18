# Error analysis

4 of 166 decisions differed from their labelled outcome.

| Family | Layout | Expected | Observed | Count |
| --- | --- | --- | --- | ---: |
| lost_good_history | alternative_labels | FAIL | INSUFFICIENT_EVIDENCE | 2 |
| repeat_overdue | alternative_labels | REGRESSION_DETECTED | INSUFFICIENT_EVIDENCE | 2 |

## Evidence audit

0 decisive conclusions failed the strict claim-support check. A valid quote can still omit the field that justifies the decision.


Inspect the family and layout in benchmark/scenarios.py, then render it with benchmark.sources.report_text. The alternative_labels template exercises field names outside the known vocabulary. A conflicting bureau header tests the order of scope and evidence checks. A family is evidence of a specific failure, not its frequency among real users.
