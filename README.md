# CreditGuard AI — reviewer guide

CreditGuard helps an Indian credit advisor check that a lender's promised correction actually appears in a later credit report, and spot when the same error comes back. Everything runs locally. You don't need an account, an API key or an upload. The demo case **CG-1042** and its documents are fictional.

- [One-page overview](docs/overview.md) · [90-second demo script](docs/demo-script.md)
- [Measured results](evaluation/results.md) · [Error analysis](evaluation/error_analysis.md)
- [Research](docs/research.md) · [Domain notes](docs/domain-knowledge.md) · [RBI references](docs/regulatory-references.md) · [Product decisions](docs/product-decisions.md)
- [TASKS.md](TASKS.md) · [DECISIONS.md](DECISIONS.md)

| Case timeline: earlier pass, then recurrence | Source evidence highlighted on the page |
| --- | --- |
| ![Case workspace](screenshots/case-workspace.png) | ![Evidence viewer](screenshots/evidence-viewer.png) |

## Run it

**Docker** (any OS):

```powershell
docker compose up --build
```

Open http://127.0.0.1:3432.

**Windows, without Docker.** You need Node 22 and either [uv](https://docs.astral.sh/uv/) or Python 3.12. With uv, which also fetches Python 3.12 if it's missing:

```powershell
uv run --no-project --python 3.12 scripts/manage.py setup
```

Without uv, run `py -3.12 scripts/manage.py setup` instead. Then start the app:

```powershell
.venv\Scripts\python scripts/manage.py dev
```

The app serves at http://127.0.0.1:3432 (API on 8452). Other commands, each run with `.venv\Scripts\python scripts/manage.py <command>`:

| Command | What it does |
| --- | --- |
| `test` | Runs pytest, ESLint, tsc, a production Next build and the Playwright journeys against an isolated temporary database |
| `benchmark` | Reruns the evaluation and rewrites `evaluation/results.{json,md}` and `error_analysis.md` |
| `reset` | Removes demo cases so that **Explore demo case** builds fresh evidence |

Set `CG_SCREENSHOTS=1` before `test` to refresh `screenshots/`.

## The first minute

1. Go to **Overview** and click **Explore demo case**. The six synthetic PDFs are generated and run through the same upload → extraction → proposal → verification path that a real upload uses.
2. The **Case workspace** timeline shows five stages: initial report → lender confirmation → incomplete correction (FAIL) → verified correction (PASS) → recurrence (**REGRESSION_DETECTED**).
3. In **Verification centre**, the regression links back to the earlier pass and to the lender's exact sentence on page 1 of `03-lender-confirmation.pdf`.
4. In **Report comparison** and **Evidence viewer**, the ₹1,968 entry on account XX4821 is highlighted on the source page.
5. In **Investigation report**, edit the summary and follow-up letter, then export a PDF.

To replay the approval step, go to **Verification centre → Replay approval → Rewind synthetic case**. Reload the page and approve. The paused LangGraph review resumes, the finding is recomputed once, and no duplicates appear.

## What the verification guarantees

These are the acceptance examples. Each one is pinned by a test in [backend/tests/test_workflow.py](backend/tests/test_workflow.py), a Playwright journey in [frontend/tests/journeys.spec.ts](frontend/tests/journeys.spec.ts), or a labelled benchmark family in [benchmark/scenarios.py](benchmark/scenarios.py).

| Rule | Behaviour | Check |
| --- | --- | --- |
| Coverage | A report showing only open accounts can't verify a removal (`INSUFFICIENT_EVIDENCE`). An advisor can quote the coverage statement from the cited page. The quote must exist on that page. The rule then reruns. | `test_manual_coverage`, e2e journey 2 |
| Scope | A pass requires the same borrower and bureau, a report dated after the commitment, and a successful extraction of the account section. | `engine.scoped`, `test_unicode_scope_and_identity_conflict` |
| Ambiguity | A similar lender name or matching final digits only open a review (`AMBIGUOUS_MATCH`). An unresolved match can't turn a pass into a regression. | `engine.match`, stress families |
| Different identifiers | A new identifier stays open until the advisor cites a document that links both identifiers. The quote must exist on that page. Confirming the link reruns the rule. | `test_identifier_link_requires_document` |
| Recurrence | The regression finding cites the lender's promise, the earlier pass and the later account entry. | `test_synthetic_history_and_citations` |
| Distinct meanings | A zero balance on an active card, a missing payment entry and an accurately reported closed loan don't count as discrepancies. | `test_distinct_meanings_are_not_discrepancies`; `zero_balance`, `missing_balance`, `paid_closed` families |
| Review checkpoint | Each proposed rule pauses at a LangGraph `interrupt()` checkpoint stored in SQLite. Approval resumes it exactly once, including after a restart. | `test_review_checkpoint_survives_restart_and_resumes_once` |
| Idempotence | Retrying an upload or replaying an approval changes no evidence and adds no findings. | `test_upload_review_edit_and_duplicate`, `test_resume_approval_and_export` |

## Privacy and processing

- Extraction is local and deterministic by default (`CG_MODEL_PROVIDER=offline`). A local Ollama model is optional. An external OpenAI-compatible provider needs both configuration and a separate opt-in for each upload.
- An upload is refused unless the consent box is ticked.
- Each browser gets an HttpOnly, SameSite=Strict session cookie. Cases are scoped to that session, and other sessions get a 404.
- **Delete case** removes the case, its documents, its history (through SQLite cascade) and its review checkpoints. Cases untouched for `CG_RETENTION_DAYS` (default 30) are purged whenever the database is opened.
- The API logs no request bodies, and access logs are off in `manage.py`.
- Instructions found inside a document can't create a rule (`test_instructions_in_report_cannot_propose_rule`).

## Evaluation

The **Evaluation** page and [evaluation/results.md](evaluation/results.md) read the same `evaluation/results.json` written by `benchmark`. No numbers are copied into this README, so it can't drift from them. The benchmark covers 20 public matters (as problem descriptions), 10 case-derived reconstructions, 132 labelled synthetic stress scenarios including negatives, and 24 held-out template cases. **Real-document validation is pending.** No consented reports have been supplied. See [benchmark/private/README.md](benchmark/private/README.md) for the local utility.

## Limitations

- The parsers support text PDFs and UTF-8 text in a CIBIL-style layout. Scans, encrypted files and image-only PDFs are rejected. No second bureau adapter has been built, because no verified sample layout was available.
- Every metric is measured on fictional or reconstructed documents. None comes from real bureau reports.
- The tool doesn't file disputes, compute compensation or decide legal liability.
- External publication and deployment have not been done and need separate authorisation.
