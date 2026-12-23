from langgraph.graph import StateGraph, START
from langgraph.types import interrupt, Command
from fastapi import HTTPException
from . import agents, store, render, profiles as members
from .models import Approval, Selection, Edit, Template


def review_skills(s):
    reply = interrupt({"review": "skills"})
    return dict(s, **reply, status="extracting")


def review_projects(s):
    reply = interrupt({"review": "projects"})
    return dict(
        s, **reply, status="drafting" if reply["action"] == "draft" else "extracting"
    )


def review_document(s):
    reply = interrupt({"review": "document"})
    return dict(s, **reply)


def build(s):
    d, l, count = render.fit(s, s["draft_resume_json"])
    return dict(s, draft_resume_json=d, level=l, page_count=count, status="hitl_3")


pipeline = StateGraph(dict)
for name, fn in [
    ("analyze", agents.analyze),
    ("extract", agents.extract),
    ("draft", agents.draft),
]:

    def node(s, func=fn):
        return dict(s, **func(s))

    pipeline.add_node(name, node)
for name, fn in [
    ("skills", review_skills),
    ("projects", review_projects),
    ("document", review_document),
    ("build", build),
]:
    pipeline.add_node(name, fn)
pipeline.add_edge(START, "analyze")
pipeline.add_edge("analyze", "skills")
pipeline.add_edge("skills", "extract")
pipeline.add_edge("extract", "projects")
pipeline.add_conditional_edges(
    "projects", lambda s: "draft" if s["action"] == "draft" else "extract"
)
pipeline.add_edge("draft", "build")
pipeline.add_edge("build", "document")
pipeline.add_edge("document", "document")
graph = pipeline.compile(checkpointer=store.saver)


def config(tid):
    return {"configurable": {"thread_id": tid}}


def state(tid):
    snap = graph.get_state(config(tid))
    if not snap.values:
        raise HTTPException(404, "Resume not found.")
    return snap.values


def persist(s):
    keys = "profile_id raw_jd_text optional_skills_input optional_projects_input uq_agent_output hitl1_approved extraction_agent_output hitl2_approved draft_resume_json gap_report excluded_project_ids page_count status thread_id created_at".split()
    return store.put(
        "tailoring_sessions",
        dict(
            {k: s[k] for k in keys if k in s}, id=s["thread_id"], updated_at=store.now()
        ),
    )


def run(tid, data):
    try:
        graph.invoke(data, config(tid))
    finally:
        s = state(tid)
        persist(s)
    return s


def start(tid, payload):
    profiles = store.rows("resume_template", id=payload.profile_id)
    if not profiles:
        raise HTTPException(422, "Select a valid profile.")
    s = dict(
        payload.model_dump(),
        template=Template(**members.public(profiles[0])).model_dump(),
        thread_id=tid,
        status="analyzing",
        created_at=store.now(),
    )
    persist(s)
    return run(tid, s)


def approve(s, a: Approval):
    if s["status"] != "hitl_1":
        raise HTTPException(409, "Reload this resume to see the current step.")
    gaps = agents.unique(
        s["uq_agent_output"]["resume_match_analysis"]["missing_gaps"]
        + [
            x
            for x in agents.keywords(a.model_dump())
            if x.lower()
            not in [
                y.lower()
                for y in s["uq_agent_output"]["resume_match_analysis"]["exact_matches"]
            ]
        ]
    )
    if not set(a.confirmed) <= set(gaps):
        raise HTTPException(422, "Only confirm listed skills.")
    return run(
        s["thread_id"], Command(resume=dict(hitl1_approved=a.model_dump(), gaps=gaps))
    )


def choose(s, c: Selection):
    if s["status"] != "hitl_2":
        raise HTTPException(409, "Reload this resume to see the current step.")
    keep, rejected = agents.check_selection(s, c)
    reply = dict(
        action=c.action, kept=keep, excluded_project_ids=rejected, steering=c.steering
    )
    if c.action == "draft":
        reply["hitl2_approved"] = keep
    return run(s["thread_id"], Command(resume=reply))


def edit(s, e: Edit):
    if s["status"] not in ("hitl_3", "exported"):
        raise HTTPException(409, "Complete project review first.")
    d = e.draft.model_dump()
    if [x["id"] for x in d["entries"]] != [p["id"] for p in s["hitl2_approved"]]:
        raise HTTPException(422, "Project identity is locked.")
    for k, group in s["template"]["base_skills"].items():
        if not set(group) <= set(d["skills"].get(k, [])):
            raise HTTPException(
                422,
                "Keep your base skills. Edit the original profile in Data manager for future resumes.",
            )
    if e.action == "ask":
        return agents.suggest(s, d, e.request)
    level = s["level"]
    if e.action == "fit":
        d, level, count = render.fit(s, d)
    else:
        word, pdf, count = render.build(s, d, level)
    export = e.action in ("pdf", "docx")
    if export and count != 1:
        raise HTTPException(
            409,
            "Overflow detected. Use Auto-fit or shorten the resume before exporting.",
        )
    reply = dict(
        draft_resume_json=d,
        level=level,
        page_count=count,
        status="exported" if export else "hitl_3",
    )
    saved = run(s["thread_id"], Command(resume=reply))
    if export:
        return pdf if e.action == "pdf" else word
    return saved
