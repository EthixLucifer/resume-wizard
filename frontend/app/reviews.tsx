import { useState } from "react";
import {
  ArrowRight,
  Plus,
  X,
  RefreshCw,
  ArrowLeftRight,
  BriefcaseBusiness,
  Folder,
  CheckCircle2,
  CircleAlert,
  Undo2,
} from "lucide-react";
import { Obj, Tags, Modal, split, api } from "./common";
import { ProjectForm } from "./library";
export function Skills({ s, advance }: Obj) {
  const {
    jd_analysis: j,
    resume_match_analysis: m,
    hitl_checkpoint: h,
    tailoring_directives: tips,
  } = s.uq_agent_output;
  const [a, A] = useState<Obj>({
    must_have_skills: j.must_have_skills,
    nice_to_have_skills: j.nice_to_have_skills,
    ats_keywords: j.ats_keywords,
    confirmed: [],
    answers: h.questions.map(() => ""),
  });
  const gaps = [
    ...new Set([
      ...m.missing_gaps,
      ...split(s.optional_skills_input),
      ...a.must_have_skills,
      ...a.nice_to_have_skills,
      ...a.ats_keywords,
    ]),
  ].filter(
    (x) =>
      !m.exact_matches.some((v: string) => v.toLowerCase() === x.toLowerCase()),
  );
  const update = (k: string, v: any) => A((old: Obj) => ({ ...old, [k]: v }));
  return (
    <>
      <div className="heading between">
        <div>
          <h1>Review skills</h1>
          <p>
            {[j.role_title, j.seniority_level, j.location_constraint]
              .filter(Boolean)
              .join(" · ")}
          </p>
        </div>
        <span className="score">{m.match_score_estimate}% match</span>
      </div>
      <div className="panel stack">
        {Object.entries({
          must_have_skills: "Required skills",
          nice_to_have_skills: "Preferred skills",
          ats_keywords: "ATS keywords",
        }).map(([k, v]) => (
          <div key={k}>
            <h3>{v}</h3>
            <Tags
              values={a[k]}
              update={(values: string[]) => update(k, values)}
            />
          </div>
        ))}
        <details>
          <summary>Evidence & tailoring suggestions</summary>
          <p className="my-3">
            Exact matches · {m.exact_matches.join(", ") || "None found"}
          </p>
          {m.partial_or_transferable.map((v: Obj, i: number) => (
            <p key={i}>
              {v.jd_requirement} — {v.resume_evidence}
            </p>
          ))}
          {tips.map((t: Obj, i: number) => (
            <p className="mb-2" key={i}>
              <strong>{t.section}</strong> {t.instruction}
            </p>
          ))}
        </details>
        <details>
          <summary>Original description</summary>
          <p className="whitespace-pre-wrap mt-3">{s.raw_jd_text}</p>
        </details>
      </div>
      <section className="panel mt-4">
        <h2>Skills gap review</h2>
        <p className="mt-1 mb-4">
          Only add skills you can demonstrate. Unchecked items stay in your
          private gap report.
        </p>
        {!gaps.length && <p>No unverified skills found.</p>}
        {gaps.map((x: string) => (
          <label className="item between" key={x}>
            {x}
            <span className="row text-xs">
              <input
                type="checkbox"
                checked={a.confirmed.includes(x)}
                onChange={(e) =>
                  update(
                    "confirmed",
                    e.target.checked
                      ? [...a.confirmed, x]
                      : a.confirmed.filter((v: string) => v !== x),
                  )
                }
              />
              Add to resume skills
            </span>
          </label>
        ))}
      </section>
      {h.questions.length > 0 && (
        <section className="panel mt-4 stack">
          <h2>Before you continue</h2>
          {h.questions.map((q: string, i: number) => (
            <label key={i}>
              {q}
              <input
                className="field"
                value={a.answers[i]}
                placeholder="Optional answer"
                onChange={(e) =>
                  update(
                    "answers",
                    a.answers.map((x: string, n: number) =>
                      i === n ? e.target.value : x,
                    ),
                  )
                }
              />
            </label>
          ))}
        </section>
      )}
      <div className="bar">
        <button
          className="btn primary"
          onClick={() =>
            advance("Matching projects", "skills", {
              ...a,
              confirmed: a.confirmed.filter((v: string) => gaps.includes(v)),
              ats_keywords: [
                ...new Set([
                  ...a.ats_keywords,
                  ...split(s.optional_skills_input),
                ]),
              ],
            })
          }
        >
          Approve & extract projects
          <ArrowRight />
        </button>
      </div>
    </>
  );
}
export function Projects({ s, data, advance, run, refresh }: Obj) {
  const [items, I] = useState<Obj[]>(s.extraction_agent_output.projects),
    [steer, S] = useState(s.steering || ""),
    [removed, R] = useState<Obj[]>([]),
    [manual, M] = useState<Obj[]>([]),
    [picker, P] = useState<Obj | null>(null),
    [creating, C] = useState(false),
    [save, B] = useState(false);
  const pool = data.projects.filter(
    (p: Obj) =>
      (s.template.id.startsWith("ac4fdd15") ||
        !data.sample_ids.includes(p.id)) &&
      p.project_type === picker?.type &&
      !items.some((x) => x.id === p.id) &&
      !(s.excluded_project_ids || []).includes(p.id) &&
      !removed.some((x) => x.id === p.id),
  );
  function change(action: string) {
    advance(
      action === "draft"
        ? "Drafting and checking page fit"
        : "Updating shortlist",
      "projects",
      {
        action,
        keep: items.map((x) => x.id),
        excluded: removed.map((x) => x.id),
        manual,
        steering: steer,
      },
    );
  }
  function pick(p: Obj) {
    if (p.project_type === "professional") {
      const custom = s.template.employment?.[p.id] || {};
      p = {
        ...p,
        ...Object.fromEntries(
          Object.entries(custom).filter(([_, value]) => !!value),
        ),
      };
    }
    if (picker?.swap) {
      I(items.map((x) => (x.id === picker.swap.id ? p : x)));
      R([...removed, picker.swap]);
    } else I([...items, p]);
    P(null);
    C(false);
  }
  function add(p: Obj) {
    run("Adding project", async () => {
      if (save) {
        p = await api("projects", p);
        await refresh();
      } else M([...manual, p]);
      pick(p);
    });
  }
  return (
    <>
      <div className="heading">
        <h1>Select projects</h1>
        <p>
          Keep the best evidence for {s.uq_agent_output.jd_analysis.role_title}.
          Swap a project or choose a new shortlist.
        </p>
      </div>
      {s.extraction_agent_output.shortage_warning.map((w: string) => (
        <p className="warn mb-2" key={w}>
          {w}
        </p>
      ))}
      {["professional", "personal"].map((type, i) => {
        const group = items.filter((p) => p.project_type === type),
          max = i ? 2 : 3;
        return (
          <section className="panel mb-4" key={type}>
            <div className="between mb-3">
              <h2 className="row">
                {i ? <Folder /> : <BriefcaseBusiness />}
                {i ? "Personal projects" : "Work experience"}{" "}
                <small>
                  {group.length} / {max}
                </small>
              </h2>
              {group.length < max && (
                <button className="btn" onClick={() => P({ type })}>
                  <Plus />
                  Add
                </button>
              )}
            </div>
            {group.map((p) => (
              <div className="item flex gap-3" key={p.id}>
                <div className="flex-1">
                  <h3>
                    {p.project_name}{" "}
                    {p.relevance_score != null && (
                      <span className="score mini">{p.relevance_score}%</span>
                    )}
                  </h3>
                  <p>
                    {[p.company_name, p.role_title, p.start_date, p.end_date]
                      .filter(Boolean)
                      .join(" · ")}
                  </p>
                  <p className="mt-1">{p.selection_reason || p.description}</p>
                  <details className="mt-2">
                    <summary>{p.tech_stack.join(" · ") || "Details"}</summary>
                    <p className="mt-2">
                      {p.description} {p.impact}
                    </p>
                    {p.repo_url && (
                      <a
                        className="link"
                        href={p.repo_url}
                        target="_blank"
                        rel="noreferrer"
                      >
                        Repository ↗
                      </a>
                    )}
                  </details>
                </div>
                <button
                  className="icon"
                  aria-label="Swap project"
                  onClick={() => P({ type, swap: p })}
                >
                  <ArrowLeftRight />
                </button>
                <button
                  className="icon"
                  aria-label="Remove project"
                  onClick={() => {
                    I(items.filter((x) => x !== p));
                    R([...removed, p]);
                  }}
                >
                  <X />
                </button>
              </div>
            ))}
          </section>
        );
      })}
      <section className="panel">
        <label>
          Selection guidance
          <input
            className="field"
            placeholder="Focus on Docker and backend API work…"
            maxLength={1500}
            value={steer}
            onChange={(e) => S(e.target.value)}
          />
        </label>
        <div className="row flex-wrap mt-4">
          <button
            className="btn"
            disabled={!removed.length && items.length === 5}
            onClick={() => change("replace")}
          >
            <RefreshCw />
            Replace removed
          </button>
          <button className="btn" onClick={() => change("repick")}>
            Re-pick all
          </button>
          <button className="link" onClick={() => change("reset")}>
            <Undo2 />
            Reset pool
          </button>
        </div>
      </section>
      <div className="bar">
        <button
          className="btn primary"
          disabled={!items.length}
          onClick={() => change("draft")}
        >
          Approve & draft resume
          <ArrowRight />
        </button>
      </div>
      {picker && (
        <Modal
          title={
            (picker.swap ? "Swap" : "Add") + " " + picker.type + " project"
          }
          close={() => {
            P(null);
            C(false);
          }}
        >
          {!creating ? (
            <>
              {pool.map((p: Obj) => (
                <button
                  className="item between w-full text-left"
                  key={p.id}
                  onClick={() => pick(p)}
                >
                  <div>
                    <strong>{p.project_name}</strong>
                    <p>{p.tech_stack.join(", ")}</p>
                  </div>
                  <Plus />
                </button>
              ))}
              {!pool.length && <p>No eligible projects left in the library.</p>}
              <button className="btn mt-4" onClick={() => C(true)}>
                <Plus />
                Create manually
              </button>
            </>
          ) : (
            <ProjectForm type={picker.type} submit={add}>
              <label className="row">
                <input
                  type="checkbox"
                  checked={save}
                  onChange={(e) => B(e.target.checked)}
                />
                Save to shared Project Hub
              </label>
            </ProjectForm>
          )}
        </Modal>
      )}
    </>
  );
}
