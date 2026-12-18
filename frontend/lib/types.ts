export type Field = {
  key: string;
  value: unknown;
  original: unknown;
  page: number;
  quote: string;
  bbox?: number[] | null;
  account_index: number | null;
  method: string;
  status: string;
};
export type Doc = {
  id: string;
  name: string;
  kind: string;
  date: string | null;
  bureau: string | null;
  coverage: string;
  pages: { number: number; text: string }[];
  accounts: Record<string, unknown>[];
  fields: Field[];
  error: string | null;
  method: string;
};
export type Rule = {
  id: string;
  type: string;
  account: string;
  expected: unknown;
  doc_id: string;
  page: number;
  quote: string;
  status: string;
  method: string;
  effective_date?: string | null;
};
export type Run = {
  id: string;
  rule_id: string;
  doc_id: string;
  date: string;
  outcome: string;
  reason: string;
  prior_pass_id?: string | null;
  evidence: Record<string, unknown>[];
};
export type Case = {
  id: string;
  name: string;
  reference: string;
  demo: boolean;
  documents: Doc[];
  rules: Rule[];
  runs: Run[];
  notes: unknown[];
  summary: string;
  letter: string;
  follow_up: boolean;
  decisions?: Record<string, { status: string; note: string }>;
  audit: Record<string, unknown>[];
};
export type Screen =
  | "Overview"
  | "Case workspace"
  | "Report comparison"
  | "Verification centre"
  | "Evidence viewer"
  | "Investigation report"
  | "Evaluation";
export type Change = {
  lender: string;
  identifier: string;
  field: string;
  before: unknown;
  after: unknown;
  category: string;
  reason: string;
};
export type Task = (
  action: () => Promise<unknown>,
  success?: string,
) => Promise<void>;
export type Nav = (page: Screen, doc?: string, field?: number) => void;
export function printable(v: unknown): string {
  return v == null || v === ""
    ? "Unknown"
    : typeof v === "object"
      ? JSON.stringify(v)
      : String(v);
}
export const readable = (s: string) =>
  s
    .replaceAll("_", " ")
    .toLowerCase()
    .replace(/^./, (c) => c.toUpperCase());
export function date(s?: string | null) {
  if (!s) return "Undated";
  const d = new Date(s.length === 10 ? s + "T12:00:00" : s);
  return Number.isNaN(+d)
    ? s
    : d.toLocaleDateString("en-IN", {
        day: "numeric",
        month: "short",
        year: "numeric",
      });
}
export function value(key: string, v: unknown) {
  if (v == null || v === "") return key === "account" ? "Not listed" : "Unknown";
  if (/balance|amount|overdue|limit/i.test(key) && !Number.isNaN(Number(v)))
    return "₹" + Number(v).toLocaleString("en-IN");
  return printable(v);
}
export async function api<T>(
  path: string,
  method = "GET",
  body?: unknown,
): Promise<T> {
  const form = body instanceof FormData;
  const r = await fetch("/api/" + path, {
    method,
    cache: "no-store",
    headers: body && !form ? { "Content-Type": "application/json" } : undefined,
    body: body ? (form ? body : JSON.stringify(body)) : undefined,
  });
  if (!r.ok) {
    let message = "Request failed (" + r.status + ").";
    try {
      const x = await r.json();
      if (typeof x.detail === "string") message = x.detail;
      else if (Array.isArray(x.detail))
        message = x.detail.map((i: { msg: string }) => i.msg).join(". ");
    } catch {}
    throw new Error(message);
  }
  return r.status === 204 ? (null as T) : r.json();
}
export const problem = (r: Run) =>
  ["FAIL", "REGRESSION_DETECTED"].includes(r.outcome);
export function latest(c: Case) {
  const m = new Map<string, Run>();
  for (const r of [...c.runs].sort((a, b) =>
    String(a.date).localeCompare(String(b.date)),
  )) {
    if (!["NOT_APPLICABLE"].includes(r.outcome)) m.set(r.rule_id, r);
  }
  return [...m.values()];
}
