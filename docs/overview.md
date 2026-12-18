# CreditGuard AI — one-page overview

**Problem.** A lender tells a borrower, in writing, that a wrong entry "will be removed". Months later, the advisor needs to know three things. Did the change actually reach the bureau report? Is the report they're reading complete enough to prove it? And if the entry comes back, can they show exactly when it was last correct? In the public consumer case behind this demo (PUB-001), a ₹1,968 entry returned, and a differently numbered account appeared with similar details, after assurances of correction.

**What CreditGuard does.** It turns the lender's own sentence into a typed rule that the advisor approves. An example is `ACCOUNT_MUST_BE_ABSENT` for Saffron Finance XX4821 on CIBIL for Aarav Sharma, from 22 Jan 2025. It then checks every later report in date order, deterministically. Each result cites the page and the exact quote it relied on.

**Demo case CG-1042** (fictional):

| Date | Document | Result |
| --- | --- | --- |
| 10 Jan 2025 | Initial CIBIL report lists an unfamiliar ₹1,968 personal loan | — |
| 22 Jan 2025 | Lender confirms incorrect linkage and promises removal | Rule proposed. Advisor approves. |
| 10 Feb 2025 | The loan is still listed | **FAIL** |
| 10 Mar 2025 | Complete report (all accounts, count stated) and the loan is absent | **PASS** |
| 10 Apr 2025 | The loan is back | **REGRESSION_DETECTED**, linked to the March pass and the January promise |

**Why it doesn't over-claim.**

- If a report shows only open accounts, it can't prove an account is gone, so the result is `INSUFFICIENT_EVIDENCE`. An advisor can cite the coverage line on the original.
- Similar lender names or matching last digits only open a review. A new account number needs a document linking the two numbers.
- A zero balance, a missing payment entry and an accurately closed loan each keep their meaning, and none of them is treated as an error on its own.
- Findings are recomputed, so retries never duplicate them.

**Privacy.** Processing is local by default and needs no credentials. An upload needs consent. Each browser session sees only its own cases. Deletion is permanent, and retention is 30 days by default. External model use is opt-in for each upload.

**Evidence of quality.** The benchmark covers 20 public matters (used as problem descriptions), 10 reconstructions, 132 labelled stress scenarios with negatives, and 24 held-out cases. It includes simple-diff and single-prompt baselines. See [evaluation/results.md](../evaluation/results.md). Real-document validation is pending.

**Limits.** The parser covers CIBIL-style text PDFs only. The metrics come from fictional and reconstructed documents. The tool doesn't file disputes or assess legal liability.
