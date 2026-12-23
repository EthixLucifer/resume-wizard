import base64, copy, json, os, shutil, subprocess, tempfile, re, sys
from io import BytesIO
from functools import lru_cache
from pathlib import Path
import pymupdf as fitz
from pypdf import PdfReader
from docx import Document
from docx.shared import Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from fastapi import HTTPException

cfg = json.loads(Path(__file__).with_name("template_config.json").read_text())
W, H = cfg["width"], cfg["height"]


def office():
    if os.getenv("SOFFICE"):
        return os.getenv("SOFFICE")
    if sys.platform == "darwin":
        binary = "/Applications/LibreOffice.app/Contents/MacOS/soffice"
        if Path(binary).is_file():
            return binary
        path = shutil.which("soffice")
        if path and Path(path).resolve().name.endswith(".sh"):
            return None
    return shutil.which("soffice") or shutil.which("libreoffice")


def clean(v):
    return re.sub(
        r"\s+", " ", re.sub(r"[\x00-\x08\x0b-\x1f\ufffe\uffff]", " ", v or "")
    ).strip()


def lines(t, projects, d):
    rows = []

    def add(text="", kind="body", **opts):
        if text or opts.get("parts"):
            rows.append(dict(text=clean(text), kind=kind, **opts))

    def section(text):
        add(text.upper(), "heading", bold=True)

    info = t["personal_info"]
    add(info["full_name"], "name", bold=True, center=True)
    parts = []
    for k, label in [
        ("email", info["email"]),
        ("phone", info["phone"]),
        ("location", info["location"]),
        ("github", "GitHub"),
        ("linkedin", "LinkedIn"),
        ("x", "X"),
        ("portfolio", "Portfolio Website"),
    ]:
        if info.get(k):
            parts.append(
                (
                    label,
                    "mailto:" + label
                    if k == "email"
                    else info[k]
                    if k not in ["location", "phone"]
                    else "",
                )
            )
    add(kind="contact", parts=parts, center=True)
    add(d["summary"], path="/summary")
    for kind, heading in [
        ("professional", "Work Experience"),
        ("personal", "Projects"),
    ]:
        group = [(i, p) for i, p in enumerate(projects) if p["project_type"] == kind]
        if not group:
            continue
        section(heading)
        for j, (i, p) in enumerate(group):
            entry = d["entries"][i]
            if kind == "professional":
                add(
                    (p["company_name"] or entry["title"]).upper(),
                    "title",
                    bold=True,
                    space=j > 0,
                    path=None if p.get("company_name") else f"/entries/{i}/title",
                )
                add(
                    p["role_title"] or entry["title"],
                    "subtitle",
                    italic=True,
                    right=" – ".join(
                        filter(None, [p.get("start_date"), p.get("end_date")])
                    ),
                    path=None if p.get("role_title") else f"/entries/{i}/title",
                )
            else:
                add(
                    entry["title"],
                    "title",
                    bold=True,
                    space=j > 0,
                    right="GitHub" if p.get("repo_url") else "",
                    link=p.get("repo_url"),
                    path=f"/entries/{i}/title",
                )
                add(", ".join(p["tech_stack"]), "subtitle", italic=True)
            for n, b in enumerate(entry["bullets"]):
                add(b, "bullet", path=f"/entries/{i}/bullets/{n}")
    if t["education"]:
        section("Education")
    for i, e in enumerate(t["education"]):
        add(e["school"].upper(), "title", bold=True, space=i > 0, right=e["location"])
        add(e["degree"], "subtitle", italic=True, right=e["date"])
    if d["skills"]:
        section("Skills & Interests")
    for i, (k, values) in enumerate(d["skills"].items()):
        add(", ".join(values), "skills", prefix=k + ": ", path=f"/skills/{i}")
    if t["certifications"]:
        section("Certifications")
    for e in t["certifications"]:
        add(e["name"], right=e["date"])
    for label, items in (t["other_sections"] or {}).items():
        if items:
            section(label)
        for v in items:
            add(v, "bullet")
    return rows


def spacing(r, l):
    return (
        l["section"] if r["kind"] == "heading" else l["entry"] if r.get("space") else 0
    )


def fontsize(r, l):
    return cfg.get(r["kind"], l["body"])


TEMPLATES = Path(__file__).with_name("templates")


def word(rows, l):
    from docx.text.paragraph import Paragraph

    doc = Document(TEMPLATES / "overleaf.docx")
    slots = {p.text.strip("{}"): p for p in doc.paragraphs}
    for slot in slots.values():
        slot._p.getparent().remove(slot._p)
    body = doc._element.body
    sec = doc.sections[0]
    sec.page_width = Pt(W)
    sec.page_height = Pt(H)
    sec.top_margin = sec.bottom_margin = Pt(l["vertical"])
    sec.left_margin = sec.right_margin = Pt(l["margin"])
    normal = doc.styles["Normal"]
    normal.font.name = cfg["font"]
    normal.font.size = Pt(l["body"])
    for row in rows:
        prototype = slots[row["kind"]]
        node = copy.deepcopy(prototype._p)
        body.insert(len(body) - 1, node)
        p = Paragraph(node, doc)
        p.clear()
        fmt = p.paragraph_format
        kind = row["kind"]
        fmt.keep_with_next = kind in ("heading", "title", "subtitle", "name")
        fmt.keep_together = True
        fmt.line_spacing = l["line"]
        fmt.space_after = Pt(l["gap"] + (1 if kind == "heading" else 0))
        fmt.space_before = Pt(spacing(row, l))
        if row.get("center"):
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        if row.get("right"):
            fmt.tab_stops.add_tab_stop(
                Pt(W - 2 * l["margin"] - 0.3), WD_TAB_ALIGNMENT.RIGHT
            )

        def run(text, bold=False, italic=False, url=""):
            token = p.add_run(
                clean(text) if not text.endswith(" ") else clean(text) + " "
            )
            token.bold = bold
            token.italic = italic
            token.font.size = Pt(fontsize(row, l))
            token.font.name = cfg["font"]
            token.font.color.rgb = RGBColor.from_string(cfg["color"])
            if url:
                token.underline = True
                link = OxmlElement("w:hyperlink")
                link.set(
                    qn("r:id"), p.part.relate_to(url, RT.HYPERLINK, is_external=True)
                )
                link.append(token._r)
                p._p.append(link)

        if kind == "contact":
            for j, (label, url) in enumerate(row["parts"]):
                if j:
                    p.add_run("  |  ")
                run(label, url=url)
            continue
        if kind == "bullet":
            run("•")
            p.add_run("\t")
        if row.get("prefix"):
            run(row["prefix"], True)
        run(row["text"], row.get("bold", False), row.get("italic", False))
        if row.get("right"):
            p.add_run("\t")
            run(
                row["right"],
                row.get("bold", False) and not row.get("link"),
                row.get("italic", False),
                row.get("link"),
            )
    buffer = BytesIO()
    doc.save(buffer)
    return buffer.getvalue()


def fallback(rows, l):
    # Portable PDF proof when the host has no office suite. Uses Times metrics.
    doc = fitz.open()
    m = l["margin"]
    top = l["vertical"]
    y = top
    page = doc.new_page(width=W, height=H)

    def length(txt, font="tiro"):
        return fitz.get_text_length(txt, fontname=font, fontsize=size)

    def draw(x, txt, font="tiro", url=""):
        page.insert_text((x, y), txt, fontname=font, fontsize=size)
        end = x + length(txt, font)
        if url:
            page.draw_line((x, y + 1), (end, y + 1), width=0.45)
            page.insert_link(
                {
                    "kind": fitz.LINK_URI,
                    "from": fitz.Rect(x, y - size, end, y + 2),
                    "uri": url,
                }
            )
        return end

    for r in rows:
        size = fontsize(r, l)
        height = size * l["line"] * 1.13
        font = "tibo" if r.get("bold") else "tiit" if r.get("italic") else "tiro"
        y += spacing(r, l)
        prefix = r.get("prefix", "")
        start = m + (11 if r["kind"] == "bullet" else 0)
        right = r.get("right", "")
        rf = "tiro" if r.get("link") else font
        width = W - m - start - (length(right, rf) + 8 if right else 0)
        parts = r.get("parts", [])
        if parts and length("  |  ".join(t for t, _ in parts)) > width:
            raise HTTPException(
                422, "Shorten the contact line or use LibreOffice for conversion."
            )
        if width < 45:
            raise HTTPException(422, "Shorten the right-aligned field in your profile.")
        wrapped = [""]
        for word in r["text"].split():
            proposed = (wrapped[-1] + " " + word).strip()
            if (
                length(proposed, font)
                + (length(prefix, "tibo") if len(wrapped) == 1 else 0)
                > width
            ):
                wrapped.append(word)
            else:
                wrapped[-1] = proposed
            if length(word, font) > width:
                raise HTTPException(
                    422, "A word is too long to fit. Add spaces or shorten it."
                )
        for i, line in enumerate(wrapped):
            if y + height + 4 > H - top:
                page = doc.new_page(width=W, height=H)
                y = top
            y += height
            if parts:
                x = (W - length("  |  ".join(t for t, _ in parts))) / 2
                for j, (txt, url) in enumerate(parts):
                    if j:
                        x = draw(x, "  |  ")
                    x = draw(x, txt, url=url)
            else:
                x = (W - length(line, font)) / 2 if r.get("center") else start
                if not i:
                    if prefix:
                        x = draw(x, prefix, "tibo")
                    if r["kind"] == "bullet":
                        draw(m, "·", "tibo")
                    if right:
                        draw(W - m - length(right, rf), right, rf, r.get("link"))
                draw(x, line, font)
        if r["kind"] == "heading":
            page.draw_line((m, y + 2), (W - m, y + 2), width=cfg["rule"])
            y += 2
        y += l["gap"]
    return doc.tobytes()


def fill_template(content):
    """Reflow the original Overleaf vector dividers to the filled Word section positions."""
    with (
        fitz.open(stream=content, filetype="pdf") as filled,
        fitz.open(TEMPLATES / "overleaf.pdf") as template,
    ):
        blank = template[0]
        xref = blank.get_contents()[0]
        raw = template.xref_stream(xref)
        pattern = rb"60 \d+ 680 1 re\nf\n"
        # Retain the template coordinate transform while moving its repeating rule.
        scale = 0.24 * 3.1054685
        for i, page in enumerate(filled):
            if i:
                template.fullcopy_page(0)
            target = template[i]
            rules = []
            for drawing in page.get_drawings():
                r = drawing["rect"]
                if r.width > 400 and r.height < 2:
                    rules.append(
                        f"{r.x0 / scale:.4f} {(r.y0 - 27) / scale:.4f} {r.width / scale:.4f} 1 re\nf\n".encode()
                    )
            stream = re.sub(pattern, b"", raw).replace(
                b"Q\nQ\n", b"".join(rules) + b"Q\nQ\n"
            )
            ref = template.get_new_xref()
            template.update_object(ref, "<<>>")
            template.update_stream(ref, stream)
            target.set_contents(ref)
            for a in target.get_links():
                target.delete_link(a)
            target.show_pdf_page(target.rect, filled, i, keep_proportion=False)
            for link in page.get_links():
                if link.get("uri"):
                    target.insert_link(
                        {
                            "kind": fitz.LINK_URI,
                            "from": link["from"],
                            "uri": link["uri"],
                        }
                    )
        return template.tobytes(garbage=4, deflate=True)


@lru_cache(maxsize=14)
def compile_files(serialized, level, exe):
    rows = json.loads(serialized)
    layout = cfg["layouts"][level]
    docx = word(rows, layout)
    if exe:
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            (path / "resume.docx").write_bytes(docx)
            try:
                subprocess.run(
                    [
                        exe,
                        "-env:UserInstallation=" + (path / "user").as_uri(),
                        "--headless",
                        "--convert-to",
                        "pdf",
                        "--outdir",
                        temp,
                        str(path / "resume.docx"),
                    ],
                    timeout=45,
                    capture_output=True,
                    check=True,
                )
                pdf = (path / "resume.pdf").read_bytes()
            except (OSError, subprocess.SubprocessError):
                raise HTTPException(
                    503,
                    "LibreOffice conversion failed. Check SOFFICE and server permissions.",
                ) from None
    else:
        pdf = fallback(rows, layout)
    pdf = fill_template(pdf)
    count = len(PdfReader(BytesIO(pdf)).pages)
    return docx, pdf, count


def build(s, d, level=0):
    rows = lines(s["template"], s["hitl2_approved"], d)
    return compile_files(json.dumps(rows, ensure_ascii=False), level, office())


def fit(s, d, allow_ai=True):
    for level in range(len(cfg["layouts"])):
        if build(s, d, level)[2] == 1:
            return d, level, 1
    if allow_ai:
        from .agents import suggest

        d = copy.deepcopy(d)
        for attempt in range(2):
            changes = suggest(
                s,
                d,
                "Shorten the longest bullets and summary by 20% without dropping facts. Remove only redundant wording.",
                True,
            )
            if not changes["patches"]:
                break
            for op in changes["patches"]:
                path = op["path"].split("/")
                if len(path) == 2:
                    d["summary"] = op["value"]
                else:
                    d["entries"][int(path[2])]["bullets"][int(path[4])] = op["value"]
            if build(s, d, level)[2] == 1:
                break
    return d, level, build(s, d, level)[2]


def proof(s):
    d = s["draft_resume_json"]
    level = s["level"]
    _, pdf, count = build(s, d, level)
    rows = lines(s["template"], s["hitl2_approved"], d)
    pages = []
    with fitz.open(stream=pdf, filetype="pdf") as doc:
        ylast = 0
        over = 0
        seen = set()
        for page in doc:

            def rect(box):
                return [
                    100 * box.x0 / W,
                    100 * box.y0 / H,
                    100 * box.width / W,
                    100 * box.height / H,
                ]

            fields = []
            for row in rows:
                if not row.get("path"):
                    continue
                txt = row["text"]
                hits = page.search_for(txt)
                if not hits:
                    hits = page.search_for(" ".join(txt.split()[:5]))
                if not hits:
                    continue
                hit = next((h for h in hits if tuple(h) not in seen), None)
                if hit is None:
                    continue
                seen.add(tuple(hit))
                for extra in hits[hits.index(hit) + 1 :]:
                    if extra.y0 < hit.y1 - 3 or extra.y0 > hit.y1 + 6:
                        break
                    seen.add(tuple(extra))
                    hit = hit | extra
                fields.append(
                    dict(
                        path=row["path"],
                        value=txt,
                        rect=rect(hit),
                        size=fontsize(row, cfg["layouts"][level]),
                    )
                )
            links = [
                dict(url=a["uri"], rect=rect(a["from"]))
                for a in page.get_links()
                if a.get("uri", "").startswith(("mailto:", "http://", "https://"))
            ]
            words = page.get_text("words")
            ylast = max([w[3] for w in words] + [0])
            if page.number:
                over += len({round(w[1]) for w in words})
            if page.number < 5:
                image = page.get_pixmap(matrix=fitz.Matrix(2, 2)).tobytes("png")
                pages.append(
                    dict(
                        image=base64.b64encode(image).decode(),
                        fields=fields,
                        links=links,
                    )
                )
    margin = cfg["layouts"][level]["vertical"]
    return dict(
        pages=pages,
        count=count,
        overflow=over,
        filled=round((ylast - margin) / (H - 2 * margin) * 100) if count == 1 else 100,
        engine="LibreOffice" if office() else "Fallback PDF",
    )
