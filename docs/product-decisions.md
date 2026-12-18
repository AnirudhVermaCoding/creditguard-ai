# Product decisions

Sources checked on 18 December 2026. These are choices for the evaluation MVP. Company and bureau descriptions appear in [research](research.md). [RBI references](regulatory-references.md) document the separate regulatory context.

| Decision | Reason | Observable acceptance check |
| --- | --- | --- |
| Use a fictional case with dated reports. | The public order supports the problem, but original bureau reports are unavailable. | A reviewer can trace the earlier pass and later recurrence to the synthetic reports in CG-1042. |
| Require human approval of the lender's commitment. | A mistaken subject, amount or action could create a persistent false expectation. | The advisor sees the cited evidence before approving. Unapproved proposals do not produce a verified correction. |
| Use deterministic checks for financial fields and the final verification. | A quoted promise and a bureau observation can conflict. | On identical input the result and evidence remain stable across repeated runs. |
| Bind each result to an account, dated report and bureau. | One bureau may change before another. | A pass on one bureau cannot clear an unresolved discrepancy on another. |
| Keep missing evidence explicit. | A valid absence finding requires an adequate view of all relevant accounts. | A summary, partial extraction or ambiguous candidate yields a review step or an abstention. |
| Keep adverse history when evidence supports it. | In PUB-010 a later card closure did not disprove the earlier write-off. In PUB-013 the guarantor did not establish discharge. | A paid receipt or low credit score alone cannot create a finding of a reporting error. |
| Use public cases to design evaluation tasks. | A court's reasoning can establish relevant distinctions but cannot label bytes in a missing report. | Track whether labels relate to a public narrative, a reconstruction, a synthetic stress case or a consented private document. |
| Keep private validation local and optional. | An evaluator can assess synthetic workflows independently. | Real-document metrics require consented documents and a separate human answer key. Record pending when neither is available. |

## Product assumptions to test

Advisors may find a persistent expectation useful when the next report arrives weeks after a case was marked resolved. No timing study establishes productivity gains. A future study could ask advisors to review the same evidence under counterbalanced conditions and measure time, correct decisions and unsupported recommendations.

The supported local document formats are an engineering choice. Published bureau explanations give field meanings but do not demonstrate compatibility with all historic layouts, scans, languages or third-party summaries. Evaluate each actual layout separately before making a coverage claim. [CIBIL report guide](https://www.cibil.com/content/dam/cibil/consumer/CIBIL-Report-Understanding.pdf) · [Experian FAQ](https://www.experian.in/consumer/faq)
