"use client";
import { useState, useEffect, useRef } from "react";
import {
  Sparkles,
  FilePlus2,
  Files,
  Database,
  PanelLeft,
  ChevronRight,
  ChevronDown,
  Plus,
  ArrowRight,
  FileText,
  Upload,
  FileInput,
  Layers,
  BriefcaseBusiness,
  Check,
  LoaderCircle,
  X,
  History as Clock,
  ArrowUpRight,
  ChartNoAxesColumn,
  UserRound,
  CircleHelp,
  LockKeyhole,
  LogOut,
  ChevronsUpDown,
  WandSparkles,
} from "lucide-react";
import { api, Obj, Usage, History, Modal, Steps } from "./common";
import { Skills, Projects } from "./reviews";
import { Library, ProfileForm } from "./library";
import { Editor } from "./editor";

const sample = `Backend Engineer
Remote · United States

Build reliable search APIs and data pipelines for our commerce platform. Work with product teams on performance, monitoring and service delivery.

Required skills: Python, FastAPI, PostgreSQL, Redis and Docker.
Preferred: Kubernetes, Kafka, and AWS.`;
function Art() {
  return (
    <div className="art" aria-hidden>
      <div className="sheet back" />
      <div className="sheet paper">
        <div className="avatar">
          <UserRound />
        </div>
        <b />
        <b />
        <hr />
        <i />
        <i />
        <i />
        <hr />
        <i />
        <i />
      </div>
      <span>✦</span>
      <span>✦</span>
      <span>✦</span>
    </div>
  );
}
function Input({ data, run, start, go, switcher }: Obj) {
  const [jd, set] = useState(""),
    [skills, S] = useState(""),
    [notes, N] = useState(""),
    [toggle, T] = useState([false, false]),
    [drag, D] = useState(false);
  const upload = useRef<HTMLInputElement>(null);
  const selected = data.templates[0];
  const parse = (file?: File) => {
    if (!file) return;
    run("Reading file", async () => {
      let f = new FormData();
      f.append("file", file);
      const res = await api("parse", f);
      set(res.text);
    });
  };
  return (
    <>
      <div className="hero">
        <div>
          <h1>Tailor your resume</h1>
          <p>
            Start with a job description to match your skills and projects to
            the role.
          </p>
        </div>
        <Art />
      </div>
      <section className="panel composer">
        <div className="between">
          <label htmlFor="jd" className="title">
            Job description <em>*</em>
          </label>
          <div className="row actions">
            <button className="link" onClick={() => set(sample)}>
              <FileInput />
              Use sample
            </button>
            <button className="btn" onClick={() => upload.current?.click()}>
              <Upload />
              Upload file
            </button>
          </div>
        </div>
        <input
          hidden
          type="file"
          ref={upload}
          accept=".docx,.txt,.pdf"
          onChange={(e) => {
            parse(e.target.files?.[0]);
            e.target.value = "";
          }}
        />
        <div
          className={"drop " + (drag ? "drag" : "")}
          onDragOver={(e) => {
            e.preventDefault();
            D(true);
          }}
          onDragLeave={() => D(false)}
          onDrop={(e) => {
            e.preventDefault();
            D(false);
            parse(e.dataTransfer.files[0]);
          }}
        >
          <textarea
            id="jd"
            maxLength={30000}
            value={jd}
            onChange={(e) => set(e.target.value)}
            placeholder="Paste the job description here, or drop a file…"
          />
          <div className="between">
            <small>PDF, DOCX or TXT · Up to 5 MB</small>
            <small>{jd.length.toLocaleString()} / 30,000</small>
          </div>
        </div>
        <div className="row supplements">
          <span>Optional details</span>
          {["Skills", "Project notes"].map((v, i) => (
            <button
              key={v}
              className={"chip " + (toggle[i] ? "on" : "")}
              onClick={() => T(toggle.map((b, n) => (n === i ? !b : b)))}
            >
              {toggle[i] ? <X /> : <Plus />}
              {v}
            </button>
          ))}
        </div>
        {toggle[0] && (
          <label className="mt-4">
            Skills to consider
            <textarea
              className="field"
              maxLength={2000}
              placeholder="Python, SQL, stakeholder management…"
              value={skills}
              onChange={(e) => S(e.target.value)}
            />
          </label>
        )}
        {toggle[1] && (
          <label className="mt-4">
            Project notes
            <textarea
              className="field"
              maxLength={3000}
              placeholder="Prioritize projects involving real-time data…"
              value={notes}
              onChange={(e) => N(e.target.value)}
            />
          </label>
        )}
        <footer className="between">
          {selected ? (
            <button
              className="profile text-left"
              onClick={switcher}
              aria-label="Switch resume profile"
            >
              <span className="tile">
                <UserRound />
              </span>
              <div>
                <small>Resume profile</small>
                <strong>
                  {selected.personal_info.full_name}
                  {data.active?.sample ? " (sample)" : ""}
                </strong>
              </div>
              <ChevronsUpDown />
            </button>
          ) : (
            <button className="link" onClick={switcher}>
              Choose a profile
            </button>
          )}
          <button
            className="btn primary"
            disabled={!selected || jd.trim().length < 10}
            onClick={() =>
              start({
                raw_jd_text: jd,
                optional_skills_input: toggle[0] ? skills : "",
                optional_projects_input: toggle[1] ? notes : "",
                profile_id: selected.id,
              })
            }
          >
            <Sparkles />
            Analyze job description
            <ArrowRight />
          </button>
        </footer>
      </section>
      <div className="below between">
        <div className="row">
          <Layers />
          Overleaf template <span>·</span> 1 page
        </div>
        <button onClick={() => go("library")} className="link">
          Manage profile <ArrowUpRight />
        </button>
      </div>
    </>
  );
}

export default function App() {
  const [data, set] = useState<Obj>({
      sessions: [],
      projects: [],
      templates: [],
      rates: [],
      profiles: [],
    }),
    [s, session] = useState<Obj | null>(null),
    [page, nav] = useState("new"),
    [busy, B] = useState(""),
    [err, E] = useState(""),
    [menu, M] = useState(false),
    [dialog, show] = useState(""),
    [notice, F] = useState("");
  async function refresh() {
    const home = await api("home");
    home.active = home.profiles.find((v: Obj) => v.id === home.active_id);
    set(home);
  }
  function flash(msg: string) {
    F(msg);
    setTimeout(() => F(""), 2800);
  }
  async function run(label: string, fn: () => Promise<any>) {
    if (busy) return;
    B(label);
    E("");
    try {
      return await fn();
    } catch (ex: any) {
      E(ex.message);
      await refresh().catch(() => {});
      if (
        s &&
        [
          "Matching projects",
          "Drafting and checking page fit",
          "Updating shortlist",
        ].includes(label)
      ) {
        await api("sessions/" + s.thread_id)
          .then(receive)
          .catch(() => {});
      }
    } finally {
      B("");
    }
  }
  const [target, choose] = useState<Obj | null>(null);
  const [password, setPassword] = useState("");
  function switcher() {
    choose(null);
    setPassword("");
    show("Switch profile");
    refresh().catch((e) => E(e.message));
  }
  function activate(result: Obj) {
    if (result.token) sessionStorage.setItem("wizard-session", result.token);
    else sessionStorage.removeItem("wizard-session");
  }
  function loadProfile(v: Obj, pass = "") {
    run("Opening profile", async () => {
      const answer = await api("profiles/open", {
        profile_id: v.id,
        password: pass,
      });
      activate(answer);
      setPassword("");
      choose(null);
      go("new");
      await refresh();
      flash("Switched to " + (v.sample ? "sample profile" : v.profile_name));
    });
  }
  function signOut() {
    run("Closing profile", async () => {
      await api("profiles/close", {});
      activate({});
      go("new");
      await refresh();
    });
  }
  function createProfile(body: Obj) {
    run("Creating profile", async () => {
      activate(await api("templates", body));
      go("new");
      await refresh();
      flash("Profile created");
    });
  }
  function go(to: string) {
    E("");
    M(false);
    nav(to);
    session(null);
    show("");
    window.history.replaceState(null, "", "#" + to);
  }
  function receive(r: Obj) {
    session(r);
    nav("session");
    M(false);
    window.history.replaceState(null, "", "#" + r.thread_id);
  }
  function open(id: string) {
    run("Opening resume", async () => receive(await api("sessions/" + id)));
  }
  useEffect(() => {
    refresh().catch((e) => E(e.message));
    const route = window.location.hash.substring(1);
    if (["new", "history", "library", "hub"].includes(route)) nav(route);
    else if (route) open(route);
  }, []);
  function advance(label: string, path: string, body: Obj) {
    run(label, async () => {
      const result = await api(
        "sessions" + (s ? "/" + s.thread_id + "/" + path : ""),
        body,
      ).catch(async (e) => {
        if (!s) {
          const h = await api("home");
          const latest = h.sessions[0];
          if (
            latest?.status === "analyzing" &&
            !data.sessions.some((v: Obj) => v.id === latest.id)
          )
            receive(await api("sessions/" + latest.id));
        }
        throw e;
      });
      receive(result);
      await refresh();
      window.scrollTo(0, 0);
    });
  }
  const status = s?.status,
    step =
      status === "hitl_1"
        ? 1
        : status === "hitl_2"
          ? 2
          : ["hitl_3", "exported"].includes(status)
            ? 3
            : 0;
  const context = {
    s,
    advance,
    run,
    data,
    refresh,
    receive,
    flash,
    open,
    switcher,
    activate,
    go,
    create: () => show("Create profile"),
  };
  const titles: Obj = {
    new: "New resume",
    library: "My profile",
    hub: "Project Hub",
    history: "My resumes",
    session: s?.uq_agent_output?.jd_analysis?.role_title || "Tailoring session",
  };
  return (
    <div className={"shell " + (menu ? "toggle" : "")}>
      <div className="scrim" onClick={() => M(false)} />
      <aside>
        <button className="brand" onClick={() => go("new")}>
          <span>
            <WandSparkles />
          </span>
          Resume Wizard
        </button>
        <button
          aria-label="Switch profile"
          className="member"
          onClick={switcher}
        >
          <span className="initial">
            {data.active?.sample ? (
              <UserRound />
            ) : (
              data.templates[0]?.personal_info.full_name[0] || "·"
            )}
          </span>
          <div className="min-w-0 flex-1">
            <strong className="block truncate">
              {data.active?.sample
                ? "Sample profile"
                : data.active?.profile_name || "Choose profile"}
            </strong>
            <small>Switch profile</small>
          </div>
          <ChevronsUpDown />
        </button>
        <nav>
          {[
            ["new", FilePlus2],
            ["history", Files],
            ["library", UserRound],
            ["hub", Database],
          ].map(([key, Icon]: any) => (
            <button
              key={key}
              className={
                page === key || (key === "history" && s) ? "chosen" : ""
              }
              onClick={() => go(key)}
            >
              <Icon />
              {titles[key]}
              {key === "history" && data.sessions.length > 0 && (
                <small>{data.sessions.length}</small>
              )}
            </button>
          ))}
        </nav>
        <div className="recent">
          <div className="between">
            <strong>Recent resumes</strong>
            <Clock />
          </div>
          {data.sessions.length ? (
            data.sessions.slice(0, 6).map((v: Obj) => (
              <button
                key={v.id}
                className={v.id === s?.thread_id ? "chosen" : ""}
                onClick={() => open(v.id)}
              >
                <FileText />
                <span className="truncate">{v.title}</span>
              </button>
            ))
          ) : (
            <p>Your recently edited resumes will appear here.</p>
          )}
        </div>
        <div className="bottom">
          {data.active && !data.active.sample && (
            <button onClick={signOut}>
              <LogOut />
              Sign out
            </button>
          )}
          <button onClick={() => show("How it works")}>
            <CircleHelp />
            How it works
          </button>
          <button
            className="connection"
            onClick={() => show("Workspace details")}
          >
            <span className="gem">✦</span>
            <div>
              <b>
                {data.model === "gemini-3.1-flash-lite"
                  ? "Gemini 3.1 Flash-Lite"
                  : data.model || "Connecting…"}
              </b>
              <small>
                <i />
                {data.storage || "Workspace"}
              </small>
            </div>
            <ChevronRight />
          </button>
        </div>
      </aside>
      <main>
        <header>
          <div className="row min-w-0">
            <button
              className="icon"
              aria-label="Toggle sidebar"
              onClick={() => M(!menu)}
            >
              <PanelLeft />
            </button>
            <i />
            <span>Workspace</span>
            <ChevronRight />
            <strong className="truncate">{titles[page]}</strong>
          </div>
          <button className="usageButton" onClick={() => show("Resume usage")}>
            <ChartNoAxesColumn />
            <b>Usage</b>
            <Usage u={s?.usage} />
            <ChevronDown />
          </button>
        </header>
        <div className={"content " + (step === 3 ? "wide" : "")}>
          {["new", "session"].includes(page) && <Steps step={step} />}
          {page === "new" && (
            <Input
              key={data.active_id || "none"}
              {...context}
              go={go}
              start={(p: Obj) => advance("Analyzing job description", "", p)}
            />
          )}
          {page === "history" && (
            <>
              <div className="between mb-7">
                <h1>My resumes</h1>
                <button className="btn primary" onClick={() => go("new")}>
                  <Plus />
                  New resume
                </button>
              </div>
              <History {...context} sessions={data.sessions} />
            </>
          )}
          {(page === "library" || page === "hub") && (
            <Library
              key={page + (data.active_id || "")}
              {...context}
              hub={page === "hub"}
            />
          )}
          {s && step === 1 && <Skills key={s.thread_id} {...context} />}
          {s && step === 2 && (
            <Projects
              key={
                s.thread_id +
                JSON.stringify(s.extraction_agent_output) +
                JSON.stringify(s.excluded_project_ids)
              }
              {...context}
            />
          )}
          {s && step === 3 && <Editor key={s.thread_id} {...context} />}
          {s && !step && (
            <div className="panel">
              <h2>{labelsFor(status)}</h2>
              <p className="my-4">
                Your previous work is saved. Retry to continue from this
                checkpoint.
              </p>
              <button
                className="btn primary"
                onClick={() => advance("Resuming", "retry", {})}
              >
                Retry
              </button>
            </div>
          )}
        </div>
      </main>
      {dialog && (
        <Modal title={dialog} close={() => show("")}>
          {dialog === "Create profile" ? (
            <ProfileForm submit={createProfile} />
          ) : dialog === "Switch profile" ? (
            <>
              <p className="mb-4">
                Each profile has its own resumes, personal details and usage.
                Everyone shares the Project Hub.
              </p>
              {target ? (
                <form
                  className="stack"
                  onSubmit={(e) => {
                    e.preventDefault();
                    loadProfile(target, password);
                  }}
                >
                  <label>
                    Password for {target.profile_name}
                    <input
                      autoFocus
                      type="password"
                      autoComplete="current-password"
                      className="field"
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      required
                    />
                  </label>
                  <div className="between">
                    <button
                      type="button"
                      className="link"
                      onClick={() => choose(null)}
                    >
                      Back
                    </button>
                    <button className="btn primary">Open profile</button>
                  </div>
                </form>
              ) : (
                <>
                  {data.profiles.map((v: Obj) => (
                    <button
                      className="item row w-full text-left"
                      key={v.id}
                      onClick={() => {
                        if (v.id === data.active_id) show("");
                        else if (v.locked) choose(v);
                        else loadProfile(v);
                      }}
                    >
                      <span className="tile">
                        {v.locked ? <LockKeyhole /> : <UserRound />}
                      </span>
                      <div className="flex-1">
                        <strong>
                          {v.sample ? "Sample profile" : v.profile_name}
                        </strong>
                        <p className="text-xs">
                          {v.sample
                            ? "For testing only"
                            : v.locked
                              ? "Password protected"
                              : "Open profile"}
                        </p>
                      </div>
                      {v.id === data.active_id ? <Check /> : <ChevronRight />}
                    </button>
                  ))}
                  <button
                    className="btn primary mt-4"
                    onClick={() => show("Create profile")}
                  >
                    <Plus />
                    Create profile
                  </button>
                </>
              )}
            </>
          ) : dialog === "Resume usage" ? (
            <>
              <Usage u={s?.usage} expanded />
              <p>
                USD per million tokens · ${data.rates[0]} input · $
                {data.rates[1]} cached · ${data.rates[2]} output
              </p>
            </>
          ) : dialog === "Workspace details" ? (
            <>
              <p>Model · {data.model}</p>
              <p>Storage · {data.storage}</p>
              <p>Renderer · {data.engine}</p>
              <p className="mt-3">
                The Overleaf layout uses your current profile. Add shared
                projects once in Project Hub and manage your own details under
                My profile.
              </p>
            </>
          ) : (
            <ol className="list-decimal pl-5 space-y-4">
              <li>
                Choose a resume profile and paste or upload a job description.
              </li>
              <li>
                Review the requirements. Confirm only skills you can
                demonstrate.
              </li>
              <li>
                Choose up to three work projects and two personal projects.
              </li>
              <li>
                Edit the filled template, review your usage and download a
                one-page resume.
              </li>
            </ol>
          )}
        </Modal>
      )}
      {busy && (
        <div className="shade busy">
          <div className="btn">
            <LoaderCircle className="animate-spin" />
            {busy}…
          </div>
        </div>
      )}
      {(err || notice) && (
        <div
          role="alert"
          className={"toast " + (err ? "error" : "")}
          onClick={() => {
            E("");
            F("");
          }}
        >
          {!err && <Check />}
          {err || notice}
          <X />
        </div>
      )}
    </div>
  );
}
function labelsFor(status: string) {
  return (
    (
      {
        analyzing: "Job analysis",
        drafting: "Resume draft",
        extracting: "Project selection",
      } as Obj
    )[status] + " paused"
  );
}
