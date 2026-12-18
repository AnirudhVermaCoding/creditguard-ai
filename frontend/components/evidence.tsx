import { useEffect, useRef, useState } from "react";
import {
  ArrowDownToLine,
  ChevronLeft,
  ChevronRight,
  FileSearch,
  Link2,
  Pencil,
  ScanText,
} from "lucide-react";
import {
  api,
  Case,
  Doc,
  Field,
  Nav,
  printable,
  readable,
  Task,
  value,
} from "../lib/types";
import { Empty, Modal, Status } from "./ui";
function Preview({
  url,
  doc,
  page,
  field,
}: {
  url: string;
  doc: Doc;
  page: number;
  field?: Field;
}) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const [failed, fail] = useState(false),
    [loading, load] = useState(true),
    [rect, size] = useState([595, 842]);
  const pdf = doc.name.toLowerCase().endsWith(".pdf");
  useEffect(() => {
    if (!pdf) return;
    let stop = false;
    let dispose = () => {};
    fail(false);
    load(true);
    (async () => {
      const lib = await import("pdfjs-dist");
      if (stop) return;
      lib.GlobalWorkerOptions.workerSrc = "/vendor/pdf.worker.min.mjs";
      const task = lib.getDocument({
        url,
        isEvalSupported: false,
        useSystemFonts: true,
      });
      dispose = () => {
        void task.destroy().catch(() => {});
      };
      const file = await task.promise;
      if (stop) return;
      const p = await file.getPage(page);
      if (stop || !canvas.current) return;
      const viewport = p.getViewport({ scale: 1.4 }),
        el = canvas.current;
      el.width = viewport.width;
      el.height = viewport.height;
      size([viewport.width / 1.4, viewport.height / 1.4]);
      const ctx = el.getContext("2d");
      if (!ctx) throw Error("Canvas unavailable");
      await p.render({ canvasContext: ctx, viewport }).promise;
      if (!stop) load(false);
    })().catch(() => {
      if (!stop) {
        fail(true);
        load(false);
      }
    });
    return () => {
      stop = true;
      dispose();
    };
  }, [url, page, pdf]);
  const box = field?.page === page ? field.bbox : null;
  return (
    <div className="preview-bg">
      {pdf && !failed ? (
        <>
          <div className="pdfsheet">
            <canvas ref={canvas} aria-label={"PDF page " + page} />
            {box?.length === 4 && !loading && (
              <div
                className="highlight"
                style={{
                  left: (box[0] * 100) / rect[0] + "%",
                  top: (box[1] * 100) / rect[1] + "%",
                  width: ((box[2] - box[0]) * 100) / rect[0] + "%",
                  height: ((box[3] - box[1]) * 100) / rect[1] + "%",
                }}
              />
            )}
          </div>
          {loading && <p>Rendering source page…</p>}
        </>
      ) : (
        <>
          <small>
            {failed
              ? "PDF preview unavailable · extracted page text"
              : "Source text"}
          </small>
          <pre className="source-text">
            {doc.pages.find((p) => p.number === page)?.text}
          </pre>
        </>
      )}
    </div>
  );
}
export default function Evidence({
  c,
  nav,
  initial,
  focus,
  task,
  busy,
}: {
  c: Case;
  nav: Nav;
  initial: string;
  focus?: number;
  task: Task;
  busy: boolean;
}) {
  const d = c.documents.find((x) => x.id === initial) ?? c.documents[0];
  const [field, F] = useState<number | undefined>(focus),
    [page, P] = useState(1),
    [modal, M] = useState("");
  useEffect(() => {
    F(focus);
    P(focus !== undefined ? d?.fields[focus]?.page || 1 : 1);
  }, [initial, focus, d?.id, d?.fields]);
  if (!d)
    return (
      <section className="panel">
        <Empty>
          Upload a document in the case workspace to inspect its source pages.
        </Empty>
      </section>
    );
  const active = field === undefined ? undefined : d.fields[field];
  const base = "cases/" + c.id,
    docPath = base + "/documents/" + d.id;
  const url = "/api/" + docPath + "/file";
  const select = (i: number) => {
    F(i);
    P(d.fields[i].page);
  };
  return (
    <>
      <section className="panel padded">
        <div className="evidence-select">
          <label>
            Source document
            <select
              value={d.id}
              onChange={(e) => nav("Evidence viewer", e.target.value)}
            >
              {c.documents.map((v) => (
                <option value={v.id} key={v.id}>
                  {v.name}
                </option>
              ))}
            </select>
          </label>
          <a className="btn secondary" href={url} download={d.name}>
            <ArrowDownToLine size={16} />
            Download original
          </a>
        </div>
        <div className="meta-line">
          <span>
            Type <b>{readable(d.kind)}</b>
          </span>
          <span>
            Method <b>{readable(d.method)}</b>
          </span>
          {d.kind === "report" && (
            <span>
              Coverage <Status s={d.coverage} />
            </span>
          )}
        </div>
        {d.error && <p className="notice err">{d.error}</p>}
      </section>
      <div className="evidence-grid">
        <section className="panel viewer">
          <div className="panel-header">
            <h2>Original page</h2>
            <div className="controls">
              <button
                aria-label="Previous page"
                className="icon"
                disabled={page <= 1}
                onClick={() => P(page - 1)}
              >
                <ChevronLeft size={16} />
              </button>
              <span className="mono">
                {page} / {d.pages.length}
              </span>
              <button
                aria-label="Next page"
                className="icon"
                disabled={page >= d.pages.length}
                onClick={() => P(page + 1)}
              >
                <ChevronRight size={16} />
              </button>
            </div>
          </div>
          <Preview key={d.id} url={url} doc={d} page={page} field={active} />
        </section>
        <section className="panel">
          <div className="panel-header">
            <h2>Extracted fields</h2>
            <span className="mono">{d.fields.length} fields</span>
          </div>
          {!d.fields.length ? (
            <Empty>
              No structured fields were extracted. Inspect the source text.
            </Empty>
          ) : (
            <div className="field-list">
              {d.fields.map((f, i) => (
                <button
                  key={i}
                  className={i === field ? "selected" : ""}
                  onClick={() => select(i)}
                >
                  <span>
                    {readable(f.key)}{" "}
                    <small className="mono">
                      p. {f.page}
                      {f.account_index !== null && f.account_index >= 0
                        ? " · acct " + (f.account_index + 1)
                        : ""}
                    </small>
                  </span>
                  <strong>{value(f.key, f.value)}</strong>
                </button>
              ))}
            </div>
          )}
          {active && (
            <div className="field-detail">
              <div className="eyebrow">Field provenance</div>
              <h3>{readable(active.key)}</h3>
              <dl>
                <dt>Original</dt>
                <dd>{printable(active.original)}</dd>
                <dt>Normalized</dt>
                <dd>{value(active.key, active.value)}</dd>
                <dt>Validation</dt>
                <dd>{readable(active.status)}</dd>
              </dl>
              <blockquote>{active.quote}</blockquote>
              {!["identifier", "enquiry"].includes(active.key) && (
                <button className="btn secondary" onClick={() => M("edit")}>
                  <Pencil size={14} />
                  Correct field
                </button>
              )}
            </div>
          )}
        </section>
      </div>
      <section className="panel">
        <div className="panel-header">
          <h2>Advisor evidence actions</h2>
          <FileSearch size={17} />
        </div>
        <div className="padded form-row">
          {d.kind === "report" && (
            <button className="btn secondary" onClick={() => M("coverage")}>
              <ScanText size={16} />
              Confirm account coverage
            </button>
          )}
          {["lender_letter", "noc"].includes(d.kind) ? (
            <button className="btn secondary" onClick={() => M("link")}>
              <Link2 size={16} />
              Link account identifiers
            </button>
          ) : (
            <span className="muted">
              Select lender correspondence to link different account
              identifiers.
            </span>
          )}
        </div>
      </section>
      {modal && (
        <Modal
          title={
            modal === "edit"
              ? "Correct extracted field"
              : modal === "link"
                ? "Link account identifiers"
                : "Confirm account coverage"
          }
          close={() => M("")}
        >
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const f = new FormData(e.currentTarget);
              const mutate = () =>
                modal === "edit"
                  ? api(docPath + "/fields/" + field, "PATCH", {
                      value: f.get("value"),
                    })
                  : modal === "coverage"
                    ? api(docPath + "/coverage", "POST", {
                        page: Number(f.get("page")),
                        quote: f.get("quote"),
                      })
                    : api(base + "/links", "POST", {
                        old_identifier: f.get("old"),
                        new_identifier: f.get("new"),
                        doc_id: d.id,
                        page: Number(f.get("page")),
                        quote: f.get("quote"),
                      });
              task(async () => {
                await mutate();
                M("");
              }, "Evidence recorded; verification updated");
            }}
          >
            {modal === "edit" ? (
              <label>
                Corrected {readable(active?.key || "value")}
                <input
                  required
                  name="value"
                  defaultValue={printable(active?.value)}
                />
              </label>
            ) : (
              <>
                {modal === "link" ? (
                  <>
                    <p>
                      Cite the wording in this document that explicitly links
                      both identifiers.
                    </p>
                    <div className="two">
                      <label>
                        Earlier identifier
                        <input name="old" required />
                      </label>
                      <label>
                        Later identifier
                        <input name="new" required />
                      </label>
                    </div>
                  </>
                ) : (
                  <p>
                    Identify the page and exact wording showing that this report
                    includes all accounts.
                  </p>
                )}
                <label>
                  Source page
                  <input
                    name="page"
                    type="number"
                    min={1}
                    max={d.pages.length}
                    defaultValue={page}
                    required
                  />
                </label>
                <label>
                  Exact supporting quote
                  <textarea rows={3} name="quote" required />
                </label>
              </>
            )}
            <button className="btn primary" disabled={busy}>
              Save {modal === "edit" ? "correction" : "evidence"}
            </button>
          </form>
        </Modal>
      )}
    </>
  );
}
