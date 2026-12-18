import { useEffect, useState } from "react";
import {
  ArrowDownToLine,
  ArrowRight,
  Check,
  ChevronRight,
  Clock3,
  Copy,
  FilePlus2,
  FileText,
  Flag,
  FolderOpen,
  History,
  Plus,
  RotateCcw,
  Save,
  ShieldCheck,
  Trash2,
  Upload,
} from "lucide-react";
import {
  api,
  Case,
  Change,
  date,
  Doc,
  latest,
  Nav,
  printable,
  readable,
  Rule,
  Task,
  value,
} from "../lib/types";
import { Empty, Modal, SourceButton, Status } from "./ui";
type Props = { c: Case; task: Task; busy: boolean };
const path = (c: Case) => "cases/" + encodeURIComponent(c.id);
export function Documents({ docs, nav }: { docs: Doc[]; nav: Nav }) {
  return docs.length ? (
    <div className="doc-list">
      {docs.map((d) => (
        <button key={d.id} onClick={() => nav("Evidence viewer", d.id)}>
          <span className="file-tile">
            <FileText size={19} />
          </span>
          <span>
            <strong>{d.name}</strong>
            <small>
              {readable(d.kind)} · {date(d.date)}
            </small>
          </span>
          <ChevronRight size={16} />
        </button>
      ))}
    </div>
  ) : (
    <Empty>Upload a document to start the evidence record.</Empty>
  );
}
export function CaseView({
  c,
  nav,
  task,
  busy,
  remove,
}: Props & { nav: Nav; remove: () => void }) {
  const [modal, setModal] = useState(""),
    [choice, choose] = useState<string | null>(null);
  const latestRun = latest(c).at(-1);
  const docs = c.documents;
  const ordered = docs
    .filter((d) => d.kind !== "complaint")
    .toSorted((a, b) =>
      String(a.date || "9999").localeCompare(String(b.date || "9999")),
    );
  const selected = ordered.find((d) => d.id === choice) ?? ordered.at(-1);
  const run = c.runs.findLast((r) => r.doc_id === selected?.id);
  const rule = c.rules.find((r) => r.doc_id === selected?.id);
  const outcome = run?.outcome || rule?.status || "Source evidence";
  const title = (d: Doc) => {
    const o = c.runs.findLast((r) => r.doc_id === d.id)?.outcome;
    if (o === "REGRESSION_DETECTED") return "Account reappears";
    if (o === "PASS") return "Correction verified";
    if (o === "FAIL") return "Correction outstanding";
    if (d.kind === "lender_letter") return "Lender confirmation";
    if (d.kind === "report")
      return d === ordered.find((x) => x.kind === "report")
        ? "Initial report"
        : "Report snapshot";
    return readable(d.kind);
  };
  return (
    <>
      <div className="case-banner">
        <div className="case-icon">
          <FolderOpen size={25} />
        </div>
        <div>
          <div className="eyebrow">
            {c.demo ? "Synthetic case study" : "Financial record"}
          </div>
          <h2>{c.name}</h2>
          <p>
            {c.reference} <span>·</span> {docs.length} documents <span>·</span>{" "}
            {c.rules.length} verification{" "}
            {c.rules.length === 1 ? "rule" : "rules"}
          </p>
        </div>
        {latestRun && <Status s={latestRun.outcome} />}
      </div>
      <div className="workspace-grid">
        <section className="panel">
          <div className="panel-header">
            <div>
              <div className="eyebrow">Investigation history</div>
              <h2>Case timeline</h2>
            </div>
            <History size={19} />
          </div>
          {!selected ? (
            <Empty>The timeline begins with the first document.</Empty>
          ) : (
            <>
              <div className="timeline">
                {ordered.map((d, i) => (
                  <button
                    key={d.id}
                    className={
                      "time-item " + (selected.id === d.id ? "chosen" : "")
                    }
                    onClick={() => choose(d.id)}
                  >
                    <span
                      className={
                        "marker " +
                        (c.runs.some(
                          (r) =>
                            r.doc_id === d.id &&
                            r.outcome === "REGRESSION_DETECTED",
                        )
                          ? "alert-marker"
                          : "")
                      }
                    >
                      {String(i + 1).padStart(2, "0")}
                    </span>
                    <span>
                      <small>{date(d.date)}</small>
                      <strong>{title(d)}</strong>
                    </span>
                    <ChevronRight size={14} />
                  </button>
                ))}
              </div>
              <div className="time-detail">
                <Status s={outcome} />
                <h3>{title(selected)}</h3>
                <p>
                  {run?.reason ||
                    rule?.quote ||
                    "Review the original document and its extracted fields."}
                </p>
                {run?.prior_pass_id && (
                  <button
                    className="text-action"
                    onClick={() => nav("Verification centre")}
                  >
                    <History size={15} />
                    View earlier pass and current check
                  </button>
                )}
                <SourceButton
                  onClick={() => nav("Evidence viewer", selected.id)}
                >
                  {selected.name}
                </SourceButton>
              </div>
            </>
          )}
        </section>
        <div className="stack">
          <section className="panel">
            <div className="panel-header">
              <div>
                <div className="eyebrow">Verification</div>
                <h2>Latest finding</h2>
              </div>
              <ShieldCheck size={19} />
            </div>
            <div className="padded">
              {latestRun ? (
                <>
                  <Status s={latestRun.outcome} />
                  <p>{latestRun.reason}</p>
                  <label>
                    Advisor assessment
                    <select
                      aria-label="Advisor assessment"
                      disabled={busy}
                      value={c.decisions?.[latestRun.id]?.status || "pending"}
                      onChange={(e) => {
                        const status = e.target.value;
                        task(
                          () =>
                            api(path(c) + "/findings/" + latestRun.id, "POST", {
                              status,
                            }),
                          "Assessment saved",
                        );
                      }}
                    >
                      {[
                        ["pending", "Awaiting review"],
                        ["confirmed", "Confirmed discrepancy"],
                        ["rejected", "False positive"],
                        ["request_evidence", "Additional evidence needed"],
                      ].map(([v, l]) => (
                        <option key={v} value={v}>
                          {l}
                        </option>
                      ))}
                    </select>
                  </label>
                  <button
                    className="text-action"
                    onClick={() => nav("Investigation report")}
                  >
                    Open investigation report <ArrowRight size={15} />
                  </button>
                </>
              ) : (
                <>
                  <p>
                    {c.rules.length
                      ? "Review the proposed rule to begin verification."
                      : "Add supporting evidence to propose a verification rule."}
                  </p>
                  <button
                    className="text-action"
                    onClick={() => nav("Verification centre")}
                  >
                    Open verification centre <ArrowRight size={15} />
                  </button>
                </>
              )}
            </div>
          </section>
          <section className="panel">
            <div className="panel-header">
              <h2>Case actions</h2>
            </div>
            <div className="action-list">
              {!c.demo && (
                <button onClick={() => setModal("upload")}>
                  <Upload />
                  Upload document
                  <Plus />
                </button>
              )}
              <button onClick={() => setModal("note")}>
                <FilePlus2 />
                Add case note
                <Plus />
              </button>
              <button
                disabled={busy}
                onClick={() =>
                  task(
                    () =>
                      api(path(c) + "/report", "PATCH", {
                        follow_up: !c.follow_up,
                      }),
                    c.follow_up ? "Follow-up cleared" : "Marked for follow-up",
                  )
                }
              >
                <Flag />
                {c.follow_up ? "Clear follow-up" : "Mark for follow-up"}
                <ChevronRight />
              </button>
              <button onClick={() => setModal("delete")}>
                <Trash2 />
                Delete case
                <ChevronRight />
              </button>
            </div>
          </section>
        </div>
      </div>
      <section className="panel">
        <div className="panel-header">
          <div>
            <div className="eyebrow">Source material</div>
            <h2>Case documents</h2>
          </div>
          {!c.demo && (
            <button
              className="btn secondary"
              onClick={() => setModal("upload")}
            >
              <Upload size={15} />
              Upload
            </button>
          )}
        </div>
        <Documents docs={docs} nav={nav} />
      </section>
      {!!c.notes.length && (
        <section className="panel padded">
          <h2>Advisor notes</h2>
          {c.notes.map((n, i) => (
            <p key={i}>
              {typeof n === "object" && n
                ? printable((n as Record<string, unknown>).text)
                : printable(n)}
            </p>
          ))}
        </section>
      )}
      {!!c.audit?.length && (
        <section className="panel padded">
          <details>
            <summary>
              <h2 style={{ display: "inline" }}>Activity history</h2> (
              {c.audit.length})
            </summary>
            <ol className="activity">
              {[...c.audit].reverse().map((a, i) => (
                <li key={printable(a.id) + i}>
                  <time>{date(printable(a.time))}</time>{" "}
                  {printable(a.action)}
                  {a.version != null && ` · rule v${printable(a.version)}`}
                </li>
              ))}
            </ol>
          </details>
        </section>
      )}
      {modal === "upload" && (
        <Modal title="Upload document" close={() => setModal("")}>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const f = new FormData(e.currentTarget);
              task(async () => {
                await api(path(c) + "/documents", "POST", f);
                setModal("");
              }, "Document processed");
            }}
          >
            <label>
              PDF or text correspondence
              <input name="file" type="file" accept=".pdf,.txt" required />
            </label>
            <label className="check">
              <input type="checkbox" name="consent" value="true" required />I
              have consent to process this document in this local case.
            </label>
            <label className="check">
              <input type="checkbox" name="external" value="true" />
              Allow the configured external model to process this upload.
            </label>
            <button disabled={busy} className="btn primary">
              Process document
            </button>
          </form>
        </Modal>
      )}
      {modal === "note" && (
        <Modal title="Add case note" close={() => setModal("")}>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const f = new FormData(e.currentTarget);
              task(async () => {
                await api(path(c) + "/notes", "POST", { text: f.get("text") });
                setModal("");
              }, "Note saved");
            }}
          >
            <label>
              Advisor note
              <textarea name="text" required rows={4} />
            </label>
            <button disabled={busy} className="btn primary">
              Save note
            </button>
          </form>
        </Modal>
      )}
      {modal === "delete" && (
        <Modal title="Delete this case?" close={() => setModal("")}>
          <p>
            Delete {c.reference}, including its documents, evidence, and
            verification history. This action is permanent.
          </p>
          <button
            className="btn danger"
            disabled={busy}
            onClick={() =>
              task(async () => {
                await api(path(c), "DELETE");
                setModal("");
                remove();
              }, "Case deleted")
            }
          >
            Delete case permanently
          </button>
        </Modal>
      )}
    </>
  );
}
export function Compare({ c, nav }: { c: Case; nav: Nav }) {
  const reports = c.documents
    .filter((d) => d.kind === "report")
    .toSorted((a, b) => String(a.date).localeCompare(String(b.date)));
  const [left, L] = useState(reports.at(-2)?.id || ""),
    [right, R] = useState(reports.at(-1)?.id || ""),
    [data, D] = useState<Change[] | null>(null),
    [err, E] = useState(""),
    [filter, F] = useState("all");
  useEffect(() => {
    let live = true;
    if (!left || !right || left === right) return;
    D(null);
    E("");
    api<{ changes: Change[] }>(
      path(c) + "/compare?" + new URLSearchParams({ left, right }),
    )
      .then((v) => {
        if (live) D(v.changes);
      })
      .catch((e) => {
        if (live) E(e.message);
      });
    return () => {
      live = false;
    };
  }, [c, left, right]);
  return (
    <section className="panel">
      <div className="panel-header">
        <div>
          <div className="eyebrow">Snapshot diff</div>
          <h2>Compare two reports</h2>
        </div>
      </div>
      {reports.length < 2 ? (
        <Empty>
          Upload two report snapshots to compare account and field changes.
        </Empty>
      ) : (
        <div className="padded">
          <div className="two">
            <label>
              Previous report
              <select value={left} onChange={(e) => L(e.target.value)}>
                {reports.map((d) => (
                  <option value={d.id} key={d.id}>
                    {date(d.date)} · {d.name}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Current report
              <select value={right} onChange={(e) => R(e.target.value)}>
                {reports.map((d) => (
                  <option value={d.id} key={d.id}>
                    {date(d.date)} · {d.name}
                  </option>
                ))}
              </select>
            </label>
          </div>
          {left === right ? (
            <p>Choose two different reports.</p>
          ) : (
            <>
              {err ? (
                <p role="alert">{err}</p>
              ) : data === null ? (
                <p>Comparing reports…</p>
              ) : (
                <>
                  <div className="diff-tools">
                    <strong>
                      {data.length} {data.length === 1 ? "change" : "changes"}
                    </strong>
                    <label>
                      Filter
                      <select
                        value={filter}
                        onChange={(e) => F(e.target.value)}
                      >
                        <option value="all">All changes</option>
                        {[...new Set(data.map((x) => x.category))].map((o) => (
                          <option key={o} value={o}>
                            {readable(o)}
                          </option>
                        ))}
                      </select>
                    </label>
                  </div>
                  <div className="table-scroll">
                    <table>
                      <thead>
                        <tr>
                          <th>Account / field</th>
                          <th>Previous</th>
                          <th>Current</th>
                          <th>Assessment</th>
                        </tr>
                      </thead>
                      <tbody>
                        {data
                          .filter(
                            (x) => filter === "all" || x.category === filter,
                          )
                          .map((x, i) => (
                            <tr key={i}>
                              <td>
                                <strong>{readable(x.field)}</strong>
                                <small>
                                  {x.lender} · {x.identifier}
                                </small>
                              </td>
                              <td>{value(x.field, x.before)}</td>
                              <td>{value(x.field, x.after)}</td>
                              <td>
                                <Status s={x.category} />
                                <small>{x.reason}</small>
                              </td>
                            </tr>
                          ))}
                      </tbody>
                    </table>
                  </div>
                  {!data.length && (
                    <Empty>No field changes found for this pair.</Empty>
                  )}
                </>
              )}
              <div className="form-row">
                <SourceButton onClick={() => nav("Evidence viewer", left)}>
                  Previous source
                </SourceButton>
                <SourceButton onClick={() => nav("Evidence viewer", right)}>
                  Current source
                </SourceButton>
              </div>
            </>
          )}
        </div>
      )}
    </section>
  );
}
const types = [
  "ACCOUNT_MUST_BE_ABSENT",
  "ACCOUNT_STATUS_EQUALS",
  "OUTSTANDING_BALANCE_EQUALS",
  "OVERDUE_AMOUNT_EQUALS",
  "CLOSURE_DATE_EQUALS",
  "PAYMENT_HISTORY_EQUALS",
  "INCORRECT_ENQUIRY_MUST_BE_ABSENT",
  "ACCOUNT_MUST_REMAIN_PRESENT",
  "FIELD_MUST_MATCH_VERIFIED_EVIDENCE",
];
export function Rules({ c, nav, task, busy }: Props & { nav: Nav }) {
  const [editing, edit] = useState<Rule | null>(null),
    [replay, setReplay] = useState(false);
  return (
    <>
      {c.demo && (
        <div className="notice">
          <RotateCcw size={17} />
          <span>
            Replay the advisor’s decision using the original lender evidence.
          </span>
          <button disabled={busy} onClick={() => setReplay(true)}>
            Replay approval
          </button>
        </div>
      )}
      {!c.rules.length && (
        <div className="panel">
          <Empty>
            A lender commitment or closure certificate can propose a rule for
            review.
          </Empty>
        </div>
      )}
      {c.rules.map((r) => {
        const runs = c.runs
          .filter((x) => x.rule_id === r.id)
          .toSorted((a, b) => String(b.date).localeCompare(String(a.date)));
        const d = c.documents.find((d) => d.id === r.doc_id);
        return (
          <section className="panel" key={r.id}>
            <div className="panel-header">
              <div>
                <div className="eyebrow">Persistent expectation</div>
                <h2>{readable(r.type)}</h2>
              </div>
              <Status s={r.status} />
            </div>
            <div className="padded">
              <div className="meta-line">
                <span>
                  Account <b>{r.account}</b>
                </span>
                <span>
                  Expected <b>{printable(r.expected)}</b>
                </span>
                <span>
                  Extraction <b>{readable(r.method || "unknown")}</b>
                </span>
              </div>
              <blockquote>{r.quote}</blockquote>
              <SourceButton onClick={() => nav("Evidence viewer", r.doc_id)}>
                {d?.name || "Lender evidence"} · p. {r.page}
              </SourceButton>
              {r.status === "pending" && (
                <div className="form-row">
                  <button
                    disabled={busy}
                    className="btn primary"
                    onClick={() =>
                      task(
                        () =>
                          api(path(c) + "/rules/" + r.id, "PATCH", {
                            status: "approved",
                          }),
                        "Rule approved and verified",
                      )
                    }
                  >
                    <Check size={16} />
                    Approve rule
                  </button>
                  <button className="btn secondary" onClick={() => edit(r)}>
                    Edit & approve
                  </button>
                  <button
                    disabled={busy}
                    className="btn secondary"
                    onClick={() =>
                      task(
                        () =>
                          api(path(c) + "/rules/" + r.id, "PATCH", {
                            status: "rejected",
                          }),
                        "Rule rejected",
                      )
                    }
                  >
                    Reject
                  </button>
                </div>
              )}
            </div>
            <div className="subheading">
              <Clock3 size={16} />
              Execution history
            </div>
            {runs.length ? (
              <div className="run-list">
                {runs.map((x) => (
                  <div key={x.id}>
                    <div>
                      <span className="mono">{date(x.date)}</span>
                      <Status s={x.outcome} />
                    </div>
                    <p>{x.reason}</p>
                    {x.prior_pass_id && (
                      <small>
                        Earlier pass ·{" "}
                        {date(
                          c.runs.find((p) => p.id === x.prior_pass_id)?.date,
                        )}
                      </small>
                    )}
                    <SourceButton
                      onClick={() => nav("Evidence viewer", x.doc_id)}
                    >
                      View report snapshot
                    </SourceButton>
                  </div>
                ))}
              </div>
            ) : (
              <Empty>
                Checks appear after advisor approval and report processing.
              </Empty>
            )}
          </section>
        );
      })}
      {editing && (
        <Modal title="Edit proposed rule" close={() => edit(null)}>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const f = new FormData(e.currentTarget);
              task(async () => {
                await api(path(c) + "/rules/" + editing.id, "PATCH", {
                  type: f.get("type"),
                  expected: f.get("expected"),
                  status: "approved",
                });
                edit(null);
              }, "Edited rule approved");
            }}
          >
            <label>
              Rule type
              <select name="type" defaultValue={editing.type}>
                {types.map((t) => (
                  <option key={t}>{t}</option>
                ))}
              </select>
            </label>
            <label>
              Expected value
              <input
                name="expected"
                defaultValue={printable(editing.expected)}
                required
              />
            </label>
            <button className="btn primary" disabled={busy}>
              Approve edited rule
            </button>
          </form>
        </Modal>
      )}
      {replay && (
        <Modal title="Replay approval?" close={() => setReplay(false)}>
          <p>
            Rewind this synthetic case to the pending lender commitment.
            Approving the rule runs the checks against the report history again.
          </p>
          <button
            className="btn primary"
            disabled={busy}
            onClick={() =>
              task(async () => {
                await api(path(c) + "/demo-reset", "POST");
                setReplay(false);
              }, "Approval ready for review")
            }
          >
            Rewind synthetic case
          </button>
        </Modal>
      )}
    </>
  );
}
export function Report({ c, task, busy }: Props) {
  const [summary, S] = useState(
      c.summary ||
        latest(c)
          .map(
            (r) => date(r.date) + " — " + readable(r.outcome) + ". " + r.reason,
          )
          .join("\n"),
    ),
    [letter, L] = useState(c.letter || "");
  const dirty = c.summary !== summary || c.letter !== letter;
  return (
    <>
      <section className="panel">
        <div className="panel-header">
          <div>
            <div className="eyebrow">Investigation record</div>
            <h2>
              {c.reference} · {c.name}
            </h2>
          </div>
          <a
            className="btn secondary"
            href={"/api/" + path(c) + "/report.pdf"}
            download
          >
            <ArrowDownToLine size={16} />
            Export saved PDF
          </a>
        </div>
        <div className="padded">
          <div className="report-history">
            <div className="eyebrow">Evidence record</div>
            {c.runs
              .filter((r) => r.outcome !== "NOT_APPLICABLE")
              .map((r) => (
                <div key={r.id}>
                  <Status s={r.outcome} />
                  <strong>{date(r.date)}</strong>
                  <small>
                    {c.documents.find((d) => d.id === r.doc_id)?.name}
                  </small>
                </div>
              ))}
          </div>
          <label>
            Executive summary
            <textarea
              rows={7}
              value={summary}
              onChange={(e) => S(e.target.value)}
            />
          </label>
          <label>
            Follow-up letter
            <textarea
              rows={7}
              value={letter}
              onChange={(e) => L(e.target.value)}
            />
          </label>
          <div className="form-row">
            <button
              disabled={!dirty || busy}
              className="btn primary"
              onClick={() =>
                task(
                  () => api(path(c) + "/report", "PATCH", { summary, letter }),
                  "Report saved",
                )
              }
            >
              <Save size={16} />
              Save changes
            </button>
            <button
              className="btn secondary"
              disabled={!letter || busy}
              onClick={() =>
                task(
                  () => navigator.clipboard.writeText(letter),
                  "Letter copied",
                )
              }
            >
              <Copy size={16} />
              Copy letter
            </button>
          </div>
        </div>
      </section>
    </>
  );
}
