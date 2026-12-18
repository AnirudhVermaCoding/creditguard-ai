"use client";
import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  ArrowRight,
  ArrowUpRight,
  ChevronRight,
  ClipboardList,
  FileCheck2,
  FileSearch,
  Folder,
  FolderOpen,
  FolderPlus,
  GitCompareArrows,
  History,
  LayoutDashboard,
  ListChecks,
  LockKeyhole,
  Menu,
  PanelLeftClose,
  Plus,
  ShieldCheck,
  TriangleAlert,
  X,
} from "lucide-react";
import { api, Case, latest, Nav, problem, Screen, Task } from "../lib/types";
import { Brand, Dossier, Empty, Modal, Status } from "../components/ui";
import { CaseView, Compare, Rules, Report } from "../components/case";
import Evidence from "../components/evidence";
import Evaluation from "../components/evaluation";
const sections = [
  ["Overview", LayoutDashboard],
  ["Case workspace", FolderOpen],
  ["Report comparison", GitCompareArrows],
  ["Verification centre", ListChecks],
  ["Evidence viewer", FileSearch],
  ["Investigation report", ClipboardList],
  ["Evaluation", Activity],
] as const;
const slugs = sections.map(([s]) => s.toLowerCase().replaceAll(" ", "-"));
export default function App() {
  const [page, setPage] = useState<Screen>("Overview"),
    [cases, setCases] = useState<Case[]>([]),
    [id, setId] = useState(""),
    [doc, setDoc] = useState(""),
    [field, setField] = useState<number | undefined>(),
    [menu, setMenu] = useState(false),
    [modal, setModal] = useState(""),
    [busy, setBusy] = useState(false),
    [ready, setReady] = useState(false),
    [error, setError] = useState(""),
    [toast, setToast] = useState("");
  const current = cases.find((c) => c.id === id) ?? cases[0];
  const refresh = useCallback(async () => {
    const data = await api<{ cases: Case[] }>("cases");
    setCases(data.cases);
  }, []);
  useEffect(() => {
    refresh()
      .catch((e) => setError(e.message))
      .finally(() => setReady(true));
    const route = () => {
      const h = location.hash.slice(1).split("/");
      const i = slugs.indexOf(h[0]);
      setPage(i < 0 ? "Overview" : sections[i][0]);
      setId(h[1] || "");
      setDoc(h[2] || "");
      setField(h[3] !== undefined ? Number(h[3]) : undefined);
      setMenu(false);
    };
    route();
    window.addEventListener("hashchange", route);
    return () => window.removeEventListener("hashchange", route);
  }, [refresh]);
  useEffect(() => {
    if (!toast) return;
    const t = setTimeout(() => setToast(""), 4000);
    return () => clearTimeout(t);
  }, [toast]);
  const go = (p: Screen, caseId = "", document = "", fieldIndex?: number) => {
    setPage(p);
    setMenu(false);
    setId(caseId);
    setDoc(document);
    setField(fieldIndex);
    location.hash = [
      p.toLowerCase().replaceAll(" ", "-"),
      caseId,
      document,
      fieldIndex?.toString(),
    ]
      .filter((x) => x !== undefined)
      .join("/")
      .replace(/\/+$/, "");
    window.scrollTo(0, 0);
  };
  const nav: Nav = (s, d, f) => go(s, current?.id || "", d, f);
  const task: Task = async (action, success) => {
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      await action();
      await refresh();
      if (success) setToast(success);
    } catch (e) {
      const message =
        e instanceof Error ? e.message : "Could not complete that action.";
      setError(message);
      window.dispatchEvent(new CustomEvent("cg-error", { detail: message }));
    } finally {
      setBusy(false);
    }
  };
  const demo = () =>
    task(async () => {
      const c = await api<Case>("demo", "POST");
      go("Case workspace", c.id);
    }, "Demo case opened");
  const tot = cases.flatMap((c) => latest(c));
  const latestRegs = tot.filter((r) => r.outcome === "REGRESSION_DETECTED");
  const pending = cases.reduce(
    (n, c) => n + c.rules.filter((r) => r.status === "pending").length,
    0,
  );
  const stats = [
    [Folder, "Active cases", cases.length],
    [TriangleAlert, "Open findings", tot.filter(problem).length],
    [History, "Regressions", latestRegs.length],
    [FileCheck2, "Awaiting approval", pending],
  ] as const;
  return (
    <div className="app-shell">
      <a className="skip" href="#main">
        Skip to content
      </a>
      {menu && (
        <button
          className="scrim"
          aria-label="Close navigation"
          onClick={() => setMenu(false)}
        />
      )}
      <aside className={"sidebar " + (menu ? "open" : "")}>
        <div className="sidebar-head">
          <Brand />
          <button
            className="icon mobile"
            aria-label="Close navigation"
            onClick={() => setMenu(false)}
          >
            <PanelLeftClose />
          </button>
        </div>
        <div className="sidebar-scroll">
          <div className="nav-caption">Workspace</div>
          <nav aria-label="Workspace">
            {sections.map(([name, Icon], i) => (
              <div key={name}>
                {i === 6 && (
                  <div className="nav-caption separated">Engineering</div>
                )}
                <button
                  aria-current={page === name ? "page" : undefined}
                  className={"nav-link " + (page === name ? "active" : "")}
                  onClick={() => nav(name)}
                >
                  <Icon size={17} />
                  {name}
                </button>
              </div>
            ))}
          </nav>
          {current && (
            <div className="active-side">
              <div className="nav-caption">Selected case</div>
              <button onClick={() => nav("Case workspace")}>
                <span className="small-icon">
                  <FolderOpen size={16} />
                </span>
                <span>
                  {current.name}
                  <small>{current.reference}</small>
                </span>
                <ChevronRight size={14} />
              </button>
            </div>
          )}
        </div>
        <button className="privacy" onClick={() => setModal("privacy")}>
          <LockKeyhole size={17} />
          <span>
            Local workspace<small>Privacy & processing</small>
          </span>
          <ChevronRight size={14} />
        </button>
      </aside>
      <div className="main-wrap">
        <header>
          <div className="crumb">
            <button
              className="icon mobile"
              onClick={() => setMenu(true)}
              aria-label="Open navigation"
            >
              <Menu size={20} />
            </button>
            <span>Advisor workspace</span>
            <ChevronRight size={14} />
            <strong>{page}</strong>
          </div>
          <div className="header-right">
            <span className="live-dot" />
            Local session<span className="avatar">AD</span>
          </div>
        </header>
        <main id="main" aria-busy={busy}>
          {error && (
            <div className="notice err" role="alert">
              <TriangleAlert size={17} />
              <span>{error}</span>
              <button onClick={() => task(refresh)}>Retry connection</button>
              <button
                className="icon"
                aria-label="Dismiss error"
                onClick={() => setError("")}
              >
                <X size={16} />
              </button>
            </div>
          )}
          <div className="page-heading">
            <div>
              <div className="eyebrow">
                <span className="line" />
                {page === "Overview"
                  ? "Advisor desk"
                  : page === "Evaluation"
                    ? "Engineering desk"
                    : current?.reference || "Advisor desk"}
              </div>
              <h1>{page === "Overview" ? "Workspace overview" : page}</h1>
            </div>
            {page === "Overview" && (
              <button className="btn secondary" onClick={() => setModal("new")}>
                <Plus size={16} />
                New case
              </button>
            )}
            {page !== "Overview" && page !== "Evaluation" && current && (
              <select
                aria-label="Selected case"
                value={current.id}
                onChange={(e) => go(page, e.target.value)}
              >
                {cases.map((c) => (
                  <option value={c.id} key={c.id}>
                    {c.reference} · {c.name}
                  </option>
                ))}
              </select>
            )}
          </div>
          {page === "Overview" ? (
            <>
              <section className="hero">
                <div className="hero-text">
                  <div className="hero-kicker">
                    <span />
                    Synthetic case study
                  </div>
                  <h2>
                    Verify what changed.
                    <br />
                    <em>Remember what was fixed.</em>
                  </h2>
                  <p>
                    Trace one disputed loan from a lender’s promise to the
                    moment it returns on a credit report.
                  </p>
                  <button
                    disabled={busy || !ready}
                    className="btn mint"
                    onClick={demo}
                  >
                    Explore demo case <ArrowRight size={17} />
                  </button>
                </div>
                <Dossier />
              </section>
              <div className="stat-strip">
                {stats.map(([Icon, label, num]) => (
                  <div key={label}>
                    <div className="stat-label">
                      <Icon size={16} />
                      {label}
                    </div>
                    <strong>{ready && !error ? num : "—"}</strong>
                  </div>
                ))}
              </div>
              <section className="panel">
                <div className="panel-header">
                  <div>
                    <div className="eyebrow">Case register</div>
                    <h2>Advisor cases</h2>
                  </div>
                  <span className="mono">
                    {cases.length} {cases.length === 1 ? "case" : "cases"}
                  </span>
                </div>
                {cases.length > 0 ? (
                  <div className="table-scroll">
                    <table>
                      <thead>
                        <tr>
                          <th>Case</th>
                          <th>Documents</th>
                          <th>Latest check</th>
                          <th />
                        </tr>
                      </thead>
                      <tbody>
                        {cases.map((c) => (
                          <tr key={c.id}>
                            <td>
                              <strong>{c.name}</strong>
                              <small className="mono">{c.reference}</small>
                            </td>
                            <td>{c.documents.length}</td>
                            <td>
                              <Status
                                s={
                                  latest(c).at(-1)?.outcome || "Awaiting review"
                                }
                              />
                            </td>
                            <td>
                              <button
                                className="text-action"
                                onClick={() => go("Case workspace", c.id)}
                              >
                                Open <ArrowUpRight size={15} />
                              </button>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <div className="register-empty">
                    <div className="small-icon">
                      <FolderPlus size={23} />
                    </div>
                    <div>
                      <strong>
                        {ready
                          ? "Your case register is ready"
                          : "Loading cases…"}
                      </strong>
                      <p>
                        {ready
                          ? "Open the demo or create a case to begin a review."
                          : "Reading the local session."}
                      </p>
                    </div>
                  </div>
                )}
              </section>
            </>
          ) : page === "Evaluation" ? (
            <Evaluation />
          ) : !current ? (
            <section className="panel padded">
              <Empty>
                {ready
                  ? "Open a case to use this workspace."
                  : "Loading the case workspace…"}
              </Empty>
              {ready && (
                <button className="btn primary" disabled={busy} onClick={demo}>
                  Explore demo case <ArrowRight size={16} />
                </button>
              )}
            </section>
          ) : (
            <div key={current.id + page}>
              {page === "Case workspace" ? (
                <CaseView
                  c={current}
                  nav={nav}
                  task={task}
                  busy={busy}
                  remove={() => {
                    go("Overview");
                  }}
                />
              ) : page === "Report comparison" ? (
                <Compare c={current} nav={nav} />
              ) : page === "Verification centre" ? (
                <Rules c={current} nav={nav} task={task} busy={busy} />
              ) : page === "Evidence viewer" ? (
                <Evidence
                  c={current}
                  nav={nav}
                  initial={doc}
                  focus={field}
                  task={task}
                  busy={busy}
                />
              ) : (
                <Report c={current} task={task} busy={busy} />
              )}
            </div>
          )}
          <footer>
            <span>
              <ShieldCheck size={13} /> CreditGuard AI
            </span>
            <span>Financial record verification</span>
          </footer>
        </main>
      </div>
      {modal === "new" && (
        <Modal title="Create a case" close={() => setModal("")}>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const f = new FormData(e.currentTarget);
              task(async () => {
                const c = await api<Case>("cases", "POST", {
                  name: f.get("name"),
                  ...(f.get("reference")
                    ? { reference: f.get("reference") }
                    : {}),
                });
                setModal("");
                go("Case workspace", c.id);
              }, "Case created");
            }}
          >
            <label>
              Case label
              <input
                name="name"
                required
                maxLength={80}
                placeholder="Customer alias or internal label"
              />
            </label>
            <label>
              Case reference (optional)
              <input
                name="reference"
                maxLength={50}
                placeholder="Assigned automatically"
              />
            </label>
            <button className="btn primary" disabled={busy}>
              Create case
            </button>
          </form>
        </Modal>
      )}
      {modal === "privacy" && (
        <Modal title="Privacy & processing" close={() => setModal("")}>
          <p>
            Documents stay in the local workspace by default. Each upload
            requires consent. Optional external inference requires a configured
            provider and explicit consent for that document.
          </p>
          <p>
            Use an alias when naming a case. Deleting a case removes its
            associated records from the active workspace. The demo contains
            fictional financial records.
          </p>
        </Modal>
      )}
      {toast && (
        <div role="status" className="toast">
          <ShieldCheck size={16} />
          {toast}
        </div>
      )}
      {busy && (
        <div className="working" role="status">
          Processing…
        </div>
      )}
    </div>
  );
}
