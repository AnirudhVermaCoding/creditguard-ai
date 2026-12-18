# Measured evaluation

Run `python evaluation/run_evaluation.py` from the repository root. Add `--ollama` to refresh the single-prompt comparison using the local model. The default reuses identified model observations and reruns every deterministic measurement.

| Dataset | Cases | Exact outcome accuracy | Discrepancy F1 | Regression recall | P50 / P95 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| case_derived_reconstructions | 10 | 1.000 | 1.0 | 1.0 | 0.664 / 11.34 |
| synthetic_stress | 132 | 1.000 | 1.0 | 1.0 | 1.097 / 6.451 |
| held_out_templates | 24 | 0.833 | 0.666667 | 0.5 | 0.671 / 7.128 |

The same 8 reports and gold decisions were used for the local model, direct comparison and proposed system. Exact outcome accuracy was 0.125, 0.625 and 1.0 respectively. This purposive subset covers positive, negative and uncertain cases. It is too small to estimate performance on real reports.

Twenty public matters supplied the problem descriptions. Original case exhibits are unavailable for field scoring. Real-document validation is pending. Each fictional test provides an approved rule. These metrics cover verification conditional on that approval. They do not measure discovery of commitments, advisor speed, end-to-end UI latency or production population error rates.

Field extraction uses the hand-authored value at the labelled account index, across origin, intermediate and current reports. Unknown values are meaningful labels. Matching compares confirmed row identity to the labelled row and treats reviewed ambiguities as unlinked. Discrepancy positives are FAIL and REGRESSION_DETECTED. Denominators and null rates are available in results.json.

Citation correctness measures whether each cited quote exists on the cited source page. Unsupported claim rate audits decisive outcomes for agreement with the label and coverage of the relevant field, identity, absence section or previous pass. False dispute recommendation rate is undefined because the workflow emits no dispute recommendation. Finding-level false positives are measured separately.

Synthetic labels are declared in benchmark/scenarios.py independently of production verification. Held-out families and both held-out layouts are excluded from the main stress set. Template variants share fixture logic. Results on unseen real bureau documents may differ. Timing uses the nearest-rank percentile of local elapsed extraction, in-memory workflow recomputation and citation generation. It excludes fixture rendering, model, web and storage overhead.

The simple baseline uses latest values and literal account identifiers. The ablations respectively discard history, restrict identity comparison to the literal identifier, or assume complete coverage and ignore extraction error flags. Local inference uses zero temperature and a fixed seed. Token totals come from Ollama. Local provider fees are zero. Hardware and electricity cost are unmeasured.

[Detailed metrics and confusion counts](results.json) · [Failures](error_analysis.md) · [Case sources](../docs/research.md)
