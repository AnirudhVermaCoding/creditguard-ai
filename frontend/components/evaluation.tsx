import { useEffect, useState } from "react";
import { Activity, ArrowDownToLine } from "lucide-react";
import { api, readable } from "../lib/types";
import { Empty } from "./ui";
function tree(v: unknown, key = ""): React.ReactNode {
  if (v == null) return <span className="muted">Unavailable</span>;
  if (typeof v === "number")
    return (
      <span className="metric-number">
        {Number.isInteger(v)
          ? v.toLocaleString("en-IN")
          : v.toLocaleString("en-IN", { maximumFractionDigits: 4 })}
      </span>
    );
  if (typeof v === "boolean") return v ? "Yes" : "No";
  if (typeof v === "string") return v;
  if (Array.isArray(v))
    return (
      <ul>
        {v.map((n, i) => (
          <li key={i}>{tree(n, key)}</li>
        ))}
      </ul>
    );
  const obj = v as Record<string, unknown>;
  return (
    <dl className="metric-list">
      {Object.entries(obj).map(([k, n]) => (
        <div key={k}>
          <dt>{readable(k)}</dt>
          <dd>
            {typeof n === "object" && n !== null ? (
              <details>
                <summary>View {readable(k).toLowerCase()}</summary>
                {tree(n, k)}
              </details>
            ) : (
              tree(n, k)
            )}
          </dd>
        </div>
      ))}
    </dl>
  );
}
type Score = {
  cases?: number;
  outcome_accuracy?: number;
  discrepancy?: { f1?: number };
  regression?: { recall?: number };
  abstention_rate?: number;
};
const num = (v?: number | null) =>
  v == null ? "—" : v.toLocaleString("en-IN", { maximumFractionDigits: 3 });
function Headline({ data }: { data: Record<string, unknown> }) {
  const datasets = (data.datasets || {}) as Record<string, Score>;
  const comp = (data.comparisons || {}) as {
    all_eligible?: Record<string, Score>;
    single_prompt?: Record<string, Score> & { model?: string };
  };
  const rows: [string, Score | undefined][] = [
    ...Object.entries(datasets).map(
      ([k, s]) => [readable(k), s] as [string, Score],
    ),
    ["Simple diff baseline, all cases", comp.all_eligible?.naive],
    [
      `Single prompt (${comp.single_prompt?.model || "local model"}), subset`,
      comp.single_prompt?.llm,
    ],
    ["CreditGuard on the same subset", comp.single_prompt?.proposed],
  ];
  return (
    <div className="table-scroll">
      <table>
        <thead>
          <tr>
            <th>Set</th>
            <th>Cases</th>
            <th>Outcome accuracy</th>
            <th>Discrepancy F1</th>
            <th>Regression recall</th>
            <th>Abstention rate</th>
          </tr>
        </thead>
        <tbody>
          {rows
            .filter(([, s]) => s)
            .map(([name, s]) => (
              <tr key={name}>
                <td>{name}</td>
                <td>{num(s?.cases)}</td>
                <td>{num(s?.outcome_accuracy)}</td>
                <td>{num(s?.discrepancy?.f1)}</td>
                <td>{num(s?.regression?.recall)}</td>
                <td>{num(s?.abstention_rate)}</td>
              </tr>
            ))}
        </tbody>
      </table>
    </div>
  );
}
export default function Evaluation() {
  const [data, set] = useState<Record<string, unknown> | null>(null),
    [err, E] = useState("");
  useEffect(() => {
    api<Record<string, unknown>>("evaluation")
      .then(set)
      .catch((e) => E(e.message));
  }, []);
  return (
    <section className="panel">
      <div className="panel-header">
        <div>
          <div className="eyebrow">Benchmark results</div>
          <h2>Engineering evaluation</h2>
        </div>
        {data && (
          <a
            className="btn secondary"
            download="results.json"
            href="/api/evaluation"
          >
            <ArrowDownToLine size={15} />
            Results JSON
          </a>
        )}
      </div>
      {err ? (
        <Empty>{err}</Empty>
      ) : !data ? (
        <Empty>Reading benchmark results…</Empty>
      ) : (
        <div className="padded">
          <div className="notice">
            <Activity size={18} />
            <span>
              Measurements from the saved evaluation run, the same file as
              evaluation/results.md. Real-document validation is pending.
              Expand a section below for every metric and confusion count.
            </span>
          </div>
          <Headline data={data} />
          {tree(data)}
        </div>
      )}
    </section>
  );
}
