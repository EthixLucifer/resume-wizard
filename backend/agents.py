import json, re, copy
from fastapi import HTTPException
from .models import UQ, Ranking, Writing, Suggestions, Project
from . import llm, store

limits = {"professional": 3, "personal": 2}


def includes(text, term):
    return bool(
        term.strip()
        and re.search(
            r"(?<!\w)" + re.escape(" ".join(term.split())) + r"(?!\w)",
            " ".join(text.split()),
            re.I,
        )
    )


def unique(xs):
    seen = set()
    return [x for x in xs if x and not (x.casefold() in seen or seen.add(x.casefold()))]


def keywords(a):
    return unique(a["must_have_skills"] + a["ats_keywords"] + a["nice_to_have_skills"])


def brief(p):
    return {
        k: p[k]
        for k in (
            "id",
            "project_name",
            "description",
            "impact",
            "tech_stack",
            "project_type",
        )
    }


def project_pool():
    return [Project.model_validate(x).model_dump() for x in store.rows("projects")]


seed = json.loads((store.ROOT / "backend/seed.json").read_text())
sample_ids = {p["id"] for p in seed["projects"]}


def personalized(template, project):
    if project["project_type"] != "professional":
        return project
    custom = template.get("employment", {}).get(project["id"], {})
    return project | {
        k: v
        for k, v in custom.items()
        if v and k in {"company_name", "role_title", "start_date", "end_date"}
    }


def eligible(s):
    return [
        personalized(s["template"], p)
        for p in project_pool()
        if s["template"]["id"] == seed["template"]["id"] or p["id"] not in sample_ids
    ]


def analyze(s):
    t = s["template"]
    jd = s["raw_jd_text"]
    source = dict(
        summary=t["base_summary"],
        skills=t["base_skills"],
        projects=[
            {"title": p["project_name"], "skills": p["tech_stack"]} for p in eligible(s)
        ],
    )
    evidence = json.dumps(source, ensure_ascii=False)
    if llm.key:
        a = llm.ask(
            s["thread_id"],
            "Requirements",
            """Extract the role, seniority, location restrictions and required and preferred skills from JD ONLY. Use exact, short, contiguous phrases copied verbatim from JD. Empty string or array for unknowns. Include ATS keywords. Compare to evidence only, flag hard blockers and ask short useful questions. Use direct evidence quotes for partial matches. Notes can guide questions, never count as evidence. Give actionable tailoring instructions.""",
            dict(
                jd=jd,
                evidence=source,
                skills=s["optional_skills_input"],
                projects=s["optional_projects_input"],
            ),
            UQ,
        ).model_dump()
    else:
        terms = unique(
            [v for group in t["base_skills"].values() for v in group]
            + [v for p in source["projects"] for v in p["skills"]]
            + "Kubernetes|Go|Golang|Java|JavaScript|Azure|C++|C#|GCP|CI/CD|Kafka|GraphQL|REST|APIs|Linux|RAG|LangGraph|LangChain|Node.js|Next.js|LLMs|Rust|Terraform|Jenkins|Agile|Figma|Excel|MongoDB|Machine learning|Tableau|Data analysis|Power BI|Salesforce|Spring Boot|Ruby|Vue|Swift|SaaS|B2B".split(
                "|"
            )
        )
        found = [word for word in terms if includes(jd, word)]
        optional = [
            x
            for x in found
            if any(
                includes(line, x)
                and re.search(r"preferred|bonus|nice.to.have", line, re.I)
                for line in re.split(r"[\n.]", jd)
            )
        ]
        field = lambda pattern: (
            m.group(0) if (m := re.search(pattern, jd, re.I)) else ""
        )
        a = dict(
            jd_analysis=dict(
                role_title=jd.splitlines()[0][:100],
                seniority_level=field(r"\d+\+? years?[^.\n]{0,32}|senior|junior|lead"),
                location_constraint=field(
                    r"(?:remote|hybrid|on.site|location)[^\n.]{0,65}"
                ),
                must_have_skills=[x for x in found if x not in optional],
                nice_to_have_skills=optional,
                ats_keywords=found,
            ),
            resume_match_analysis=dict(partial_or_transferable=[], missing_gaps=[]),
            tailoring_directives=[
                dict(
                    section="Experience",
                    action="prioritize",
                    instruction="Lead with evidence for " + ", ".join(found[:4]) + "."
                    if found
                    else "Confirm the key requirements before matching.",
                )
            ],
            hitl_checkpoint=dict(
                requires_human_input=True,
                questions=[
                    "Which responsibilities should the draft emphasize?",
                    "Can you meet the location and experience requirements?",
                ],
            ),
        )
    j = a["jd_analysis"]
    for field in ("must_have_skills", "nice_to_have_skills", "ats_keywords"):
        j[field] = unique([x for x in j[field] if includes(jd, x)])
    for field in ("seniority_level", "location_constraint", "role_title"):
        if not includes(jd, j[field]):
            j[field] = ""
    j["role_title"] = j["role_title"] or jd.splitlines()[0][:100]
    m = a["resume_match_analysis"]
    terms = keywords(j)
    m["exact_matches"] = [x for x in terms if includes(evidence, x)]
    m["partial_or_transferable"] = [
        v
        for v in m["partial_or_transferable"]
        if includes(evidence, v["resume_evidence"])
        and includes(jd, v["jd_requirement"])
    ]
    m["missing_gaps"] = unique(
        [x for x in terms if x not in m["exact_matches"]]
        + [
            x
            for x in m["missing_gaps"]
            if includes(jd, x) and not includes(evidence, x)
        ]
    )
    required = j["must_have_skills"] or terms
    m["match_score_estimate"] = round(
        100 * sum(x in m["exact_matches"] for x in required) / max(1, len(required))
    )
    return {"uq_agent_output": UQ(**a).model_dump(), "status": "hitl_1"}


def extract(s):
    approved = s["hitl1_approved"]
    kept = s.get("kept", [])
    blocked = set(s.get("excluded_project_ids", [])) | {p["id"] for p in kept}
    pool = [
        p
        for p in eligible(s)
        if p["id"] not in blocked
        and sum(q["project_type"] == p["project_type"] for q in kept)
        < limits[p["project_type"]]
    ]
    steering = s.get("steering", "") + " " + s["optional_projects_input"]
    scores = {}
    if llm.key and pool:
        for i in range(0, len(pool), 35):
            batch = pool[i : i + 35]
            result = llm.ask(
                s["thread_id"],
                "Project ranking",
                "Score each project for semantic relevance to the approved requirements, weighting the emphasis note. Use the original ID and one brief factual reason per project.",
                dict(
                    requirements=approved,
                    emphasis=steering,
                    projects=[brief(p) for p in batch],
                ),
                Ranking,
            )
            scores.update({x.id: x for x in result.projects})
    for p in pool:
        content = json.dumps(brief(p))
        matched = [x for x in keywords(approved) if includes(content, x)]
        boost = sum(
            1
            for x in set(re.findall(r"[\w+#.]{3,}", steering.lower()))
            if includes(content, x)
        )
        rank = scores.get(p["id"])
        lexical = 100 * len(matched) / max(1, len(keywords(approved)))
        score = 0.65 * rank.relevance_score + 0.35 * lexical if rank else lexical
        p.update(
            relevance_score=min(100, round(score + boost * 12)),
            matched_keywords=matched,
            selection_reason=rank.selection_reason
            if rank
            else (
                "Matches " + ", ".join(matched)
                if matched
                else "Available in your library. No exact keyword matches."
            ),
        )
    selected = []
    warnings = []
    for kind, cap in limits.items():
        group = [p for p in kept if p["project_type"] == kind]
        group += sorted(
            (p for p in pool if p["project_type"] == kind),
            key=lambda p: -p["relevance_score"],
        )[: cap - len(group)]
        if len(group) < cap:
            warnings.append(
                f"{len(group)} of {cap} {kind} projects available. Add a project or reset the pool."
            )
        selected += group
    return dict(
        extraction_agent_output={"projects": selected, "shortage_warning": warnings},
        status="hitl_2",
    )


def check_selection(s, choice):
    existing = {
        p["id"]: p for p in eligible(s) + s["extraction_agent_output"]["projects"]
    }
    rejected = set(s.get("excluded_project_ids", []))
    for p in choice.manual:
        existing.setdefault(p.id, p.model_dump())
    if not set(choice.excluded) <= set(existing) | rejected:
        raise HTTPException(422, "Invalid exclusion")
    if choice.action == "reset":
        return [], []
    if (
        len(set(choice.keep)) != len(choice.keep)
        or not set(choice.keep) <= set(existing) - rejected
    ):
        raise HTTPException(422, "Check your shortlist for unavailable projects.")
    keep = [existing[i] for i in choice.keep]
    if any(sum(p["project_type"] == k for p in keep) > v for k, v in limits.items()):
        raise HTTPException(422, "Choose up to 3 professional and 2 personal projects.")
    if choice.action == "repick":
        keep = []
    rejected.update(choice.excluded)
    rejected.update(p["id"] for p in s["extraction_agent_output"]["projects"])
    if choice.action == "repick":
        rejected.update(choice.keep)
    rejected.difference_update(p["id"] for p in keep)
    if not keep and choice.action == "draft":
        raise HTTPException(422, "Choose at least one project.")
    return keep, sorted(rejected)


def safe_copy(text, source):
    if re.search(r"https?://|www\.|[<>][a-z]+[ >]", text, re.I):
        return False
    numbers = lambda v: set(re.findall(r"\d+(?:[.,]\d+)*%?", v))
    if numbers(text) - numbers(source):
        return False
    names = re.findall(
        r"\b(?:[A-Z]{2,}[a-z\d]*|[A-Z][a-z]+[A-Z][\w.]*|[A-Z][a-z]+\+*)\b", text
    )
    return all(
        includes(source, name)
        or name in re.findall(r"(?:^|[.!?] )([A-Z][a-z]+)\b", text)
        for name in names
    )


def context(s):
    a = s["hitl1_approved"]
    return dict(
        role=s["uq_agent_output"]["jd_analysis"]["role_title"],
        priorities=keywords(a),
        answers=a["answers"],
        directives=s["uq_agent_output"]["tailoring_directives"],
        notes=s["optional_projects_input"],
        steering=s.get("steering", ""),
    )


def draft(s):
    a, t, projects = s["hitl1_approved"], s["template"], s["hitl2_approved"]
    skills = copy.deepcopy(t["base_skills"])
    terms = keywords(a)
    base = [v for group in skills.values() for v in group]
    extra = unique(
        a["confirmed"]
        + [
            x
            for p in projects
            for x in p["tech_stack"]
            if x.lower() in [z.lower() for z in terms]
        ]
    )
    extra = [x for x in extra if x.lower() not in [z.lower() for z in base]]
    if extra:
        skills.setdefault("Additional", []).extend(extra)
    order = lambda values: -sum(x.lower() in [z.lower() for z in terms] for x in values)
    skills = dict(sorted(skills.items(), key=lambda pair: order(pair[1])))
    sources = {p["id"]: brief(p) for p in projects}
    summary = t["base_summary"]
    generated = {}
    if llm.key:

        def validate(w):
            if len(w.entries) != len(sources) or {e.id for e in w.entries} != set(
                sources
            ):
                raise ValueError("Return exactly the supplied project IDs")
            return w

        w = llm.ask(
            s["thread_id"],
            "Draft",
            "Write a concise resume. Adapt to priorities only where evidenced. The context is not evidence. Use only the supplied skills and project facts. Summary under 32 words. Exactly 2 action-led bullets per project, 14–20 words each, under 140 characters. Keep metrics exact. No employer, title or date changes.",
            dict(
                context=context(s),
                summary=summary,
                skills=skills,
                projects=list(sources.values()),
            ),
            Writing,
            validate,
        )
        forbidden = [x for x in s["gaps"] if x not in a["confirmed"]]
        if any(
            includes(w.summary, x)
            and not includes(summary + " " + json.dumps([skills, sources]), x)
            for x in forbidden
        ):
            w.summary = summary
        if (
            len(w.summary.split()) <= 40
            and len(w.summary) <= 205
            and safe_copy(w.summary, summary + " " + json.dumps([skills, sources]))
        ):
            summary = w.summary
        generated = {e.id: e.bullets for e in w.entries}
    entries = []
    for p in projects:
        bullets = generated.get(p["id"], [])
        if llm.key and any(
            includes(" ".join(bullets), g)
            and not includes(json.dumps(sources[p["id"]]), g)
            for g in forbidden
        ):
            bullets = []
        if p["project_type"] == "personal" and len(bullets) > 2:
            bullets = []
        if not bullets or not all(
            len(b) <= 205 and safe_copy(b, json.dumps(sources[p["id"]]))
            for b in bullets
        ):
            bullets = [p["description"]]
            if p["impact"]:
                bullets.append(p["impact"])
            elif p["tech_stack"]:
                bullets.append("Used " + ", ".join(p["tech_stack"]) + ".")
        entries.append(dict(id=p["id"], title=p["project_name"], bullets=bullets))
    gap = [
        {
            "skill": x,
            "next_step": f"Find a concrete example of {x} in your work or complete a small project and document the result.",
        }
        for x in s["gaps"]
        if x not in a["confirmed"]
    ]
    return dict(
        draft_resume_json=dict(summary=summary, entries=entries, skills=skills),
        gap_report=gap,
        status="drafting",
    )


def suggest(s, d, request, compact=False):
    targets = {"/summary": d["summary"]}
    sources = {
        "/summary": json.dumps(
            [
                s["template"]["base_summary"],
                d["skills"],
                [brief(p) for p in s["hitl2_approved"]],
            ]
        )
    }
    for i, e in enumerate(d["entries"]):
        for j, b in enumerate(e["bullets"]):
            path = f"/entries/{i}/bullets/{j}"
            targets[path] = b
            sources[path] = json.dumps(brief(s["hitl2_approved"][i]))
    if llm.key:
        result = llm.ask(
            s["thread_id"],
            "Auto-fit" if compact else "Copilot",
            "Propose only requested edits using exact paths in targets. Use evidence for that path and original text only. Preserve all numerical facts and relevant skills. Keep each replacement under 180 characters. Return no patches if unsupported.",
            dict(
                request=request, targets=targets, evidence=sources, context=context(s)
            ),
            Suggestions,
        ).model_dump()
    else:
        result = dict(
            message="Local mode can remove filler phrases. Configure Gemini for custom rewrites.",
            patches=[],
        )
        for k, v in targets.items():
            if not compact and "summary" in request.lower() and k != "/summary":
                continue
            val = re.sub(
                r"\b(?:successfully |effectively |actively |significantly |in order |various |a variety of )",
                "",
                v,
                flags=re.I,
            )
            if val != v:
                result["patches"].append(
                    dict(op="replace", path=k, value=val[:1].upper() + val[1:])
                )
    safe = []
    for op in result["patches"]:
        path, value = op["path"], op["value"]
        before = targets.get(path)
        if (
            not before
            or value == before
            or not safe_copy(value, before + " " + sources[path])
        ):
            continue
        if any(x not in value for x in re.findall(r"\d+(?:[.,]\d+)*%?", before)):
            continue
        if any(
            includes(value, g) and not includes(before + " " + sources[path], g)
            for g in s["gaps"]
            if g not in s["hitl1_approved"]["confirmed"]
        ):
            continue
        if compact and (
            len(value) >= len(before)
            or any(
                includes(before, x) and not includes(value, x)
                for x in keywords(s["hitl1_approved"])
            )
        ):
            continue
        safe.append(dict(op, before=before))
    result["patches"] = safe
    if not safe and llm.key:
        result["message"] = (
            "No supported changes found. Try a more specific edit using facts already in the draft."
        )
    return result
