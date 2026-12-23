import os, sqlite3, json, logging, threading
from datetime import datetime, timezone
from uuid import uuid4
from pathlib import Path
from dotenv import load_dotenv
from langgraph.checkpoint.sqlite import SqliteSaver

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(os.getenv("WIZARD_ENV", ROOT / ".env"))
DATA = Path(os.getenv("DATA_DIR", ROOT / ".data")).resolve()
DATA.mkdir(exist_ok=True, parents=True, mode=0o700)
now = lambda: datetime.now(timezone.utc).isoformat()
keys = [
    os.getenv(k) for k in ("SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY", "DATABASE_URL")
]
if any(keys) and not all(keys):
    raise RuntimeError("Set all three Supabase variables or leave all three blank.")
remote = all(keys)
if remote:
    from supabase import create_client
    from langgraph.checkpoint.postgres import PostgresSaver
    import psycopg
    from psycopg.rows import dict_row

    db = create_client(*keys[:2])
    conn = psycopg.connect(
        keys[2],
        autocommit=True,
        prepare_threshold=None,
        row_factory=dict_row,
        options="-c search_path=wizard_graph",
    )
    saver = PostgresSaver(conn)
    saver.setup()
else:
    saver = SqliteSaver(sqlite3.connect(DATA / "graph.sqlite", check_same_thread=False))
    db = sqlite3.connect(DATA / "library.sqlite", check_same_thread=False)
    db.execute(
        "create table if not exists records(kind text,id text,body text, primary key(kind,id))"
    )
lock = threading.RLock()


def rows(kind, **where):
    with lock:
        if remote:
            result = []
            while True:
                query = db.table(kind).select("*").order("id")
                for k, v in where.items():
                    query = query.eq(k, v)
                batch = query.range(len(result), len(result) + 499).execute().data
                result.extend(batch)
                if len(batch) < 500:
                    return result
        data = [
            json.loads(r[0])
            for r in db.execute("select body from records where kind=?", (kind,))
        ]
        return [r for r in data if all(r.get(k) == v for k, v in where.items())]


def put(kind, row):
    with lock:
        if remote:
            db.table(kind).upsert(row).execute()
        else:
            with db:
                db.execute(
                    "insert or replace into records values(?,?,?)",
                    (kind, row["id"], json.dumps(row)),
                )
    return row


def remove(kind, id):
    with lock:
        if remote:
            db.table(kind).delete().eq("id", id).execute()
        else:
            with db:
                db.execute("delete from records where kind=? and id=?", (kind, id))


if not remote and not rows("meta"):
    seed = json.loads((ROOT / "backend/seed.json").read_text())
    for p in seed["projects"]:
        put("projects", p)
    put("resume_template", seed["template"])
    put("meta", {"id": "initialized"})


def usage(tid):
    calls = sorted(rows("usage_events", thread_id=tid), key=lambda c: c["created_at"])
    result = {
        k: sum(c[k] or 0 for c in calls)
        for k in [
            "input_tokens",
            "output_tokens",
            "cached_tokens",
            "thinking_tokens",
            "cost_usd",
        ]
    }
    result["cost_usd"] = round(result["cost_usd"], 10)
    result["incomplete"] = any(c["cost_usd"] is None for c in calls)
    return dict(result, calls=calls)


def meter(tid, stage, model, counts, rates):
    i, c, o, t = counts
    cost = (
        None
        if i is None or o is None
        else round(((i - c) * rates[0] + c * rates[1] + o * rates[2]) / 1_000_000, 10)
    )
    event = put(
        "usage_events",
        dict(
            id=str(uuid4()),
            thread_id=tid,
            stage=stage,
            model=model,
            input_tokens=i,
            cached_tokens=c,
            output_tokens=o,
            thinking_tokens=t,
            cost_usd=cost,
            created_at=now(),
        ),
    )
    total = usage(tid)
    total.pop("calls")
    logging.getLogger("uvicorn.error").info(
        "resume_usage %s", json.dumps(dict(call=event, resume_total=total))
    )


def link_profile(row_id, profile_id):
    """Add ownership to a legacy run without changing the content or its timestamps."""
    with lock:
        if remote:
            db.table("tailoring_sessions").update({"profile_id": profile_id}).eq(
                "id", row_id
            ).is_("profile_id", "null").execute()
        else:
            with db:
                db.execute(
                    "update records set body=json_set(body,'$.profile_id',?) where kind='tailoring_sessions' and id=? and json_extract(body,'$.profile_id') is null",
                    (profile_id, row_id),
                )
