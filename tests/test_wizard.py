import unittest, tempfile, os, uuid, copy, io, zipfile
from unittest.mock import patch
from fastapi.testclient import TestClient
from docx import Document
from pypdf import PdfReader
from pydantic import ValidationError

temp = tempfile.TemporaryDirectory()
os.environ.update(
    DATA_DIR=temp.name,
    WIZARD_ENV="/dev/null",
    GEMINI_API_KEY="",
    CHAT_URL="",
    CHAT_KEY="",
    SUPABASE_URL="",
    DATABASE_URL="",
    SUPABASE_SERVICE_ROLE_KEY="",
    APP_PASSWORD="",
)
from backend import agents, render, llm, store
from backend.main import app
from backend.models import Project, JD

client = TestClient(app)
jd = "Backend Engineer\nRequired skills: Python, FastAPI, Docker, Redis. Preferred: Kubernetes, Kafka."


def post(path, body):
    r = client.post("/api/" + path, json=body)
    assert r.status_code == 200, r.text[:250]
    return r.json()


def start(profile=None):
    a = post(
        "sessions",
        {"profile_id": profile or agents.seed["template"]["id"], "raw_jd_text": jd},
    )
    root = "sessions/" + a["thread_id"]
    assert a["status"] == "hitl_1"
    assert client.get("/api/" + root).json()["uq_agent_output"] == a["uq_agent_output"]
    actual = a["uq_agent_output"]["jd_analysis"]
    actual["ats_keywords"].append("Delivery")
    a = post(
        root + "/skills",
        dict(
            {
                k: actual[k]
                for k in ("ats_keywords", "must_have_skills", "nice_to_have_skills")
            },
            answers=["Example"],
            confirmed=["Kubernetes"],
        ),
    )
    assert a["status"] == "hitl_2"
    return root, a


def select(a):
    return a["extraction_agent_output"]["projects"]


def choice(action, items, **kw):
    return (
        dict(
            action=action,
            keep=[p["id"] for p in items],
            excluded=[],
            manual=[],
            steering="Python",
        )
        | kw
    )


class Tests(unittest.TestCase):
    def test_library(self):
        with self.assertRaises(ValidationError):
            Project(
                **(agents.seed["projects"][0] | {"repo_url": "https://example.com"})
            )
        with self.assertRaises(ValidationError):
            Project(
                **(agents.seed["projects"][-1] | {"repo_url": "javascript:alert(1)"})
            )
        a = post(
            "templates",
            agents.seed["template"]
            | {"id": str(uuid.uuid4()), "profile_name": "New user"},
        )
        client.headers["x-wizard-session"] = a["token"]
        self.addCleanup(client.headers.pop, "x-wizard-session")
        root, s = start(a["id"])
        self.assertFalse(select(s))
        self.assertEqual(len(s["extraction_agent_output"]["shortage_warning"]), 2)
        self.assertEqual(
            client.delete("/api/library/resume_template/" + a["id"]).status_code, 200
        )

    def test_uploads(self):
        d = Document()
        d.add_paragraph(jd)
        buf = io.BytesIO()
        d.save(buf)
        pdf = render.fitz.open()
        page = pdf.new_page()
        page.insert_text((40, 60), jd)
        for name, body in [
            ("job.docx", buf.getvalue()),
            ("job.txt", jd.encode()),
            ("job.pdf", pdf.tobytes()),
        ]:
            result = client.post("/api/parse", files={"file": (name, body)})
            self.assertIn("Backend Engineer", result.json()["text"])
        self.assertEqual(
            client.post(
                "/api/parse", files={"file": ("bad.docx", b"not zip")}
            ).status_code,
            422,
        )

    def test_cycle_and_manual(self):
        root, s = start()
        group = select(s)
        self.assertEqual(
            [p["project_type"] for p in group], ["professional"] * 3 + ["personal"] * 2
        )
        s = post(root + "/projects", choice("replace", group[1:]))
        self.assertTrue(all(p in select(s) for p in group[1:]))
        self.assertNotIn(group[0], select(s))
        s = post(root + "/projects", choice("repick", select(s)))
        self.assertTrue(s["extraction_agent_output"]["shortage_warning"])
        s = post(root + "/projects", choice("reset", []))
        self.assertEqual(len(select(s)), 5)
        manual = agents.seed["projects"][-1] | {
            "id": str(uuid.uuid4()),
            "project_name": "Manual project",
        }
        s = post(
            root + "/projects",
            choice("replace", select(s)[:4] + [manual], manual=[manual]),
        )
        self.assertIn("Manual project", [p["project_name"] for p in select(s)])
        self.assertFalse(store.rows("projects", id=manual["id"]))

    def test_export(self):
        root, s = start()
        s = post(root + "/projects", choice("draft", select(s)))
        draft = s["draft_resume_json"]
        self.assertEqual(s["proof"]["count"], 1)
        self.assertIn("Kubernetes", draft["skills"]["Additional"])
        self.assertIn("Kafka", [g["skill"] for g in s["gap_report"]])
        self.assertNotIn("Kafka", str(draft))
        self.assertEqual(len(s["proof"]["pages"][0]["fields"]), 17)
        invalid = copy.deepcopy(draft)
        invalid["skills"].pop("Languages")
        self.assertEqual(
            client.post("/api/" + root + "/edit", json={"draft": invalid}).status_code,
            422,
        )
        for ext in ("docx", "pdf"):
            r = client.post(
                "/api/" + root + "/edit", json={"draft": draft, "action": ext}
            )
            self.assertEqual(r.status_code, 200)
            if ext == "pdf":
                doc = PdfReader(io.BytesIO(r.content))
                self.assertEqual(len(doc.pages), 1)
                text = doc.pages[0].extract_text()
                self.assertIn("Alex Morgan", text)
                self.assertNotIn("Kafka", text)
                self.assertNotIn("Jambhulkar", text)
                links = [a.get_object()["/A"]["/URI"] for a in doc.pages[0]["/Annots"]]
                self.assertEqual(sum("github.com/example/" in u for u in links), 2)
            else:
                with zipfile.ZipFile(io.BytesIO(r.content)) as archive:
                    self.assertEqual(
                        archive.read("word/_rels/document.xml.rels").count(
                            b"github.com/example/"
                        ),
                        2,
                    )
                    self.assertNotIn(b"{{", archive.read("word/document.xml"))
        long = copy.deepcopy(draft)
        long["entries"][0]["bullets"] = [
            "Detailed technical experience with databases and backend services. " * 12
        ] * 8
        edited = post(root + "/edit", {"draft": long})
        self.assertGreater(edited["proof"]["count"], 1)
        for ext in ("pdf", "docx"):
            self.assertEqual(
                client.post(
                    "/api/" + root + "/edit", json={"draft": long, "action": ext}
                ).status_code,
                409,
            )
        self.assertEqual(
            post(root + "/edit", {"draft": draft, "action": "fit"})["proof"]["count"], 1
        )

    def test_shared_hub_and_private_profiles(self):
        alice, bob = TestClient(app), TestClient(app)
        shared = post(
            "projects",
            agents.seed["projects"][0]
            | {"id": str(uuid.uuid4()), "project_name": "Team search"},
        )
        self.addCleanup(store.remove, "projects", shared["id"])
        results = []
        for person, name, title in [
            (alice, "Alice", "API Engineer"),
            (bob, "Bob", "Cloud Engineer"),
        ]:
            template = copy.deepcopy(agents.seed["template"])
            template.pop("id")
            template["personal_info"].update(
                full_name=name, email=name + "@example.org"
            )
            template.update(
                profile_name=name,
                password="testing-" + name,
                employment={
                    shared["id"]: {"role_title": title, "start_date": "Jan 2023"}
                },
            )
            login = person.post("/api/templates", json=template).json()
            self.addCleanup(store.remove, "resume_template", login["id"])
            person.headers.update({"x-wizard-session": login["token"]})
            home = person.get("/api/home").json()
            self.assertEqual(len(home["templates"]), 1)
            self.assertNotIn("password_hash", str(home))
            self.assertEqual(home["templates"][0]["personal_info"]["full_name"], name)
            self.assertIn(shared, home["projects"])
            self.assertEqual(home["sessions"], [])
            a = person.post(
                "/api/sessions", json={"profile_id": login["id"], "raw_jd_text": jd}
            ).json()
            self.assertNotIn("password_hash", str(a))
            root = "/api/sessions/" + a["thread_id"]
            body = {
                k: a["uq_agent_output"]["jd_analysis"][k]
                for k in ["must_have_skills", "nice_to_have_skills", "ats_keywords"]
            }
            group = select(
                person.post(
                    root + "/skills", json=dict(body, answers=[], confirmed=[])
                ).json()
            )
            self.assertEqual([p["id"] for p in group], [shared["id"]])
            self.assertEqual(group[0]["role_title"], title)
            proof = person.post(root + "/projects", json=choice("draft", group)).json()
            download = person.post(
                root + "/edit",
                json={"action": "pdf", "draft": proof["draft_resume_json"]},
            )
            text = PdfReader(io.BytesIO(download.content)).pages[0].extract_text()
            self.assertIn(name, text)
            self.assertIn(title, text)
            results.append((root, login["id"], proof))
        root, owner, doc = results[0]
        store.meter(
            doc["thread_id"], "Test", "demo", (100, 0, 25, 0), [0.25, 0.025, 1.5]
        )
        self.assertEqual(bob.get(root).status_code, 403)
        self.assertEqual(
            bob.post(
                root + "/edit",
                json={"action": "pdf", "draft": doc["draft_resume_json"]},
            ).status_code,
            403,
        )
        self.assertEqual(
            bob.post("/api/templates", json=doc["template"]).status_code, 403
        )
        self.assertEqual(
            bob.delete("/api/library/resume_template/" + owner).status_code, 403
        )
        self.assertEqual(
            bob.post(
                "/api/sessions", json={"profile_id": owner, "raw_jd_text": jd}
            ).status_code,
            403,
        )
        self.assertEqual(
            bob.get("/api/home").json()["sessions"][0]["usage"]["input_tokens"], 0
        )
        self.assertEqual(
            alice.get("/api/home").json()["sessions"][0]["usage"]["input_tokens"], 100
        )
        self.assertNotIn("Alice@example.org", bob.get("/api/home").text)
        self.assertEqual(
            bob.post(
                "/api/profiles/open", json={"profile_id": owner, "password": "wrong"}
            ).status_code,
            403,
        )
        bob.post("/api/projects", json=shared | {"project_name": "New team search"})
        self.assertIn("New team search", alice.get("/api/home").text)
        self.assertEqual(
            select(alice.get(root).json())[0]["project_name"], "Team search"
        )
        alice.post("/api/profiles/close", json={})
        self.assertEqual(alice.get(root).status_code, 401)
        new = alice.post(
            "/api/profiles/open",
            json={"profile_id": owner, "password": "testing-Alice"},
        ).json()
        alice.headers["x-wizard-session"] = new["token"]
        self.assertEqual(alice.get(root).status_code, 200)

    def test_legacy_session(self):
        root, _ = start()
        tid = root.split("/")[-1]
        original = store.rows("tailoring_sessions", thread_id=tid)[0]
        legacy = original.copy()
        legacy.pop("profile_id")
        store.put("tailoring_sessions", legacy)
        self.assertIn(
            tid, [s["id"] for s in client.get("/api/home").json()["sessions"]]
        )
        self.assertEqual(store.rows("tailoring_sessions", thread_id=tid)[0], original)

    def test_meter(self):
        class Response:
            def __init__(self, text):
                self.text = text

            def raise_for_status(self):
                pass

            def json(self):
                return {
                    "usageMetadata": dict(
                        promptTokenCount=120,
                        cachedContentTokenCount=20,
                        candidatesTokenCount=30,
                        thoughtsTokenCount=10,
                    ),
                    "candidates": [{"content": {"parts": [{"text": self.text}]}}],
                }

        result = JD(
            role_title="Engineer",
            seniority_level="",
            location_constraint="",
            must_have_skills=[],
            nice_to_have_skills=[],
            ats_keywords=[],
        )
        tid = str(uuid.uuid4())
        with (
            patch.object(
                llm.client,
                "post",
                side_effect=[Response("invalid"), Response(result.model_dump_json())],
            ),
            patch.object(llm, "rates", [0.25, 0.025, 1.5]),
            self.assertLogs("uvicorn.error", level="INFO") as logs,
        ):
            self.assertEqual(llm.ask(tid, "Test", "Analyze", {}, JD), result)
        u = store.usage(tid)
        self.assertEqual(u["input_tokens"], 240)
        self.assertEqual(u["output_tokens"], 80)
        self.assertAlmostEqual(u["cost_usd"], 0.000171)
        self.assertIn("resume_total", logs.output[-1])
        self.assertEqual(len(logs.output), 2)


if __name__ == "__main__":
    unittest.main()
