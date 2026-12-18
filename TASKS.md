# Tasks

Status as of 19 December 2026. Milestones follow the assignment brief.

| # | Milestone | Status | Evidence |
| --- | --- | --- | --- |
| 1 | Verify the domain | Done | [docs/research.md](docs/research.md), [domain-knowledge](docs/domain-knowledge.md), [regulatory-references](docs/regulatory-references.md) (sources checked 18 Dec 2026). The reporting window is versioned as `review-window-v1` through `CG_REPORTING_WINDOW_DAYS`. |
| 2 | First case and answer key | Done | `backend/documents.py` (CG-1042, five stages). Labels in `benchmark/scenarios.py` were written independently of `engine.py`. Held-out families and layouts are reserved in `HELD_OUT`. |
| 3 | Extraction and comparison | Done, with a limitation | Local upload, consent, SQLite storage, citations with bbox. Covers CIBIL-style text PDFs and UTF-8 text. **No second bureau adapter:** no verified sample layout was available. |
| 4 | Verification history | Done | Typed rules, approval, deterministic reruns, manual coverage, both identifier-link outcomes. Approval replay is idempotent. A LangGraph `interrupt()` checkpoint pauses review and survives a process restart (DECISIONS D3). |
| 5 | Advisor workflow | Done | Overview, workspace, comparison, verification centre, evidence viewer, printable report, letter, evaluation page. |
| 6 | Accuracy and failures | Done, with a limitation | 20 public matters, 10 reconstructions, 132 stress scenarios, 24 held-out. Simple-diff and single-prompt baselines. **Real-document validation is pending** because no consented reports were available. |
| 7 | Package and verify | Done | See checklist below. |

## Milestone 7 checklist

- [x] Fixed the Playwright case-deletion failure. The Next proxy returned 411 for a DELETE with no body, because `request.body` is a non-null stream in Next 15. It now reads `content-length` and `transfer-encoding` instead.
- [x] Added a test for acceptance example 4 (`test_distinct_meanings_are_not_discrepancies`).
- [x] Added a LangGraph review checkpoint with `langgraph-checkpoint-sqlite`, tested with an approval from a separate process.
- [x] Wrote the README, TASKS, DECISIONS, the one-page overview and the 90-second demo script.
- [x] `scripts/manage.py test` all green: pytest (now including `evaluation/test_metrics.py`), lint, tsc, build, 3 Playwright journeys
- [x] `scripts/manage.py benchmark` rerun. The committed results were stale: stress accuracy is now 1.000, with 4 of 166 mismatches, down from 10. The README and dashboard read the same `results.json`.
- [x] `docker compose up --build`: both images build, the backend is healthy, and demo creation and deletion work through the proxy (checked on port 3492, because 3432 was already in use locally)
- [x] Inspected the committed desktop and mobile screenshots. Refresh them with `CG_SCREENSHOTS=1` before a release.
- [x] Release check: session isolation, deletion cascade and retention purge are all tested. The retention purge used to be rolled back whenever the request that triggered it failed, so it now commits separately. The backend has no request logging, and uvicorn access logs are off.

## Pre-submission QA (19 Dec 2026)

- [x] Clean-clone install from scratch with uv, then the full test run and the benchmark. All green.
- [x] `docker compose up --build` rebuilt with the checkpoint dependency, and the demo returns FAIL → PASS → REGRESSION_DETECTED inside the containers.
- [x] Live rerun of the qwen3:8b single-prompt baseline. The saved observations reproduce exactly.
- [x] Python lint with ruff (pyflakes): unused imports removed.
- [x] Repository hygiene: no secrets or personal data. `.gitignore` no longer drops `benchmark/private/README.md`.
- [x] UI: added an activity history panel, since the brief asks to "inspect history". The comparison now shows "Not listed" instead of "Unknown" for a verified absence, the Evaluation page has a headline results table, and "1 changes" now reads "1 change". Screenshots refreshed.

## Open gaps

- Real consented documents: run `evaluation/private.py` once any are supplied.
- A second bureau adapter waits on verified Experian, CRIF or Equifax sample layouts.
- Known benchmark misses are listed in [evaluation/error_analysis.md](evaluation/error_analysis.md): unfamiliar field labels in the held-out `alternative_labels` layout (4 cases).
