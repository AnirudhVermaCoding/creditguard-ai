# 90-second demo script

Setup: run `docker compose up --build` or `scripts/manage.py dev`, then open http://127.0.0.1:3432. If the demo was used before, run `scripts/manage.py reset`.

| Time | Do | Say |
| --- | --- | --- |
| 0:00 | **Overview → Explore demo case** | "This is a fictional borrower, Aarav Sharma. These six PDFs were just generated and run through the same pipeline a real upload uses. Nothing was pre-baked." |
| 0:10 | Point at the **Case timeline** | "Five stages. An unfamiliar ₹1,968 loan. The lender confirms it was wrongly linked. The first follow-up report still shows it. The March report shows it gone. Then April brings it back." |
| 0:22 | Click **Correction verified** | "This pass counts only because the March report covers all accounts and states the count. A report of open accounts only would give insufficient evidence instead." |
| 0:35 | **Verification centre** | "Here is the rule the advisor approved, built from the lender's exact sentence on page 1. The April result is a regression, linked to the earlier pass." |
| 0:48 | **Replay approval → Rewind synthetic case**, reload, **Approve rule** | "Approval survives a reload, and approving again produces the same findings with no duplicates." |
| 1:00 | **Report comparison → Current source**, click **₹1,968** | "Every value traces back to its page and position in the original PDF." |
| 1:12 | **Investigation report**, edit the summary, **Save changes**, **Export saved PDF** | "The advisor edits the follow-up letter and exports the findings." |
| 1:22 | **Evaluation** | "These are the measured results: reconstructions, 132 stress cases and a held-out set. The page reads the same output file as the README. Validation on real documents is still pending." |
| 1:30 | — | End. |

If you have time, show the identifier case. A new account number with matching loan details stays **AMBIGUOUS_MATCH** until a document that links both numbers is cited.
