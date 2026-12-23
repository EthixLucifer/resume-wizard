import { useEffect, useState } from "react";
import {
  X,
  ChevronRight,
  Check,
  FileText,
  ArrowDownLeft,
  ArrowUpRight,
  Coins,
} from "lucide-react";
export type Obj = Record<string, any>;
export const fmt = (n: number = 0) => n.toLocaleString("en-US");
export const money = (n: number = 0) =>
  n ? "$" + n.toFixed(8).replace(/0{1,3}$/, "") : "$0.00";
export const split = (text: string) =>
  text
    .split(/,|\n/)
    .map((t) => t.trim())
    .filter(Boolean);
export const labels: Obj = {
  hitl_1: "Review skills",
  hitl_2: "Select projects",
  hitl_3: "Draft",
  exported: "Exported",
  analyzing: "Analysis paused",
  drafting: "Drafting paused",
  extracting: "Selection paused",
};
export async function api(path: string, body?: any, method?: string) {
  const form = body instanceof FormData;
  const headers: Record<string, string> = {};
  const token = sessionStorage.getItem("wizard-session");
  if (token) headers["X-Wizard-Session"] = token;
  if (!form && body) headers["Content-Type"] = "application/json";
  const r = await fetch("/api/" + path, {
    method: method || (body ? "POST" : "GET"),
    headers,
    body: form ? body : body ? JSON.stringify(body) : undefined,
  });
  if (r.status === 401 && token && path === "home") {
    sessionStorage.removeItem("wizard-session");
    window.location.replace("/#new");
    window.location.reload();
    throw Error("Please reopen your profile.");
  }
  if (!r.ok) {
    const e = await r.json().catch(() => null);
    throw Error(
      e?.detail ||
        "Could not complete this request. Check the server and try again.",
    );
  }
  return r.headers.get("content-disposition") ? r.blob() : r.json();
}
export function Modal({ title, close, children }: Obj) {
  useEffect(() => {
    function esc(e: KeyboardEvent) {
      if (e.key === "Escape") close();
    }
    window.addEventListener("keydown", esc);
    return () => window.removeEventListener("keydown", esc);
  }, [close]);
  return (
    <div
      className="shade"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) close();
      }}
    >
      <section role="dialog" aria-label={title} className="modal">
        <div className="between mb-5">
          <h2>{title}</h2>
          <button className="icon" onClick={close} aria-label="Close">
            <X />
          </button>
        </div>
        {children}
      </section>
    </div>
  );
}
export function Steps({ step }: { step: number }) {
  return (
    <div className="steps">
      {[
        "Job description",
        "Review skills",
        "Select projects",
        "Preview & export",
      ].map((t, i) => (
        <div className={step === i ? "active" : step > i ? "done" : ""} key={i}>
          <span>{step > i ? <Check size={14} /> : i + 1}</span>
          <b>{t}</b>
          {i !== 3 && <i />}
        </div>
      ))}
    </div>
  );
}
export function Usage({ u = {}, expanded = false }: Obj) {
  return (
    <div className="usage">
      <div className="row">
        <span>
          <ArrowDownLeft />
          {fmt(u.input_tokens)} input
        </span>
        <span>
          <ArrowUpRight />
          {fmt(u.output_tokens)} output
        </span>
        <span>
          <Coins />
          {money(u.cost_usd)} est.
        </span>
      </div>
      {expanded && (
        <>
          <p className="my-3">
            Per-resume totals include {fmt(u.cached_tokens)} cached input and{" "}
            {fmt(u.thinking_tokens)} thinking tokens. Costs use the configured
            USD rates. Your invoice may differ.
          </p>
          {u.incomplete && (
            <p className="warn">
              Some calls have no usage metadata. Totals are partial.
            </p>
          )}
          {(u.calls || []).map((v: Obj) => (
            <div key={v.id} className="item between">
              <div>
                <strong>{v.stage}</strong>
                <p>{v.model}</p>
              </div>
              <div className="text-right">
                {v.cost_usd == null ? "Unavailable" : money(v.cost_usd)}
                <p>
                  {fmt(v.input_tokens)} in · {fmt(v.output_tokens)} out
                </p>
              </div>
            </div>
          ))}
        </>
      )}
    </div>
  );
}
export function History({ sessions, open }: Obj) {
  return (
    <div>
      {!sessions.length && (
        <div className="blank">
          <FileText />
          Your saved resumes will appear here.
        </div>
      )}
      {sessions.map((s: Obj) => (
        <button key={s.id} className="history" onClick={() => open(s.id)}>
          <span className="tile">
            <FileText />
          </span>
          <div className="flex-1 min-w-0">
            <strong className="block truncate">{s.title}</strong>
            <p>
              {new Date(s.updated).toLocaleDateString(undefined, {
                month: "short",
                day: "numeric",
                year: "numeric",
              })}{" "}
              · {labels[s.status]}
            </p>
          </div>
          <Usage u={s.usage} />
          <ChevronRight />
        </button>
      ))}
    </div>
  );
}
export function Tags({ values, update }: Obj) {
  const [text, set] = useState("");
  function add() {
    update([...new Set([...values, ...split(text)])]);
    set("");
  }
  return (
    <div className="tags">
      {values.map((x: string) => (
        <span key={x}>
          {x}
          <button
            aria-label={"Remove " + x}
            onClick={() => update(values.filter((v: string) => v !== x))}
          >
            <X size={13} />
          </button>
        </span>
      ))}
      <input
        placeholder="+ Add item"
        value={text}
        onChange={(e) => set(e.target.value)}
        onBlur={add}
        onKeyDown={(e) => {
          if (["Enter", ","].includes(e.key)) {
            e.preventDefault();
            add();
          }
        }}
      />
    </div>
  );
}
