import { useState, useRef } from "react";
import { api, Obj, Modal, split } from "./common";
import {
  Check,
  Undo2,
  Redo2,
  Download,
  Sparkles,
  ArrowUp,
  ArrowDown,
  Trash2,
  Plus,
  Save,
  Scan,
  ChartNoAxesColumn,
  X,
  SendHorizontal,
  FileText,
} from "lucide-react";

function rect([x, y, w, h]: number[]) {
  return { left: x + "%", top: y + "%", width: w + "%", height: h + "%" };
}
function apply(d: Obj, path: string, value: string) {
  const a = structuredClone(d),
    keys = path.slice(1).split("/");
  if (keys[0] === "skills")
    a.skills[Object.keys(a.skills)[+keys[1]]] = split(value);
  else {
    let item = a;
    for (let k of keys.slice(0, -1)) item = item[k];
    item[keys.at(-1)!] = value.trim();
  }
  return a;
}
export function Editor({ s, run, receive, refresh, flash }: Obj) {
  const d = s.draft_resume_json,
    proof = s.proof;
  const [edit, E] = useState<Obj | null>(null),
    [text, T] = useState(""),
    [prev, P] = useState<Obj[]>([]),
    [next, N] = useState<Obj[]>([]),
    [ats, A] = useState(false),
    [gap, G] = useState(false);
  const [query, Q] = useState(""),
    [changes, C] = useState<Obj[]>([]),
    [log, L] = useState<Obj[]>([]);
  const saved = useRef(false);
  const terms: string[] = s.hitl1_approved.ats_keywords,
    visible = [
      d.summary,
      ...Object.values(d.skills).flat(),
      ...d.entries.flatMap((v: Obj) => [v.title, ...v.bullets]),
      ...s.hitl2_approved.flatMap((v: Obj) => [
        v.company_name,
        v.role_title,
        ...v.tech_stack,
      ]),
    ]
      .join(" ")
      .toLowerCase();
  const covered = (x: string) => visible.includes(x.toLowerCase());
  const path = "sessions/" + s.thread_id + "/edit";
  function process(action: string, updated = d, mode = "", after?: () => void) {
    if (saved.current) return;
    saved.current = true;
    run(
      action === "fit"
        ? "Fitting to one page"
        : action === "save"
          ? "Saving and checking layout"
          : "Verifying export",
      async () => {
        const result = await api(path, { draft: updated, action });
        if (result instanceof Blob) {
          const link = document.createElement("a");
          link.href = URL.createObjectURL(result);
          link.download =
            s.template.personal_info.full_name + " — Resume." + action;
          link.click();
          setTimeout(() => URL.revokeObjectURL(link.href), 2000);
          receive({ ...s, status: "exported" });
          flash("One-page export ready");
        } else {
          if (mode === "undo") {
            N([d, ...next]);
            P(prev.slice(0, -1));
          } else if (mode === "redo") {
            P([...prev, d]);
            N(next.slice(1));
          } else if (
            JSON.stringify(result.draft_resume_json) !== JSON.stringify(d)
          ) {
            P([...prev.slice(-29), d]);
            N([]);
          }
          receive(result);
          E(null);
          if (mode !== "patch") C([]);
          if (action === "fit")
            flash(
              result.proof.count === 1
                ? "Fits on one page"
                : "Still too long. Shorten the longest bullets.",
            );
          else if (updated === d) flash("Draft saved");
        }
        after?.();
        await refresh();
      },
    ).finally(() => (saved.current = false));
  }
  function commit() {
    if (!edit) return;
    if (!text.trim() || text.trim() === edit.value) {
      E(null);
      return;
    }
    process("save", apply(d, edit.path, text));
  }
  function bullet(action: string) {
    if (!edit) return;
    const [, , i, , n] = edit.path.split("/"),
      draft = structuredClone(d),
      list = draft.entries[+i].bullets;
    if (action === "add") {
      const v = window.prompt("New bullet");
      if (!v?.trim()) return;
      list.splice(+n + 1, 0, v.trim());
    } else if (action === "delete") {
      if (list.length <= 1) {
        flash("Keep at least one bullet.");
        return;
      }
      list.splice(+n, 1);
    } else {
      const dest = +n + (action === "up" ? -1 : 1);
      if (dest < 0 || dest >= list.length) return;
      [list[dest], list[n]] = [list[n], list[dest]];
    }
    process("save", draft);
  }
  function ask(q: string) {
    if (!q.trim()) return;
    Q("");
    if (/\bfit\b|auto.?fit/i.test(q)) return process("fit");
    run("Reviewing your draft", async () => {
      const result = await api(path, { action: "ask", draft: d, request: q });
      receive({ ...s, usage: result.usage });
      L([...log, { q, a: result.message }]);
      C(result.patches);
      await refresh();
    });
  }
  return (
    <>
      <div className="tools">
        <div className="row">
          <button
            title="Undo"
            className="icon"
            disabled={!prev.length}
            onClick={() => process("save", prev.at(-1), "undo")}
          >
            <Undo2 />
          </button>
          <button
            title="Redo"
            className="icon"
            disabled={!next.length}
            onClick={() => process("save", next[0], "redo")}
          >
            <Redo2 />
          </button>
          <button className="btn" onClick={() => process("save")}>
            <Save />
            Save draft
          </button>
          <button className="btn" onClick={() => G(true)}>
            Skills gap report
          </button>
        </div>
        <div className="row">
          <button className="btn" onClick={() => process("fit")}>
            <Scan />
            Auto-fit to 1 page
          </button>
          {["docx", "pdf"].map((x) => (
            <button
              key={x}
              disabled={proof.count !== 1}
              className={"btn " + (x === "pdf" ? "primary" : "")}
              onClick={() => process(x)}
            >
              <Download />
              Export {x === "pdf" ? "PDF" : "Word"}
            </button>
          ))}
        </div>
      </div>
      {proof.engine === "Fallback PDF" && (
        <p className="warn mb-3">
          LibreOffice is unavailable. This preview verifies the PDF only. Word
          may reflow on your system.
        </p>
      )}
      <div className="workspace">
        <div className="min-w-0">
          <div className={"fit between " + (proof.count > 1 ? "over" : "")}>
            <div className="row">
              <span>
                <i style={{ width: proof.filled + "%" }} />
              </span>
              {proof.count === 1
                ? proof.filled + "% filled · 1/1 page"
                : "Overflow · +" +
                  proof.overflow +
                  " lines on " +
                  (proof.count - 1) +
                  " more page(s)"}
            </div>
            <button className="link" onClick={() => A(!ats)}>
              <ChartNoAxesColumn />
              ATS {terms.filter(covered).length}/{terms.length}
            </button>
          </div>
          {ats && (
            <div className="tags mb-3">
              {terms.map((t) => (
                <span key={t} className={covered(t) ? "yes" : ""}>
                  {covered(t) && <Check size={13} />}
                  {t}
                </span>
              ))}
            </div>
          )}
          {proof.pages.map((p: Obj, i: number) => (
            <div key={i} className={"proof " + (i ? "extra" : "")}>
              <img
                src={"data:image/png;base64," + p.image}
                alt={"Resume proof page " + (i + 1)}
              />
              {p.fields.map((f: Obj, k: number) => (
                <button
                  key={k}
                  aria-label={"Edit " + f.value}
                  title="Click to edit"
                  style={rect(f.rect)}
                  className="target"
                  onClick={() => {
                    E({ ...f, page: i });
                    T(f.value);
                  }}
                />
              ))}
              {p.links.map((a: Obj, k: number) => (
                <a
                  className="target"
                  key={k}
                  href={a.url}
                  target="_blank"
                  rel="noreferrer"
                  aria-label={a.url}
                  style={rect(a.rect)}
                />
              ))}
              {edit?.page === i && (
                <div className="inline" style={{ top: edit.rect[1] + "%" }}>
                  <textarea
                    aria-label="Edit text"
                    autoFocus
                    value={text}
                    onBlur={commit}
                    onKeyDown={(e) => {
                      if (e.key === "Escape") {
                        e.preventDefault();
                        E(null);
                      }
                      if (e.key === "Enter" && !e.shiftKey) {
                        e.preventDefault();
                        commit();
                      }
                    }}
                    onChange={(e) => T(e.target.value)}
                  />
                  <div className="row" onMouseDown={(e) => e.preventDefault()}>
                    {edit.path.includes("/bullets/") && (
                      <>
                        <button title="Move up" onClick={() => bullet("up")}>
                          <ArrowUp />
                        </button>
                        <button
                          title="Move down"
                          onClick={() => bullet("down")}
                        >
                          <ArrowDown />
                        </button>
                        <button
                          title="Add bullet"
                          onClick={() => bullet("add")}
                        >
                          <Plus />
                        </button>
                        <button
                          title="Delete bullet"
                          onClick={() => bullet("delete")}
                        >
                          <Trash2 />
                        </button>
                      </>
                    )}
                    <button className="ml-auto" onClick={() => E(null)}>
                      Cancel
                    </button>
                    <button className="link" onClick={commit}>
                      Apply <Check />
                    </button>
                  </div>
                </div>
              )}
            </div>
          ))}
          {proof.count > 5 && (
            <p>
              Showing the first five pages. Shorten the content before export.
            </p>
          )}
        </div>
        <section className="panel assistant">
          <h2 className="row">
            <Sparkles />
            AI copilot
          </h2>
          <p className="my-3">
            Click text on the page to edit it, or ask for a rewrite. Your
            profile details stay locked.
          </p>
          {[
            "Tighten the summary",
            "Shorten the longest bullets",
            "Fit onto one page",
          ].map((q) => (
            <button className="suggest" key={q} onClick={() => ask(q)}>
              {q}
            </button>
          ))}
          <div className="chat">
            {log.map((v, i) => (
              <div key={i}>
                <strong>{v.q}</strong>
                <p>{v.a}</p>
              </div>
            ))}
          </div>
          {changes.map((v, i) => (
            <div className="change" key={i}>
              <small>
                {v.path === "/summary"
                  ? "Summary"
                  : d.entries[+v.path.split("/")[2]].title}
              </small>
              <del>{v.before}</del>
              <p>{v.value}</p>
              <div className="row">
                <button
                  className="link"
                  onClick={() =>
                    process(
                      "save",
                      apply(d, v.path, v.accepted ? v.before : v.value),
                      "patch",
                      () =>
                        C(
                          changes.map((x, k) =>
                            k === i ? { ...x, accepted: !x.accepted } : x,
                          ),
                        ),
                    )
                  }
                >
                  {v.accepted ? "Revert" : "Accept"}
                </button>
                <button onClick={() => C(changes.filter((_, n) => i !== n))}>
                  Dismiss
                </button>
              </div>
            </div>
          ))}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              ask(query);
            }}
          >
            <textarea
              maxLength={1000}
              value={query}
              onChange={(e) => Q(e.target.value)}
              placeholder="Ask for an edit…"
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  ask(query);
                }
              }}
            />
            <button aria-label="Send" disabled={!query.trim()}>
              <SendHorizontal />
            </button>
          </form>
          <details className="mt-5">
            <summary>Editable sections</summary>
            {proof.pages.flatMap((p: Obj, i: number) =>
              p.fields.map((f: Obj, n: number) => (
                <button
                  className="suggest truncate"
                  key={i + "-" + n}
                  onClick={() => {
                    E({ ...f, page: i });
                    T(f.value);
                    document.querySelectorAll(".proof")[i]?.scrollIntoView();
                  }}
                >
                  {f.value}
                </button>
              )),
            )}
          </details>
        </section>
      </div>
      {gap && (
        <Modal title="Skills gap report" close={() => G(false)}>
          <p>
            For your review only. This report stays outside the exported resume.
          </p>
          {s.gap_report.length ? (
            s.gap_report.map((x: Obj) => (
              <div className="item" key={x.skill}>
                <strong>{x.skill}</strong>
                <p>{x.next_step}</p>
              </div>
            ))
          ) : (
            <p className="mt-4">No outstanding gaps.</p>
          )}
        </Modal>
      )}
    </>
  );
}
