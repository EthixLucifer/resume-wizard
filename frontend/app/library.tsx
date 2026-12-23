import { useState } from "react";
import {
  Plus,
  Pencil,
  Trash2,
  Download,
  UserRound,
  Folder,
  Check,
  X,
} from "lucide-react";
import { api, Obj, Modal, split } from "./common";
const captions: Obj = {
  project_name: "Project name",
  description: "Description",
  impact: "Impact or metric",
  tech_stack: "Tech stack",
  company_name: "Company",
  role_title: "Role",
  start_date: "Start date",
  end_date: "End date",
  repo_url: "Repository URL",
  profile_name: "Profile label",
  full_name: "Full name",
  email: "Email",
  phone: "Phone",
  location: "Location",
  linkedin: "LinkedIn",
  github: "GitHub",
  portfolio: "Portfolio",
  x: "X",
  base_summary: "Summary",
  school: "School",
  degree: "Degree",
  date: "Date",
  name: "Certification",
  category: "Category",
  values: "Items",
};
function field(
  k: string,
  value: any,
  update: (v: string) => void,
  required = false,
) {
  const props = {
    className: "field",
    required,
    value: value || "",
    onChange: (e: any) => update(e.target.value),
    placeholder: (
      {
        tech_stack: "Comma-separated",
        start_date: "Jan 2023",
        end_date: "Present",
        values: "Comma-separated items",
      } as Obj
    )[k],
  };
  return (
    <label key={k}>
      {captions[k]}
      {required ? " *" : ""}
      {["description", "base_summary", "impact", "values"].includes(k) ? (
        <textarea {...props} />
      ) : (
        <input
          {...props}
          type={
            ["linkedin", "github", "portfolio", "repo_url", "x"].includes(k)
              ? "url"
              : k === "email"
                ? "email"
                : "text"
          }
        />
      )}
    </label>
  );
}
export function ProjectForm({ project, type, submit, children }: Obj) {
  const [p, P] = useState<Obj>(
    project || {
      id: crypto.randomUUID(),
      project_type: type || "professional",
    },
  );
  const [stack, T] = useState(p.tech_stack?.join(", ") || "");
  return (
    <form
      className="stack"
      onSubmit={(e) => {
        e.preventDefault();
        submit({
          ...p,
          tech_stack: split(stack),
          impact: p.impact || null,
          repo_url: p.project_type === "personal" ? p.repo_url || null : null,
        });
      }}
    >
      {!type && (
        <label>
          Type
          <select
            className="field"
            value={p.project_type}
            onChange={(e) => P({ ...p, project_type: e.target.value })}
          >
            <option value="professional">Professional</option>
            <option value="personal">Personal</option>
          </select>
        </label>
      )}
      {["project_name", "description", "impact"].map((k) =>
        field(k, p[k], (v) => P({ ...p, [k]: v }), k !== "impact"),
      )}
      {field("tech_stack", stack, T)}
      <div className="grid sm:grid-cols-2 gap-3">
        {(p.project_type === "professional"
          ? ["company_name", "role_title", "start_date", "end_date"]
          : ["repo_url"]
        ).map((k) => field(k, p[k], (v) => P({ ...p, [k]: v })))}
      </div>
      {children}
      <button className="btn primary">Save project</button>
    </form>
  );
}
export function ProfileForm({ profile, submit, locked = false }: Obj) {
  const [protect, setProtect] = useState(!profile);
  const [password, setPassword] = useState("");
  const [p, P] = useState<Obj>(
    profile || {
      personal_info: {},
      education: [],
      certifications: [],
      base_summary: "",
    },
  );
  const convert = (obj: Obj) =>
    Object.entries(obj || {}).map(([category, values]) => ({
      category,
      values: values.join(", "),
    }));
  const [groups, G] = useState<Obj>({
    base_skills: convert(p.base_skills),
    education: p.education,
    certifications: p.certifications,
    other_sections: convert(p.other_sections),
  });
  const dict = (key: string) =>
    Object.fromEntries(
      groups[key].map((r: Obj) => [r.category, split(r.values)]),
    );
  return (
    <form
      className="stack"
      onSubmit={(e) => {
        e.preventDefault();
        submit({
          ...p,
          ...(protect ? { password } : {}),
          education: groups.education,
          certifications: groups.certifications,
          base_skills: dict("base_skills"),
          other_sections: dict("other_sections"),
        });
      }}
    >
      <div className="grid sm:grid-cols-2 gap-3">
        {field(
          "profile_name",
          p.profile_name,
          (v) => P({ ...p, profile_name: v }),
          true,
        )}
        {[
          "full_name",
          "email",
          "location",
          "phone",
          "linkedin",
          "github",
          "portfolio",
          "x",
        ].map((k) =>
          field(
            k,
            p.personal_info[k],
            (v) => P({ ...p, personal_info: { ...p.personal_info, [k]: v } }),
            ["email", "full_name"].includes(k),
          ),
        )}
      </div>
      {field("base_summary", p.base_summary, (v) =>
        P({ ...p, base_summary: v }),
      )}
      {Object.entries({
        base_skills: "Base skills",
        education: "Education",
        certifications: "Certifications",
        other_sections: "Additional sections",
      }).map(([k, title]) => (
        <section key={k}>
          <div className="between">
            <h3>{title}</h3>
            <button
              type="button"
              className="link"
              onClick={() => G({ ...groups, [k]: [...groups[k], {}] })}
            >
              <Plus />
              Add
            </button>
          </div>
          {groups[k].map((r: Obj, i: number) => (
            <div key={i} className="item flex gap-2">
              <div className="grid sm:grid-cols-2 gap-2 flex-1">
                {(k === "education"
                  ? ["school", "degree", "location", "date"]
                  : k === "certifications"
                    ? ["name", "date"]
                    : ["category", "values"]
                ).map((x) =>
                  field(
                    x,
                    r[x],
                    (v) =>
                      G({
                        ...groups,
                        [k]: groups[k].map((a: Obj, n: number) =>
                          n === i ? { ...a, [x]: v } : a,
                        ),
                      }),
                    !["location", "date"].includes(x),
                  ),
                )}
              </div>
              <button
                type="button"
                aria-label="Remove entry"
                className="icon"
                onClick={() =>
                  G({
                    ...groups,
                    [k]: groups[k].filter((_: any, n: number) => i !== n),
                  })
                }
              >
                <X />
              </button>
            </div>
          ))}
        </section>
      ))}
      <section>
        <label className="row">
          <input
            type="checkbox"
            checked={protect}
            onChange={(e) => setProtect(e.target.checked)}
          />
          {locked
            ? "Change profile password"
            : "Protect this profile with a password"}
        </label>
        {protect ? (
          <label className="block mt-3">
            New password
            <input
              type="password"
              className="field"
              autoComplete="new-password"
              required
              minLength={8}
              maxLength={256}
              placeholder="At least 8 characters"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </label>
        ) : (
          !locked && (
            <p className="mt-2">
              Anyone in this workspace can open an unprotected profile.
            </p>
          )
        )}
        <p className="text-xs mt-3">
          Your profile label is visible to everyone in this workspace.
        </p>
      </section>
      <button className="btn primary">Save profile</button>
    </form>
  );
}
export function Library({
  data,
  run,
  refresh,
  flash,
  activate,
  go,
  hub,
  create,
  switcher,
}: Obj) {
  const [modal, M] = useState<Obj | null>(null),
    [user, U] = useState(""),
    [q, Q] = useState(""),
    [role, R] = useState<Obj>({});
  const profile = data.templates[0];
  const sample = data.active?.sample;
  const projects = data.projects.filter(
    (p: Obj) => !data.sample_ids.includes(p.id),
  );
  const work = projects.filter((p: Obj) => p.project_type === "professional");
  const shown = projects.filter((v: Obj) =>
    JSON.stringify(v).toLowerCase().includes(q.toLowerCase()),
  );
  async function finish(msg: string) {
    await refresh();
    M(null);
    flash(msg);
  }
  function saveProfile(body: Obj) {
    run("Saving your profile", async () => {
      activate(await api("templates", body));
      await finish("Your profile was updated");
    });
  }
  function saveRole() {
    const employment = { ...profile.employment };
    if (Object.values(role).some((v: any) => v?.trim()))
      employment[modal!.item.id] = role;
    else delete employment[modal!.item.id];
    saveProfile({ ...profile, employment });
  }
  return (
    <>
      <div className="between mb-2">
        <h1>{hub ? "Project Hub" : "My profile"}</h1>
        {hub ? (
          <div className="row">
            <button className="btn" onClick={() => M({ sync: true })}>
              <Download />
              GitHub
            </button>
            <button className="btn primary" onClick={() => M({})}>
              <Plus />
              Add project
            </button>
          </div>
        ) : (
          <button className="btn" onClick={switcher}>
            <UserRound />
            Switch profile
          </button>
        )}
      </div>
      <p className="mb-7">
        {hub
          ? "Projects are shared across all profiles. Add a project once and both of you can use it."
          : "Manage your personal information, skills and work history. Saved resumes keep their original details."}
      </p>
      {hub ? (
        <section className="panel">
          <div className="between mb-4">
            <h2>
              Shared projects <small>({projects.length})</small>
            </h2>
            <button className="link" onClick={() => run("Refreshing", refresh)}>
              Refresh
            </button>
          </div>
          <input
            className="field mb-3"
            placeholder="Search projects, companies or skills"
            value={q}
            onChange={(e) => Q(e.target.value)}
          />
          {!shown.length && (
            <div className="blank">
              {q
                ? "No matches found."
                : "Add your first shared project or import from GitHub."}
            </div>
          )}
          {shown.map((v: Obj) => (
            <div key={v.id} className="item row">
              <span className="tile">
                <Folder />
              </span>
              <div className="flex-1">
                <strong>{v.project_name}</strong>
                <p>
                  {[v.project_type, v.company_name, v.tech_stack.join(", ")]
                    .filter(Boolean)
                    .join(" · ")}
                </p>
              </div>
              <button
                className="icon"
                aria-label="Edit shared project"
                onClick={() => M({ item: v })}
              >
                <Pencil />
              </button>
              <button
                className="icon"
                aria-label="Delete shared project"
                onClick={() => M({ item: v, delete: true })}
              >
                <Trash2 />
              </button>
            </div>
          ))}
          {sample && (
            <p className="mt-4 text-xs">
              Fictional projects are available only during sample runs. They are
              excluded from this shared list.
            </p>
          )}
        </section>
      ) : (
        <>
          {sample || !profile ? (
            <section className="panel">
              <h2>
                {sample
                  ? "You’re using the sample profile"
                  : "Choose your profile"}
              </h2>
              <p className="my-3">
                Create a personal profile for your own resumes, or switch to an
                existing one.
              </p>
              <button className="btn primary" onClick={create}>
                <Plus />
                Create profile
              </button>
            </section>
          ) : (
            <>
              <section className="panel mb-5">
                <div className="between">
                  <div className="row">
                    <span className="tile">
                      <UserRound />
                    </span>
                    <div>
                      <h2>{profile.personal_info.full_name}</h2>
                      <p>{profile.personal_info.email}</p>
                    </div>
                  </div>
                  <button className="btn" onClick={() => M({ profile: true })}>
                    <Pencil />
                    Edit profile
                  </button>
                </div>
                {!data.active.locked && (
                  <p className="warn mt-4">
                    This profile is open. Set a password under Edit profile to
                    restrict access.
                  </p>
                )}
                {profile.base_summary && (
                  <p className="mt-4">{profile.base_summary}</p>
                )}
                {Object.entries(profile.base_skills).map(([k, v]: any) => (
                  <div key={k} className="mt-3">
                    <strong>{k}</strong>
                    <p>{v.join(", ")}</p>
                  </div>
                ))}
              </section>
              <section className="panel">
                <h2>My work experience</h2>
                <p className="mt-2 mb-4">
                  Set your own company, title and dates for each professional
                  project. Blank fields use the shared defaults.
                </p>
                {!work.length && (
                  <button className="link" onClick={() => go("hub")}>
                    Add a professional project in Project Hub
                  </button>
                )}
                {work.map((p: Obj) => {
                  let v = profile.employment?.[p.id] || {};
                  return (
                    <div key={p.id} className="item between">
                      <div>
                        <strong>{p.project_name}</strong>
                        <p>
                          {[
                            "company_name",
                            "role_title",
                            "start_date",
                            "end_date",
                          ]
                            .map((k) => v[k] || p[k])
                            .filter(Boolean)
                            .join(" · ") || "No role details yet"}
                        </p>
                      </div>
                      <button
                        className="btn"
                        onClick={() => {
                          R(v);
                          M({ role: true, item: p });
                        }}
                      >
                        Edit my role
                      </button>
                    </div>
                  );
                })}
              </section>
              <div className="between mt-5">
                <button className="link" onClick={create}>
                  <Plus />
                  Create another profile
                </button>
                <button
                  className="link"
                  onClick={() =>
                    M({ delete: true, profile: true, item: profile })
                  }
                >
                  Delete profile
                </button>
              </div>
            </>
          )}
        </>
      )}
      {modal && (
        <Modal
          close={() => M(null)}
          title={
            modal.delete
              ? modal.profile
                ? "Delete this profile?"
                : "Delete for everyone?"
              : modal.profile
                ? "Edit my profile"
                : modal.role
                  ? "My role at " + modal.item.project_name
                  : modal.sync
                    ? "Import public repositories"
                    : "Shared project"
          }
        >
          {modal.sync ? (
            <>
              <p>
                Import up to 100 recent public repositories into the shared
                Project Hub. Forks and existing links are skipped.
              </p>
              <input
                className="field"
                placeholder="GitHub username"
                value={user}
                onChange={(e) => U(e.target.value)}
              />
              <button
                className="btn primary mt-4"
                disabled={!user}
                onClick={() =>
                  run("Importing", async () => {
                    let r = await api("sync/" + encodeURIComponent(user), {});
                    await finish(r.added + " projects imported");
                  })
                }
              >
                Import projects
              </button>
            </>
          ) : modal.delete ? (
            <>
              <p>
                {modal.profile
                  ? "Removing this profile will make its saved history inaccessible. Shared projects stay available."
                  : modal.item.project_name +
                    " will be removed from the shared Project Hub for every profile. Saved drafts keep their existing project details."}
              </p>
              <button
                className="btn mt-4"
                onClick={() =>
                  run("Deleting", async () => {
                    await api(
                      "library/" +
                        (modal.profile ? "resume_template" : "projects") +
                        "/" +
                        modal.item.id,
                      undefined,
                      "DELETE",
                    );
                    if (modal.profile) {
                      activate({});
                      go("new");
                    }
                    await finish("Deleted");
                  })
                }
              >
                Confirm deletion
              </button>
            </>
          ) : modal.role ? (
            <form
              className="stack"
              onSubmit={(e) => {
                e.preventDefault();
                saveRole();
              }}
            >
              <p>
                Only your future resumes will use these details. Leave a field
                blank to use the shared value.
              </p>
              {["company_name", "role_title", "start_date", "end_date"].map(
                (k) => (
                  <label key={k}>
                    {captions[k]}
                    <input
                      className="field"
                      maxLength={k.endsWith("date") ? 60 : 160}
                      placeholder={modal.item[k] || "No shared value"}
                      value={role[k] || ""}
                      onChange={(e) => R({ ...role, [k]: e.target.value })}
                    />
                  </label>
                ),
              )}
              <button className="btn primary">Save my role</button>
            </form>
          ) : modal.profile ? (
            <ProfileForm
              profile={profile}
              locked={data.active.locked}
              submit={saveProfile}
            />
          ) : (
            <>
              <p className="mb-4">
                Changes apply to everyone. Personal titles and dates can be set
                in My profile.
              </p>
              <ProjectForm
                project={modal.item}
                submit={(v: Obj) =>
                  run("Saving project", async () => {
                    await api("projects", v);
                    await finish("Shared project saved");
                  })
                }
              />
            </>
          )}
        </Modal>
      )}
    </>
  );
}
