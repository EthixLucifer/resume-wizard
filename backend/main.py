import hmac, os, base64, uuid, re, zipfile, logging
from io import BytesIO
from urllib.parse import urlsplit
from fastapi import FastAPI, HTTPException, Request, UploadFile, Response
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.exceptions import RequestValidationError
from starlette.concurrency import run_in_threadpool
from docx import Document
from pypdf import PdfReader
import httpx
from . import agents, flow, store, render, llm, profiles
from .models import Project, Start, Approval, Selection, Edit
from filelock import FileLock

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
password = os.getenv("APP_PASSWORD")


@app.middleware("http")
async def security(request: Request, call_next):
    if password:
        token = "Basic " + base64.b64encode(("wizard:" + password).encode()).decode()
        if not hmac.compare_digest(
            request.headers.get("authorization", "").encode(), token.encode()
        ):
            return Response(
                status_code=401,
                headers={"WWW-Authenticate": 'Basic realm="Resume Wizard"'},
            )
    elif request.url.hostname not in ["localhost", "127.0.0.1", "::1", "testserver"]:
        return Response("Configure APP_PASSWORD for non-local use.", 403)
    if request.method not in ("GET", "HEAD"):
        origin = request.headers.get("origin")
        if origin and urlsplit(origin).netloc != request.headers.get("host"):
            return Response(status_code=403)
        if int(request.headers.get("content-length") or "0") > 5_100_000:
            return Response(status_code=413)
    response = await call_next(request)
    response.headers.update(
        {
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "Referrer-Policy": "no-referrer",
        }
    )
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    issue = exc.errors()[0]
    return JSONResponse(
        {"detail": " / ".join(map(str, issue["loc"][1:])) + " — " + issue["msg"]}, 422
    )


def read_file(name, raw):
    try:
        if name.endswith(".pdf") and raw.startswith(b"%PDF"):
            reader = PdfReader(BytesIO(raw))
            if reader.is_encrypted or len(reader.pages) > 30:
                raise ValueError
            text = "\n".join(page.extract_text() or "" for page in reader.pages)
        elif name.endswith(".docx"):
            with zipfile.ZipFile(BytesIO(raw)) as z:
                if sum(i.file_size for i in z.infolist()) > 20_000_000 or any(
                    "vbaproject" in i.filename.lower() for i in z.infolist()
                ):
                    raise ValueError
                if any(
                    b"<!DOCTYPE" in z.read(n)
                    for n in z.namelist()
                    if n.endswith(".xml")
                ):
                    raise ValueError
            doc = Document(BytesIO(raw))
            text = "\n".join(
                [p.text for p in doc.paragraphs]
                + [
                    cell.text
                    for t in doc.tables
                    for row in t.rows
                    for cell in row.cells
                ]
            )
        elif name.endswith(".txt") and b"\x00" not in raw:
            text = raw.decode("utf-8-sig")
        else:
            raise ValueError
    except Exception:
        raise HTTPException(
            422, "Use a readable TXT, DOCX or unencrypted text PDF up to 30 pages."
        ) from None
    text = re.sub(r"[\x00-\x08\x0b-\x1f]", " ", text).strip()
    if not 10 <= len(text) <= 30000:
        raise HTTPException(
            422, "Provide 10–30,000 readable characters. Scans need OCR first."
        )
    return {"text": text}


@app.post("/api/parse")
async def parse(file: UploadFile):
    raw = await file.read(5_000_001)
    if len(raw) > 5_000_000:
        raise HTTPException(413, "Maximum file size is 5 MB.")
    return await run_in_threadpool(read_file, (file.filename or "").lower(), raw)


@app.get("/api/home")
def home(request: Request):
    pid = profiles.current(request)
    directory = store.rows("resume_template")
    active = next((profiles.public(r) for r in directory if r["id"] == pid), None)
    # Older sessions already have an owner in their durable graph snapshot.
    records = store.rows("tailoring_sessions")
    for r in records:
        if not r.get("profile_id"):
            with guard(r["thread_id"]):
                old = flow.graph.get_state(flow.config(r["thread_id"])).values or {}
                owner = old.get("profile_id") or old.get("template", {}).get("id")
                if owner:
                    r["profile_id"] = owner
                    store.link_profile(r["id"], owner)
    sessions = sorted(
        [r for r in records if active and r.get("profile_id") == pid],
        key=lambda x: x["updated_at"],
        reverse=True,
    )
    history = [
        dict(
            id=r["thread_id"],
            title=(r.get("uq_agent_output") or {})
            .get("jd_analysis", {})
            .get("role_title")
            or r["raw_jd_text"].splitlines()[0][:100],
            status=r["status"],
            updated=r["updated_at"],
            usage=store.usage(r["thread_id"]),
        )
        for r in sessions
    ]
    return dict(
        sample_ids=agents.sample_ids,
        sessions=history,
        templates=[active] if active else [],
        profiles=[profiles.label(r) for r in directory],
        active_id=pid if active else None,
        projects=agents.project_pool(),
        model=llm.model if llm.key else "Local mode",
        rates=llm.rates,
        storage="Supabase" if store.remote else "Local SQLite",
        engine="LibreOffice" if render.office() else "Fallback PDF",
    )


@app.post("/api/projects")
def save_project(p: Project):
    return store.put(
        "projects",
        p.model_dump(exclude_none=False) | {"created_at": p.created_at or store.now()},
    )


app.post("/api/templates")(profiles.save)
app.post("/api/profiles/open")(profiles.login)
app.post("/api/profiles/close")(profiles.logout)


@app.delete("/api/library/{kind}/{id}")
def delete(request: Request, kind: str, id: uuid.UUID):
    if kind not in ("projects", "resume_template"):
        raise HTTPException(404)
    with store.lock:
        if kind == "resume_template":
            profiles.check(request, str(id))
            profiles.revoke(str(id))
        store.remove(kind, str(id))
    return {"ok": True}


@app.post("/api/sync/{name}")
def sync(name: str):
    if not re.fullmatch(r"[A-Za-z0-9-]{1,39}", name):
        raise HTTPException(422, "Enter your GitHub username.")
    headers = {"Accept": "application/vnd.github+json"}
    if os.getenv("GITHUB_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    try:
        response = httpx.get(
            f"https://api.github.com/users/{name}/repos",
            params={"sort": "updated", "per_page": 100},
            headers=headers,
            timeout=20,
        )
        response.raise_for_status()
    except httpx.HTTPError:
        raise HTTPException(502, "Could not load public GitHub repositories.") from None
    existing = {p["repo_url"] for p in agents.project_pool()}
    count = 0
    for repo in response.json():
        if repo["fork"] or repo["html_url"] in existing or not repo["description"]:
            continue
        save_project(
            Project(
                project_name=repo["name"],
                description=repo["description"][:1200],
                tech_stack=([repo["language"]] if repo["language"] else [])
                + repo.get("topics", []),
                project_type="personal",
                repo_url=repo["html_url"],
            )
        )
        count += 1
    return {"added": count}


def view(s):
    result = dict(s, usage=store.usage(s["thread_id"]))
    if s["status"] in ("hitl_3", "exported"):
        result["proof"] = render.proof(s)
    return result


def guard(tid):
    return FileLock(str(store.DATA / (str(tid) + ".lock")), timeout=120)


@app.post("/api/sessions")
def start(request: Request, p: Start):
    profiles.check(request, p.profile_id)
    tid = str(uuid.uuid4())
    with guard(tid):
        return view(flow.start(tid, p))


def owned_state(request, id):
    s = flow.state(str(id))
    profiles.check(request, s.get("profile_id") or s["template"]["id"])
    if not store.rows("resume_template", id=s["template"]["id"]):
        raise HTTPException(404, "Profile unavailable.")
    return s


@app.get("/api/sessions/{id}")
def fetch(request: Request, id: uuid.UUID):
    with guard(id):
        return view(owned_state(request, id))


@app.post("/api/sessions/{id}/retry")
def retry(request: Request, id: uuid.UUID):
    with guard(id):
        s = owned_state(request, id)
        if s["status"] in ("analyzing", "extracting", "drafting"):
            s = flow.run(str(id), None)
        return view(s)


@app.post("/api/sessions/{id}/skills")
def approve(request: Request, id: uuid.UUID, a: Approval):
    with guard(id):
        return view(flow.approve(owned_state(request, id), a))


@app.post("/api/sessions/{id}/projects")
def shortlist(request: Request, id: uuid.UUID, c: Selection):
    with guard(id):
        return view(flow.choose(owned_state(request, id), c))


@app.post("/api/sessions/{id}/edit")
def edit(request: Request, id: uuid.UUID, e: Edit):
    with guard(id):
        result = flow.edit(owned_state(request, id), e)
        if e.action == "ask":
            return dict(result, usage=store.usage(str(id)))
        totals = store.usage(str(id))
        totals.pop("calls")
        logging.getLogger("uvicorn.error").info(
            "resume_%s %s",
            e.action,
            store.json.dumps(dict(thread_id=str(id), resume_total=totals)),
        )
        if e.action in ("pdf", "docx"):
            mime = (
                "application/pdf"
                if e.action == "pdf"
                else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            )
            return Response(
                result,
                media_type=mime,
                headers={
                    "Content-Disposition": f'attachment; filename="Resume.{e.action}"'
                },
            )
        return view(result)


web = store.ROOT / "frontend/out"
if web.exists():
    app.mount("/", StaticFiles(directory=web, html=True), name="web")
