import {
  ArrowUpRight,
  Check,
  Circle,
  FileText,
  ShieldCheck,
  X,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { readable } from "../lib/types";
export function Brand() {
  return (
    <div className="brand">
      <span className="brand-mark">
        <ShieldCheck size={25} strokeWidth={1.7} />
      </span>
      <span>
        CreditGuard<span className="brand-ai">AI</span>
      </span>
    </div>
  );
}
export function Status({ s }: { s: string }) {
  const color = /regression|^fail$|contradict/i.test(s)
    ? "red"
    : /pending|insufficient|incomplete|ambiguous|unknown|needs|review/i.test(s)
      ? "amber"
      : /pass|approved|complete|verified|ready/i.test(s)
        ? "green"
        : "neutral";
  return (
    <span className={"status " + color}>
      <Circle aria-hidden size={6} fill="currentColor" />
      {readable(s)}
    </span>
  );
}
export function Empty({ children }: { children: React.ReactNode }) {
  return (
    <div className="empty">
      <FileText size={23} />
      <p>{children}</p>
    </div>
  );
}
export function Modal({
  title,
  close,
  children,
}: {
  title: string;
  close: () => void;
  children: React.ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    const receive = (e: Event) => setError((e as CustomEvent<string>).detail);
    window.addEventListener("cg-error", receive);
    return () => window.removeEventListener("cg-error", receive);
  }, []);
  useEffect(() => {
    ref.current?.showModal();
  }, []);
  return (
    <dialog
      ref={ref}
      onCancel={close}
      onClick={(e) => {
        if (e.target === ref.current) close();
      }}
    >
      <div className="dialog-body">
        <div className="section-head">
          <h2>{title}</h2>
          <button className="icon" aria-label="Close dialog" onClick={close}>
            <X size={18} />
          </button>
        </div>
        {error && (
          <p className="notice err" role="alert">
            {error}
          </p>
        )}
        {children}
      </div>
    </dialog>
  );
}
export function SourceButton({
  children,
  onClick,
}: {
  children: React.ReactNode;
  onClick: () => void;
}) {
  return (
    <button className="text-action" onClick={onClick}>
      <FileText size={15} />
      {children}
      <ArrowUpRight size={14} />
    </button>
  );
}
export function Dossier() {
  return (
    <div className="dossier" aria-hidden="true">
      <div className="gridpaper" />
      <div className="sheet sheet-back">
        <span>REPORT SNAPSHOT</span>
        <i />
        <i />
        <i />
        <i />
      </div>
      <div className="sheet sheet-front">
        <span className="paper-brand">
          <ShieldCheck size={15} /> CREDITGUARD
        </span>
        <div className="paper-line" />
        <strong>Case record</strong>
        <em>CG-1042</em>
        <div className="tiny-bars" />
        <i />
        <i />
        <div className="seal">
          <Check size={22} strokeWidth={2} />
        </div>
      </div>
      <div className="case-stamp">CG / 1042</div>
    </div>
  );
}
