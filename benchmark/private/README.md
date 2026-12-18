# Consented document validation

Run this utility on the owner's machine. Obtain explicit consent for the documents, purpose, retention period and reviewers. Store the manifest and files together in a private folder outside the repository and outside cloud sync. The CLI calls local extraction and deterministic verification. It prints aggregate counts and rates to stdout. The owner controls deletion of local files, working copies and backups.

Have an advisor read each source PDF before running the utility. Record expected values using normalized field names, zero-based account indices, ISO dates and numeric rupee values. Preserve unknowns with JSON null. Mask account references in the manifest. Review the local output for small groups before sharing any aggregate.

```json
{
  "consent": true,
  "reports": [
    {"file":"initial.pdf","expected_fields":[{"account_index":0,"field":"status","value":"Active"}]},
    {"file":"later.pdf","expected_fields":[{"account_index":0,"field":"balance","value":0}]}
  ],
  "checks": [
    {
      "source_report_index":0,
      "origin_account_index":0,
      "report_indices_in_date_order":[1],
      "approved_rule":{"type":"OUTSTANDING_BALANCE_EQUALS","expected":0,"bureau":"CIBIL","borrower":"Fictional Example","source_date":"2025-07-01"},
      "expected_final_outcome":"PASS"
    }
  ]
}
```

Run `python evaluation/private.py /private/location/labels.json --consent`. Each input filename is relative to the manifest. Optional checks support an earlier verified pass and approved identifier links. For extraction-only studies, omit checks. The parser expects searchable PDFs or UTF-8 text. The utility never edits the public results. Report real-document measurements only after authorized review. Real-document validation is currently pending.
