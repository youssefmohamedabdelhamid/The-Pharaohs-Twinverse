"""CSE4203 course presentation (16:9, editable, speaker notes) covering Milestones 1-4 of StatueTwin.

Technical content comes from the four milestone documents and the measured prototype evidence. Diagrams are
drawn natively in simplified, readable form; the full draw.io sources stay in docs/diagrams/. Visual identity:
navy and gold on cream, section cartouches, card grids, shape tables.
Run:  PYTHONUTF8=1 .venv/Scripts/python docs/presentation/build_pptx.py
"""
from __future__ import annotations

import json
from pathlib import Path

from lxml import etree
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

H = Path(__file__).resolve().parent
D = H.parent
R = D.parent
CACHE = H / "_img"
CACHE.mkdir(exist_ok=True)

NAVY, INK, GOLD, CREAM = "13233F", "1E2833", "B8913A", "FAF7F0"
BORDER, BEIGE, SAND, LBLUE = "D9C4A0", "F1E8D8", "F4E9CF", "E6ECF4"
MIDNAVY, GREEN, LGREEN, ROSE, LROSE = "1F3558", "2F6E4E", "E3EFE7", "A0506B", "F7E9EE"
DGOLD, GREY, MUTED, WHITE = "7A5B17", "55606E", "8A7A5C", "FFFFFF"
FOOT = "StatueTwin  ·  CSE4203 Principles of Software Architecture  ·  Team The Pharaohs  ·  December 2026"

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]
N = {"n": 0}


def rgb(h):
    return RGBColor.from_string(h)


# ---------------------------------------------------------------- primitives
def text(s, x, y, w, h, t, size=14, color=INK, bold=False, italic=False, font="Calibri", align="l",
         anchor="t", spacing=0, line=1.0, after=0):
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = Inches(0.04)
    tf.margin_top = tf.margin_bottom = Inches(0.02)
    tf.vertical_anchor = {"t": MSO_ANCHOR.TOP, "m": MSO_ANCHOR.MIDDLE, "b": MSO_ANCHOR.BOTTOM}[anchor]
    _fill(tf, t, size, color, bold, italic, font, align, spacing, line, after)
    return tb


def _fill(tf, t, size, color, bold, italic, font, align, spacing=0, line=1.0, after=0):
    """t: str, or list of paragraphs; a paragraph is a str or a list of (text, {style}) runs."""
    paras = t if isinstance(t, list) else [t]
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = {"l": PP_ALIGN.LEFT, "c": PP_ALIGN.CENTER, "r": PP_ALIGN.RIGHT}[align]
        p.line_spacing = line
        p.space_after = Pt(after)
        runs = para if isinstance(para, list) else [(para, {})]
        for rt, st in runs:
            r = p.add_run()
            r.text = rt
            f = r.font
            f.size = Pt(st.get("size", size))
            f.bold = st.get("bold", bold)
            f.italic = st.get("italic", italic)
            f.name = st.get("font", font)
            f.color.rgb = rgb(st.get("color", color))
            if spacing:
                r._r.get_or_add_rPr().set("spc", str(spacing))


def rect(s, x, y, w, h, fill=WHITE, line=BORDER, lw=1.0, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.06, dash=False):
    sh = s.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if fill is None:
        sh.fill.background()
    else:
        sh.fill.solid()
        sh.fill.fore_color.rgb = rgb(fill)
    if line is None:
        sh.line.fill.background()
    else:
        sh.line.color.rgb = rgb(line)
        sh.line.width = Pt(lw)
        if dash:
            sh.line.dash_style = 4  # dash
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        sh.adjustments[0] = radius
    sh.shadow.inherit = False
    sh.text_frame.text = ""
    return sh


def shape_text(sh, t, size=13, color=INK, bold=False, italic=False, font="Calibri", align="c", anchor="m", margin=0.08):
    tf = sh.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = Inches(margin)
    tf.margin_top = tf.margin_bottom = Inches(0.03)
    tf.vertical_anchor = {"t": MSO_ANCHOR.TOP, "m": MSO_ANCHOR.MIDDLE, "b": MSO_ANCHOR.BOTTOM}[anchor]
    _fill(tf, t, size, color, bold, italic, font, align)
    return sh


def line(s, pts, color=GREY, width=1.5, dash=False, arrow=True):
    """Polyline through points (inches); arrowhead on the last segment."""
    for i in range(len(pts) - 1):
        (x1, y1), (x2, y2) = pts[i], pts[i + 1]
        c = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
        c.line.color.rgb = rgb(color)
        c.line.width = Pt(width)
        if dash:
            c.line.dash_style = 4
        if arrow and i == len(pts) - 2:
            ln = c.line._get_or_add_ln()
            tail = etree.SubElement(ln, qn("a:tailEnd"))
            tail.set("type", "triangle"); tail.set("w", "med"); tail.set("len", "med")


def picture(s, path, x, y, w, h, frame=None, align="c"):
    """Fit an image into the box, keeping its aspect ratio."""
    im = Image.open(path)
    r = min(w / im.width, h / im.height)
    pw, ph = im.width * r, im.height * r
    px = x + (w - pw) / 2 if align == "c" else x
    py = y + (h - ph) / 2
    pic = s.shapes.add_picture(str(path), Inches(px), Inches(py), Inches(pw), Inches(ph))
    if frame:
        pic.line.color.rgb = rgb(frame)
        pic.line.width = Pt(1.5)
    return pic


def crop(src, name, box=None, size=None):
    im = Image.open(src).convert("RGB")
    if box:
        w, h = im.size
        im = im.crop((int(box[0] * w), int(box[1] * h), int(box[2] * w), int(box[3] * h)))
    if size:
        im.thumbnail(size)
    out = CACHE / name
    im.save(out)
    return out


def chip(s, x, y, w, h, t, tone="gold", size=11):
    tones = {"gold": (SAND, BORDER, DGOLD), "green": (LGREEN, "9CC3AC", GREEN), "blue": (LBLUE, "A9BBD6", MIDNAVY),
             "rose": (LROSE, "D7A9B9", ROSE), "navy": (NAVY, NAVY, WHITE), "grey": ("EEEEEE", "C8C8C8", GREY)}
    f, ln, c = tones[tone]
    return shape_text(rect(s, x, y, w, h, f, ln, 1, radius=0.5), t, size, c, bold=True)


def octagon(s, x, y, d, label):
    o = rect(s, x, y, d, d, GOLD, DGOLD, 1, shape=MSO_SHAPE.OCTAGON)
    return shape_text(o, label, 12, WHITE, bold=True, margin=0)


# ---------------------------------------------------------------- slide frames
def base(dark=False):
    s = prs.slides.add_slide(BLANK)
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = rgb(NAVY if dark else CREAM)
    N["n"] += 1
    return s


def content(section, title, notes):
    s = base()
    cart = rect(s, 0.55, 0.17, max(2.6, 0.105 * len(section) + 0.9), 0.33, CREAM, GOLD, 1.25, radius=0.5)
    shape_text(cart, section.upper(), 10, GOLD, bold=True, margin=0.05)
    cart.text_frame.paragraphs[0].runs[0]._r.get_or_add_rPr().set("spc", "200")
    text(s, 0.55, 0.58, 12.3, 0.75, title, 30, NAVY, bold=True, font="Cambria", anchor="m")
    text(s, 0.55, 7.08, 9, 0.25, FOOT, 9, GREY)
    text(s, 12.2, 7.05, 0.6, 0.28, str(N["n"]), 10, GREY, align="r")
    s.notes_slide.notes_text_frame.text = notes
    return s


def note(s, t, y=6.62):
    text(s, 0.55, y, 12.2, 0.35, t, 12, GREY, italic=True)


def card(s, x, y, w, h, title, body, num=None, title_size=16, body_size=13.5, fill=WHITE):
    rect(s, x, y, w, h, fill, BORDER, 1)
    tx = x + 0.22
    if num is not None:
        c = rect(s, x + 0.2, y + 0.22, 0.56, 0.56, NAVY, GOLD, 1.25, shape=MSO_SHAPE.OVAL)
        shape_text(c, str(num), 15, GOLD, bold=True, font="Cambria", margin=0)
        tx = x + 0.95
    text(s, tx, y + 0.18, x + w - tx - 0.15, 0.45, title, title_size, NAVY, bold=True)
    text(s, tx, y + 0.62, x + w - tx - 0.15, h - 0.72, body, body_size, INK, line=1.05)


def table(s, x, y, widths, rows, row_h, size=11.5, head_size=12.5, first_bold=True, gap=0.05, heights=None,
          first_fill=BEIGE, aligns=None):
    """Shape table in the deck style: navy header, beige first column, white cells."""
    yy = y
    for r, row in enumerate(rows):
        hgt = heights[r] if heights else (0.42 if r == 0 else row_h)
        xx = x
        for c, cell in enumerate(row):
            w = widths[c]
            if r == 0:
                sh = rect(s, xx, yy, w - gap, hgt, NAVY, NAVY, 1, radius=0.12)
                shape_text(sh, cell, head_size, WHITE, bold=True, align="l", margin=0.1)
            else:
                fill = first_fill if c == 0 else WHITE
                sh = rect(s, xx, yy, w - gap, hgt, fill, BORDER, 0.75, radius=0.08)
                al = (aligns[c] if aligns else "l")
                if isinstance(cell, tuple):  # (text, chip tone)
                    shape_text(sh, cell[0], size, {"green": GREEN, "rose": ROSE, "gold": DGOLD, "blue": MIDNAVY,
                                                   "grey": GREY}[cell[1]], bold=True, align=al, margin=0.1)
                else:
                    shape_text(sh, cell, size, INK if c else NAVY, bold=(c == 0 and first_bold), align=al, margin=0.1)
            xx += w
        yy += hgt + gap
    return yy



# ---------------------------------------------------------------- extra primitives (diagrams)
PURPLE, LPURPLE, ORANGE, LORANGE = "6B3FA0", "EEE7F6", "B5561C", "FBEADF"


def bullets(s, x, y, w, h, items, size=13, color=INK, after=5, mark="▪  "):
    paras = []
    for it in items:
        runs = it if isinstance(it, list) else [(it, {})]
        paras.append([(mark, {"color": GOLD, "bold": True})] + runs)
    return text(s, x, y, w, h, paras, size, color, after=after, line=1.02)


def box(s, x, y, w, h, title, sub=None, fill=LBLUE, ln="8FA6C8", tc=NAVY, ts=13, ss=11, dash=False,
        shape=MSO_SHAPE.ROUNDED_RECTANGLE, lw=1.25, radius=0.08):
    sh = rect(s, x, y, w, h, fill, ln, lw, shape=shape, radius=radius, dash=dash)
    paras = [[(title, {"bold": True, "size": ts, "color": tc})]]
    if sub:
        paras.append([(sub, {"size": ss, "color": tc})])
    shape_text(sh, paras, ts, tc, margin=0.06)
    return sh


def can(s, x, y, w, h, title, sub=None, fill=BEIGE, ln=DGOLD, tc=NAVY, ts=13, ss=11):
    sh = rect(s, x, y, w, h, fill, ln, 1.25, shape=MSO_SHAPE.CAN)
    paras = [[(title, {"bold": True, "size": ts, "color": tc})]]
    if sub:
        paras.append([(sub, {"size": ss, "color": tc})])
    shape_text(sh, paras, ts, tc, margin=0.05)
    sh.text_frame.margin_top = Inches(0.18)
    return sh


def label(s, x, y, w, t, size=10.5, color=GREY, italic=True, align="l", bold=False, h=0.28):
    return text(s, x, y, w, h, t, size, color, italic=italic, align=align, bold=bold)


def zone(s, x, y, w, h, title, color, fill=None, size=11.5):
    rect(s, x, y, w, h, fill, color, 1.5, dash=True, radius=0.03)
    text(s, x + 0.1, y + 0.05, w - 0.2, 0.3, title, size, color, bold=True)


KINDS = {"sync": (NAVY, False), "reply": (GREY, True), "async": (PURPLE, True), "store": (ORANGE, False),
         "pkg": (DGOLD, True), "s3": (ORANGE, False)}


def arrow(s, pts, kind="sync", width=1.6):
    c, d = KINDS[kind]
    line(s, pts, c, width, dash=d)


def legend(s, x, y, items, w=12.2, size=11.5):
    """items: (kind or ('sw', fill, line), label) laid out in one row."""
    xx = x
    text(s, xx, y, 0.75, 0.3, "Legend", size, NAVY, bold=True)
    xx += 0.75
    for k, lab in items:
        if isinstance(k, tuple):
            rect(s, xx, y + 0.05, 0.32, 0.2, k[1], k[2], 1, radius=0.1, dash=(len(k) > 3 and k[3]))
        else:
            arrow(s, [(xx, y + 0.15), (xx + 0.36, y + 0.15)], k, 1.4)
        tw = 0.082 * len(lab) * size / 11.5 + 0.15
        text(s, xx + 0.42, y, tw, 0.3, lab, size, GREY)
        xx += 0.42 + tw + 0.12


def participants(s, names, xs, top, bottom, w=1.75):
    for n, x in zip(names, xs):
        box(s, x - w / 2, top, w, 0.46, n, fill=MIDNAVY, ln=MIDNAVY, tc=WHITE, ts=13)
        line(s, [(x, top + 0.46), (x, bottom)], "A0A7B0", 1, dash=True, arrow=False)


def msg(s, x1, x2, y, lab, kind="sync", size=12):
    arrow(s, [(x1, y), (x2, y)], kind, 1.5)
    lo, hi = min(x1, x2), max(x1, x2)
    w = max(hi - lo, 0.105 * len(lab) * size / 12 + 0.2)
    text(s, (lo + hi) / 2 - w / 2, y - 0.3, w, 0.28, lab, size, INK, align="c")


def self_msg(s, x, y, lab, size=12):
    line(s, [(x, y), (x + 0.28, y), (x + 0.28, y + 0.17), (x + 0.02, y + 0.17)], NAVY, 1.4)
    text(s, x + 0.34, y - 0.04, 4.6, 0.26, lab, size, INK)


def note_box(s, x, y, w, h, t, size=12):
    shape_text(rect(s, x, y, w, h, SAND, GOLD, 1, shape=MSO_SHAPE.RECTANGLE), t, size, INK, align="l", margin=0.07)


def code_block(s, x, y, w, h, lines_, size=11.5):
    sh = rect(s, x, y, w, h, "0F1B30", GOLD, 1, radius=0.04)
    tf = sh.text_frame
    tf.margin_left = tf.margin_right = Inches(0.15)
    tf.margin_top = Inches(0.08)
    tf.vertical_anchor = MSO_ANCHOR.TOP
    tf.word_wrap = True
    paras = []
    for ln in lines_:
        if ln.startswith("#"):
            paras.append([(ln, {"color": "8FA0B8", "italic": True})])
        else:
            paras.append([(ln, {"color": "F3E7C9"})])
    _fill(tf, paras, size, WHITE, False, False, "Consolas", "l", after=2)
    return sh


def tone_cell(t):
    """Verdict text -> coloured cell."""
    k = t.lower()
    if k.startswith("not met") or k.startswith("open (h"):
        return (t, "rose")
    if k.startswith("met") or k.startswith("accepted") or k.startswith("implemented") or k.startswith("resolved"):
        return (t, "green")
    if k.startswith("proposed") or k.startswith("partly") or k.startswith("open") or k.startswith("deferred"):
        return (t, "gold")
    return t


# ---------------------------------------------------------------- images
MAN = json.loads((R / "demo_assets" / "manifest.json").read_text(encoding="utf-8"))
SC = R / "docs" / "screenshots"
DG = R / "docs" / "diagrams"
EX = R / "experiments" / "charts"
STATUE = R / "demo_assets" / "B01_Input" / "2.png"
IMG_PHOTO = crop(STATUE, "p1.png", (0.1, 0.06, 0.9, 0.94))
IMG_AI = crop(R / "demo_assets/B02_Crack_Segmentation/overlays/2.png", "p2.png", (0.1, 0.06, 0.9, 0.94))
IMG_GF = crop(R / "demo_assets/B03_Validated_Masks/previews/2.png", "p3.png", (0.1, 0.06, 0.9, 0.94))
TEAM = [("Youssef Mohamed Abdelhamid Mohamed", "231006856"), ("Fatma Khalil Mohamed Khalil", "231014342"),
        ("Baraa Ayman Abdelshakour", "231014972"), ("Moustafa Waleed Mohamed Ezzat", "231014241"),
        ("Amal Youssef Salah", "231005601")]
S1, S2, S3, S4 = "01 · Milestone 1", "02 · Milestone 2", "03 · Milestone 3", "04 · Milestone 4"

# ================================================================= 1 title
s = base(dark=True)
picture(s, crop(STATUE, "title.png", (0.0, 0.03, 1.0, 0.97)), 9.0, 0.55, 3.75, 5.45, frame=GOLD)
text(s, 9.0, 6.08, 3.8, 0.6, "Statue of a Seated Man in a Cloak, Egypt (The Met, 30.8.73, CC0) — demonstration case 2.",
     10, "C9D1DE", italic=True)
text(s, 0.7, 0.45, 8.2, 0.35, "CSE4203  ·  Principles of Software Architecture", 16, "E8D9B5", bold=True)
text(s, 0.7, 0.85, 8.2, 0.35, "Team The Pharaohs  ·  Milestones 1–4: requirements, design, prototype, evaluation", 13, "C9D1DE")
text(s, 0.7, 1.3, 8.2, 1.0, "StatueTwin", 60, WHITE, bold=True, font="Cambria")
text(s, 0.7, 2.3, 8.2, 1.0, "A governed architecture for AI-assisted crack documentation of heritage statues",
     22, "E8E2D2", italic=True, font="Cambria")
text(s, 0.7, 3.42, 8.2, 0.35, "TEAM AND ASSIGNED PROTOTYPE RESPONSIBILITIES", 11.5, GOLD, bold=True, spacing=200)
ROLES = ["Core API, domain modules, checkpoints; ADRs, views, SAD",
         "Authentication and security; tests and QA experiments",
         "Web and exhibit user interfaces, 3D viewer",
         "Docker deployment, workers, asynchronous processing",
         "Dataset, fixtures; M4 evaluation, README, slides"]
for i, ((nm, sid), role) in enumerate(zip(TEAM, ROLES)):
    y = 3.85 + 0.44 * i
    text(s, 0.7, y, 3.45, 0.4, nm, 12.5, WHITE, bold=True)
    text(s, 4.12, y, 0.95, 0.4, sid, 12, "D9B977")
    text(s, 5.05, y + 0.01, 3.85, 0.4, role, 11.5, "C9D1DE")
text(s, 0.7, 6.18, 8, 0.4, "December 2026", 14, "C9D1DE")
s.notes_slide.notes_text_frame.text = (
    "Opening (30 s). StatueTwin helps conservators document cracks on historic statues. The talk follows the four course milestones: "
    "M1 requirements (slides 2–8), M2 architecture design (9–21), M3 the running prototype (22–30), M4 the lightweight ATAM evaluation (31–37), "
    "then conclusions. Every AI output in the prototype (crack analysis, restoration, 3D twin and mapping) is a labelled, prepared fixture; "
    "no trained model is integrated. Team: the responsibilities shown are the assigned prototype responsibilities from the contribution matrix "
    "(TEAM_CONTRIBUTIONS/CONTRIBUTION_MATRIX.md). Youssef, Fatma, Baraa and Moustafa have pushed their packages to the team repository; "
    "Amal's package (dataset, fixtures, M4, README, presentation) is the last upload that completes it.")

# ================================================================= M1
s = content(f"{S1} · Overview", "Problem, objectives and scope",
            "M1 Section 1 and the proposal. Problem: visual inspection and manual records make assessments slow, subjective and hard to compare; "
            "evidence and review history are scattered. The images show the governed idea on demonstration case 2: a real CC0 photograph, an AI "
            "proposal and the mask after a human validated it at GF. Scope: the course prototype covers the whole B1–B10 path, but every AI "
            "output — crack segmentation, restoration, the 3D twin and its mapping — is a prepared fixture returned only for the six known demo "
            "photographs (filename and SHA-256). A trained model, photogrammetry, registration and hologram hardware are future work (M1 U1).")
for i, (t, items) in enumerate([
        ("Problem", ["Damage assessed by eye and manual records", "Slow, subjective, hard to compare",
                     "Evidence and history scattered"]),
        ("Objectives", ["AI proposes; trained people decide", "Measurements, cited reports",
                        "Versioned, audited records", "Restricted data stays on the host"]),
        ("Scope of the prototype", [[("Real: ", {"bold": True, "color": GREEN}), ("upload + QC, review, measurement, "
                                     "reports, access control, audit", {})],
                                    [("Fixtures: ", {"bold": True, "color": DGOLD}), ("all AI outputs — crack masks, restoration, 3D twin", {})],
                                    [("Out: ", {"bold": True, "color": ROSE}), ("trained model, hologram hardware", {})]])]):
    x = 0.55 + i * 4.1
    rect(s, x, 1.45, 3.95, 3.0, WHITE, BORDER, 1)
    text(s, x + 0.22, 1.56, 3.5, 0.4, t, 18, NAVY, bold=True)
    bullets(s, x + 0.22, 2.05, 3.6, 2.35, items, 15, after=4)
for i, (img, cap) in enumerate([(IMG_PHOTO, "Photograph (real)"), (IMG_AI, "AI proposal (fixture)"), (IMG_GF, "Validated at GF")]):
    x = 0.55 + i * 1.95
    picture(s, img, x, 4.62, 1.6, 1.72, frame=BORDER)
    text(s, x - 0.15, 6.38, 1.9, 0.3, cap, 12, NAVY, bold=True, align="c")
    if i < 2:
        line(s, [(x + 1.62, 5.48), (x + 1.9, 5.48)], GOLD, 2)
rect(s, 6.5, 4.62, 6.3, 2.05, LBLUE, "A9BBD6", 1)
text(s, 6.7, 4.7, 6.0, 0.4, "Why it is architecturally interesting", 16, NAVY, bold=True)
bullets(s, 6.7, 5.13, 6.0, 1.5, ["Analysis changes; review and reports must not",
                                  "Speed and recovery vs. human review and integrity",
                                  "Trust is structural: checkpoints, versions, citations"], 14.5, after=3)

s = content(f"{S1} · Stakeholders", "Stakeholders and their concerns",
            "M1 Section 2. Nine stakeholders. Highlight separation of duties (nobody approves their own work), data rights (S6) "
            "and that visitors only see the offline exhibit (S9). S7 is the course team and instructor: they need C4/4+1 views, ADRs "
            "and a conforming prototype.")
table(s, 0.55, 1.42, [3.0, 3.55, 5.7], [
    ["Stakeholder", "Role", "Key concerns"],
    ["S1 Conservator / Lead Conservator", "Validates masks (GF); decides GC, GR", "Explainable, correctable results; every claim sourced; no self-approval"],
    ["S2 Field technician", "Only uploading role", "Fast upload; clear photo-quality feedback; provenance and licence"],
    ["S3 Museum curator", "Business owner; approves visitor content (GP)", "Condition history; verified facts kept apart from uncertain findings"],
    ["S4 Administrator / operator", "Runs the platform", "Recovery, backups, user management, near-zero cost"],
    ["S5 ML engineer / annotator", "Analysis and evaluation", "Fixed artifact-level test split; complete experiment records"],
    ["S6 Heritage authority", "Data-rights holder", "Licences respected; nothing leaves the institution; audit trail"],
    ["S7 Course team and instructor", "Developers and assessor", "Documented views and ADRs; prototype conforms; realistic scope"],
    ["S8 Researcher", "Reads approved technical data", "Measurements, history, provenance; AI output clearly labelled"],
    ["S9 Museum visitor", "Uses the offline exhibit only", "Approved content only; no technical data"]], 0.5, size=12)

# ---- context (native C4 L1)
s = content(f"{S1} · System context", "System context (C4 Level 1)",
            "M1 Section 3 (diagram redrawn for readability; full draw.io source docs/diagrams/c4_context.drawio). All staff use a browser over "
            "HTTPS. The only external system is the museum catalog (the demo seeds public Met Open Access facts, cited). The exhibit is a separate, "
            "isolated system that receives only a one-way signed package; the visitor never reaches the core.")
P = [("Field Technician", "uploads photographs"), ("Conservator / Lead", "GF · GC · GR"), ("Museum Curator", "visitor packs · GP"),
     ("Researcher", "reads approved records"), ("Admin / ML Engineer", "users · audit · registry")]
for i, (n, d) in enumerate(P):
    x = 0.95 + i * 2.35
    rect(s, x + 0.72, 1.38, 0.38, 0.38, NAVY, NAVY, 1, shape=MSO_SHAPE.OVAL)
    box(s, x, 1.68, 1.82, 0.72, n, d, fill=NAVY, ln=NAVY, tc=WHITE, ts=12, ss=10.5, radius=0.25)
core = box(s, 3.4, 3.35, 6.5, 1.25, "StatueTwin core  [software system]",
           "crack documentation · governed review GF, GC, GR, GP · 3D twin · condition reports · restoration hypotheses",
           fill="1F5FA8", ln="1F5FA8", tc=WHITE, ts=15, ss=11.5)
cxs = [0.95 + i * 2.35 + 0.91 for i in range(5)]
arrow(s, [(cxs[0], 2.4), (cxs[0], 2.9), (3.9, 2.9), (3.9, 3.35)])
arrow(s, [(cxs[1], 2.4), (cxs[1], 3.35)])
arrow(s, [(cxs[2], 2.4), (cxs[2], 3.35)])
arrow(s, [(cxs[3], 2.4), (cxs[3], 3.35)])
arrow(s, [(cxs[4], 2.4), (cxs[4], 2.9), (9.4, 2.9), (9.4, 3.35)])
label(s, 4.27, 2.92, 2.26, "HTTPS intended; demo: HTTP", align="c")
box(s, 0.55, 3.45, 2.3, 1.05, "Museum catalog", "external system · Met Open Access (CC0)", fill="8C8C8C", ln="8C8C8C", tc=WHITE, ts=12.5)
arrow(s, [(2.85, 3.97), (3.4, 3.97)])
label(s, 1.0, 4.55, 2.6, "catalog facts (seeded, cited)")
box(s, 10.45, 3.45, 2.35, 1.05, "Offline exhibit", "isolated system · screen simulation", fill=GOLD, ln=DGOLD, tc=WHITE, ts=12.5)
arrow(s, [(9.9, 3.97), (10.45, 3.97)], "pkg")
label(s, 9.45, 4.6, 2.6, "one-way signed package", align="c")
rect(s, 11.44, 5.25, 0.38, 0.38, "6E6E6E", "6E6E6E", 1, shape=MSO_SHAPE.OVAL)
box(s, 10.7, 5.55, 1.85, 0.62, "Museum visitor", "exhibit screen only", fill="6E6E6E", ln="6E6E6E", tc=WHITE, ts=12, radius=0.25)
arrow(s, [(11.62, 5.25), (11.62, 4.5)])
legend(s, 0.55, 6.55, [(("sw", NAVY, NAVY), "staff person"), (("sw", "1F5FA8", "1F5FA8"), "StatueTwin"),
                       (("sw", GOLD, DGOLD), "isolated exhibit"), (("sw", "8C8C8C", "8C8C8C"), "external"),
                       ("sync", "request / data flow"), ("pkg", "one-way signed package")])

s = content(f"{S1} · Functional requirements", "Functional requirements: MoSCoW and prototype status",
            "M1 Section 4. The MoSCoW column is the original Milestone 1 priority and was not changed. The right column is what the M3 prototype "
            "does; later architectural changes are marked with their ADR. FR-13 as written in Milestone 1 already limits restoration proposals to "
            "the approved damaged areas. The raw-AI-mask variant was a later prototype design proposal, recorded as an open question in "
            "ADR-014; it was never the requirement. ADR-014 (revised 11 Dec 2026, Proposed) settles the design on the GF-validated mask, which "
            "implements the original FR-13. FR-15 stays Won't for this release: only its governed publication path is simulated. FR-06, FR-11 "
            "and FR-12 are not implemented. All AI results behind FR-03 and FR-13/14 are prepared fixtures.")
table(s, 0.55, 1.42, [1.75, 4.75, 1.6, 4.15], [
    ["ID", "Requirement (short)", "M1 priority", "M3 prototype (later change)"],
    ["FR-01", "Upload photos with provenance and QC", "Must", ("Yes", "green")],
    ["FR-02", "Confirm artifact type and material", "Must", ("Yes: catalog step", "green")],
    ["FR-03 / 04", "Crack masks; corrections as versions", "Must", ("Yes: fixtures; GF (ADR-010)", "green")],
    ["FR-07–09", "Cited assessment, report, approval", "Must", ("Yes: verifier (ADR-012); GC", "green")],
    ["FR-10", "Users, roles and audit log", "Must", ("Yes: hash-chained audit", "green")],
    ["FR-05", "Area, length, width with units", "Should", ("Basic: px, NOT CALIBRATED", "gold")],
    ["FR-13 / 14", "Restoration in approved damage; 3D twin", "Could", ("Fixtures; GF mask (ADR-014)", "gold")],
    ["FR-15 / 16", "Visitor exhibit; researcher access", "Won't / Could", ("Simulated exhibit; GP", "gold")],
    ["FR-06 / 11 / 12", "Damage classes; evaluation; import", "Should / Could", ("Not implemented", "grey")]], 0.5,
      size=15, head_size=15, gap=0.06)

s = content(f"{S1} · Quality attribute scenarios", "Eight measurable quality attribute scenarios",
            "M1 Section 5, six-part form; the slide shows source/stimulus and the response measure, the full form is in the document. Environments: "
            "QAS-1 normal operation, 10 concurrent users, images up to 4096 × 4096 px; QAS-2 work in progress; QAS-3, QAS-8 normal operation; "
            "QAS-4 planned development; QAS-5 desktop browser; QAS-6 fixed artifact-level test set; QAS-7 verified reference sources. "
            "QAS-1 to QAS-7 come from Milestone 1. QAS-8 (data protection) was introduced in Milestone 2 together with ASR-6 (update U6). "
            "Response measures are unchanged since then; only the stimulus/environment of QAS-1 and QAS-2 was made precise (U7). QAS-1, 2, 3 "
            "and 8 were measured in M3.")
table(s, 0.55, 1.42, [2.55, 3.65, 6.05], [
    ["Scenario", "Source → stimulus", "Response measure"],
    ["QAS-1 Performance", "Image submitted; 10 users", "p95 ≤ 8 s · progress ≤ 1 s · ≥ 95 % long ≤ 60 s"],
    ["QAS-2 Availability", "Worker killed mid-job", "Detect ≤ 30 s · ≥ 95 % recover ≤ 60 s · no loss"],
    ["QAS-3 Security", "Unauthorised approve / edit", "50/50 rejected, logged ≤ 1 s · integrity OK"],
    ["QAS-4 Modifiability", "Analysis approach changed", "≤ 2 person-days · regression tests pass"],
    ["QAS-5 Usability", "New user corrects a mask", "≥ 80 % of 10 users ≤ 5 min · score ≥ 70"],
    ["QAS-6 Testability", "Evaluation repeated", "≤ 30 min · match to 3 decimals"],
    ["QAS-7 Trust", "Assessment without evidence", "≥ 95 % of 30 abstain · all claims cited"],
    ["QAS-8 Data protection", "Restricted data sent outside", "20/20 blocked, logged ≤ 1 s · none leaves"]], 0.5,
      size=15, head_size=15, gap=0.06)
chip(s, 0.55, 6.42, 12.25, 0.42, "QAS-1 to QAS-7 from Milestone 1  ·  QAS-8 introduced in Milestone 2 (with ASR-6)  ·  "
     "measures unchanged since", "blue", 13)

s = content(f"{S1} · Constraints and ASRs", "Constraints and prioritised ASRs",
            "M1 Sections 6 and 7.1. Constraints bound the solution space: low cost and own hardware (TC-3), licences (TC-5, BC-2), mandatory "
            "human checkpoints (BC-3) and the rule that StatueTwin never authorises physical treatment (BC-1). ASRs are ranked by business value "
            "and architectural impact; ASR-6 was raised to high impact in M2 (QAS-8).")
rect(s, 0.55, 1.42, 4.55, 5.2, WHITE, BORDER, 1)
text(s, 0.75, 1.52, 4.2, 0.4, "Constraints", 16, NAVY, bold=True)
bullets(s, 0.75, 1.95, 4.25, 4.6, [
    [("TC-1 ", {"bold": True}), ("crack detection first", {})], [("TC-2 ", {"bold": True}), ("one fixed test set for all approaches", {})],
    [("TC-3 ", {"bold": True}), ("free / low-cost, team hardware", {})], [("TC-4 ", {"bold": True}), ("controlled demo environment", {})],
    [("TC-5 ", {"bold": True}), ("suitable licences", {})], [("BC-1 ", {"bold": True}), ("never authorises treatment; restoration = hypothesis", {})],
    [("BC-2 ", {"bold": True}), ("no sharing of restricted data", {})], [("BC-3 ", {"bold": True}), ("checkpoints GF, GC, GR, GP; separation of duties", {})],
    [("BC-4 ", {"bold": True}), ("verified, licence-checked sources", {})], [("OC-1 ", {"bold": True}), ("no conservator advisor yet", {})]], 12, after=3)
table(s, 5.3, 1.42, [0.75, 4.55, 1.55, 0.9], [
    ["Rank", "Architecturally significant requirement", "Quality", "BV, AI"],
    ["1", "ASR-1 Adaptable damage analysis", "Modifiability", "H, H"],
    ["2", "ASR-2 Human review and versioned records", "Integrity", "H, H"],
    ["3", "ASR-3 Evidence-based reporting", "Trust", "H, H"],
    ["4", "ASR-4 Responsive, recoverable, low cost", "Perf., avail.", "M, H"],
    ["5", "ASR-5 Repeatable analysis evaluation", "Testability", "M, H"],
    ["6", "ASR-6 Heritage data protection", "Data prot.", "H, H"]], 0.62, size=12.5, aligns=["c", "l", "l", "c"])
text(s, 5.3, 6.05, 7.5, 0.55, "Not ASRs: usable review workflow (rank 7), more damage categories (8), media intake (9), measurement and reporting (10).", 11.5, GREY, italic=True)

# ---- utility tree (M1)
s = content(f"{S1} · Utility tree", "Utility tree and competing quality attributes",
            "M1 Section 7.2, ranked (business value, architectural impact). The (H, H) leaves drive the architecture: trustworthiness, "
            "modifiability and data protection. Competing attributes (M1 7.4) reappear as trade-off points in the M4 evaluation.")
root = box(s, 0.55, 3.55, 1.2, 0.6, "Utility", fill=NAVY, ln=NAVY, tc=WHITE, ts=14)
UT = [("Trustworthiness", "QAS-7 cite-or-abstain assessments", "H, H"),
      ("", "QAS-3 · FR-02/04/09 human approval, versioned records", "H, H"),
      ("Modifiability", "QAS-4 change analysis without redesign", "H, H"),
      ("Data protection", "QAS-8 restricted data never leaves the host", "H, H"),
      ("Performance", "QAS-1 prompt results, visible progress", "M, H"),
      ("Availability", "QAS-2 recover interrupted tasks, no loss", "M, H"),
      ("Testability", "QAS-6 repeatable evaluation", "M, H"),
      ("Security", "QAS-3 role checks, unauthorised actions audited", "H, M"),
      ("Usability", "QAS-5 correct a mask within 5 minutes", "H, M")]
for i, (a, sc, rk) in enumerate(UT):
    y = 1.42 + i * 0.54
    if a:
        hh = 1.02 if a == "Trustworthiness" else 0.46
        box(s, 2.25, y, 2.1, hh, a, fill=LBLUE, ts=12.5)
        line(s, [(1.75, 3.85), (2.0, 3.85), (2.0, y + hh / 2), (2.25, y + hh / 2)], GREY, 1.2, arrow=False)
    line(s, [(4.35, y + 0.23), (4.6, y + 0.23)], GREY, 1.2, arrow=False)
    shape_text(rect(s, 4.6, y, 6.35, 0.46, WHITE, BORDER, 0.75), sc, 12.5, INK, align="l", margin=0.12)
    chip(s, 11.1, y + 0.05, 1.0, 0.36, rk, "navy" if rk == "H, H" else "gold", 12)
chip(s, 0.55, 6.35, 12.25, 0.42, "Competing: performance vs. trustworthiness  ·  security and integrity vs. usability  ·  modifiability vs. performance", "rose", 12)

# ================================================================= M2
s = content(f"{S2} · Architectural style", "Style comparison and selection",
            "M2 Sections 2.1–2.3. Qualitative scores (++ strong fit … −− poor fit) with a reason per cell in the M2 document. Key argument: ASR-2 "
            "needs the checkpoint decision, version freeze and audit event in one transaction; microservices and event-driven need sagas. The "
            "layered monolith fails ASR-4 because a 5–60 s inference blocks API workers and a model crash stops review. Milestone 3 confirmed the "
            "choice: 20 worker crashes did not interrupt browsing and review.")
G = lambda t: (t, "green")
B = lambda t: (t, "rose")
table(s, 0.55, 1.42, [3.25, 2.25, 2.25, 2.25, 2.25], [
    ["Criterion", "A Layered monolith", "B Microservices", "C Event-driven", "D Modular monolith + workers"],
    ["ASR-1 change analysis", B("− tangled"), G("++ own service"), "+ new consumers", G("++ provider port")],
    ["ASR-2 checkpoint transaction", "+ one transaction", B("− sagas"), B("− ordering"), G("++ one transaction")],
    ["ASR-4 performance", B("− blocks API"), "+ scale per service", "+ async", "+ queue + progress"],
    ["ASR-4 availability", B("−− crash stops review"), G("++ isolated"), "+ buffered", "+ worker crash isolated"],
    ["BC-2 data protection", "+ small surface", B("− many endpoints"), B("− data copied"), "+ one internal API"],
    ["Deployment / operation", G("++ one unit"), B("−− ~8 pipelines"), B("− broker topology"), "+ ~10 containers"],
    ["Feasibility (5 students)", G("++"), B("−−"), B("−"), "+"]], 0.5, size=12, aligns=["l", "c", "c", "c", "c"])
b = rect(s, 0.55, 5.85, 12.25, 0.75, NAVY, NAVY, 1, radius=0.15)
shape_text(b, [[("Decision: D  ", {"bold": True, "color": GOLD}), ("— the only option strong on both ASR-2 (one transaction per decision) and "
               "ASR-4 (slow, crash-prone AI work isolated in workers). ADR-001, Accepted by the team on 20 Nov 2026.", {})]], 14, WHITE, align="l", margin=0.25)

# ---- system block diagram (reference style, as built)
s = content(f"{S2} · System architecture", "System block diagram: B1–B10, four human checkpoints",
            "Walk the main row left to right: B1 acquisition and quality control, B2 AI crack proposal (fixture), B3 mask review and validation (GF), "
            "B4 measurement (pixels, NOT CALIBRATED), B7 evidence-grounded report, GC, then the approved condition record. Parallel branch: B5 "
            "documentation twin from the photographs; B6 maps the GF-validated masks onto the validated twin and, by domain event, adds twin-surface "
            "values (mm, SIMULATED scale) to B4; the crack layer enters a report only through an explicit evidence refresh (new version, new GC). "
            "B8 restoration is optional, runs on the GF-validated mask (ADR-014) and is reviewed at GR; a GR-approved hypothesis may join the visitor "
            "pack. B9 needs the GC-approved facts and the twin with its crack layer; GP releases the signed package to the offline exhibit B10.")
K = 0.006944
X = lambda px: px * K
BW, BH = X(237), X(136)
REQ, OPT, CHK, OUT = (LBLUE, "8FA6C8", False), (LROSE, ROSE, True), (SAND, GOLD, False), (LGREEN, GREEN, False)


def blk(x, y, code, name, kind=REQ, w=BW, h=BH):
    sh = rect(s, x, y, w, h, kind[0], kind[1], 1.5, radius=0.06, dash=kind[2])
    cc = GREEN if kind is OUT else DGOLD
    shape_text(sh, [[(code, {"color": cc, "bold": True, "size": 12.5})], [(name, {"color": NAVY, "bold": True, "size": 12.5})]], 12.5, margin=0.05)


Y1, Y0, Y2 = X(430), X(209), X(656)
blk(X(80), Y1, "B1", "Acquisition &\nQuality Control")
blk(X(353), Y1, "B2", "AI Crack Analysis\n(fixture provider)")
blk(X(627), Y1, "B3 · GF", "Mask Review &\nValidation", CHK)
blk(X(900), Y1, "B4", "Measurement\n(px · twin mm)")
blk(X(1174), Y1, "B7", "Evidence-Grounded\nReport")
octagon(s, X(1447), X(458), X(82), "GC")
blk(X(1548), Y1, "OUTPUT 1", "Approved condition\nrecord", OUT, w=X(288))
blk(X(627), Y0, "B8", "2D Virtual\nRestoration", OPT)
octagon(s, X(914), X(237), X(82), "GR")
blk(X(1030), Y0, "OUTPUT 2", "Reviewed 2D\nHYPOTHESIS", OUT, w=X(288))
blk(X(353), Y2, "B5", "3D Documentation\nTwin")
blk(X(900), Y2, "B6", "3D Crack\nMapping")
blk(X(1174), Y2, "B9", "Exhibit Preparation\n(optional)", OPT)
octagon(s, X(1447), X(684), X(82), "GP")
blk(X(1548), Y2, "B10", "Offline Exhibit\n(screen simulation)", w=X(288))
ym, yb = Y1 + BH / 2, Y2 + BH / 2
for a, b_ in [(317, 353), (590, 627), (864, 900), (1137, 1174), (1411, 1447), (1529, 1548)]:
    line(s, [(X(a), ym), (X(b_), ym)], INK, 1.75)
for a, b_ in [(1137, 1174), (1411, 1447), (1529, 1548)]:
    line(s, [(X(a), yb), (X(b_), yb)], INK, 1.75)
yt = Y0 + BH / 2
for a, b_ in [(864, 914), (996, 1030)]:
    line(s, [(X(a), yt), (X(b_), yt)], INK, 1.75)
# B3 -> B8 (GF-validated mask)
line(s, [(X(745), Y1), (X(745), Y0 + BH)], ROSE, 1.75)
label(s, X(755), X(372), 2.0, "GF-validated mask (ADR-014)", 11, ROSE)
# B1 -> B5 parallel
line(s, [(X(198), Y1 + BH), (X(198), X(724)), (X(353), X(724))], INK, 1.75)
label(s, X(86), X(735), 1.3, "parallel branch", 11)
# B5 -> B6
line(s, [(X(590), X(752)), (X(900), X(752))], INK, 1.75)
label(s, X(598), X(712), 2.2, "validated twin + registration", 11)
# B3 -> B6 masks
line(s, [(X(745), Y1 + BH), (X(745), X(690)), (X(900), X(690))], INK, 1.75)
label(s, 4.1, 4.05, 1.0, "GF-validated\nmasks", 10.5, align="r", h=0.42)
# B6 -> B4 twin-surface (event)
line(s, [(X(972), Y2), (X(972), Y1 + BH)], INK, 1.75)
label(s, 5.3, 4.02, 1.4, "twin-surface mm\n(event)", 10.5, align="r", h=0.42)
# B6 -> B7 optional evidence refresh
line(s, [(7.75, Y2), (7.75, 4.4), (8.45, 4.4), (8.45, Y1 + BH)], INK, 1.5, dash=True)
label(s, 7.55, 3.97, 0.9, "crack layer\n(on request)", 10.5, h=0.4, align="r")
# OUTPUT1 -> B9 facts
line(s, [(X(1648), Y1 + BH), (X(1648), X(606)), (X(1296), X(606)), (X(1296), Y2)], GREEN, 1.75)
label(s, 9.2, 3.95, 1.6, "GC-approved facts", 10.5, GREEN)
# OUTPUT2 -> B9 optional
line(s, [(X(1318), yt), (X(1866), yt), (X(1866), X(634)), (X(1368), X(634)), (X(1368), Y2)], ROSE, 1.75, dash=True)
label(s, 9.3, 1.55, 3.6, "optional: GR-approved, labelled HYPOTHESIS", 10.5, ROSE)
text(s, X(80), X(808), 9.2, 0.3, [[("Legend  ", {"bold": True, "color": NAVY, "italic": False}),
     ("solid = required · dashed = optional or on request · octagon = human checkpoint · pink = optional · green = output", {})]], 11, GREY, italic=True)
chip(s, X(1548), X(804), X(288), X(42), "OUTPUT 3 (optional)", "green", 11)
rect(s, X(80), X(886), X(323), X(100), WHITE, NAVY, 1.25)
text(s, X(90), X(892), X(303), X(90), [[("Provider ports (ADR-008)", {"bold": True, "color": NAVY})], [("fixtures in M3 (ADR-013)", {"color": GREY})]],
     11.5, align="c", anchor="m")
line(s, [(X(403), X(957)), (X(453), X(957))], INK, 1.75)
for yy, t1, t2, fill in [(861, "X1  Governance, provenance & audit — ", "roles · server-side checks · separation of duties · hash-chained audit", NAVY),
                          (929, "X2  Storage & providers — ", "immutable originals · PostgreSQL + triggers · S3 object store · fixtures serve B2, B5, B6, B8", MIDNAVY)]:
    b_ = rect(s, X(453), X(yy), X(1388), X(57), fill, fill, 1, radius=0.12)
    shape_text(b_, [[(t1, {"bold": True, "color": GOLD}), (t2, {"color": WHITE})]], 12.5, align="l", margin=0.12)

# ---- container view
s = content(f"{S2} · Container view", "Modular monolith + asynchronous workers (C4 L2)",
            "Ten Docker Compose containers on one host (diagram simplified for the slide; full source docs/diagrams/c4_container.drawio). The Core "
            "API holds every business module (B1–B10, X1, X2) in one process and one transaction. Slow AI work runs in worker pools fed by Redis "
            "Streams through a transactional outbox; workers report back through an internal job API and never touch the database. The exhibit "
            "sits on its own network and only reads signed packages from a one-way volume. Browser traffic is HTTPS in the intended deployment (TLS "
            "prepared in Caddy); the local demonstration uses plain HTTP on localhost:8080 and :8090.")
box(s, 5.0, 1.35, 2.2, 0.5, "Staff user", "FT, CO, LC, MC, RE, ML, AD", fill=NAVY, ln=NAVY, tc=WHITE, ts=12, ss=10)
box(s, 10.45, 1.35, 2.2, 0.5, "Museum visitor", None, fill="6E6E6E", ln="6E6E6E", tc=WHITE, ts=12)
zone(s, 0.55, 2.0, 9.05, 4.95, "StatueTwin core  [Docker Compose, one host]", "2E6DB4")
zone(s, 9.85, 2.0, 2.95, 3.55, "Exhibit  [isolated network]", DGOLD)
box(s, 4.85, 2.4, 2.5, 0.75, "Web edge + SPA", "Caddy · React 19 · 404 for /internal", fill="2E6DB4", ln="2E6DB4", tc=WHITE)
box(s, 4.85, 3.65, 2.5, 0.95, "Core API", "modular monolith · FastAPI\nmodules B1–B10 · RBAC · SoD · audit", fill="2E6DB4", ln="2E6DB4", tc=WHITE)
zone(s, 0.75, 2.4, 3.05, 2.75, "Worker pools  [same image]", GREEN, LGREEN, 11)
for i, (n, d) in enumerate([("Analysis workers ×2", "QC · segmentation · restoration"), ("Twin worker", "scan import · crack mapping"),
                            ("Knowledge worker", "report draft · package build")]):
    box(s, 0.95, 2.78 + i * 0.77, 2.65, 0.66, n, d, fill=GREEN, ln=GREEN, tc=WHITE, ts=11.5, ss=10)
box(s, 0.95, 5.65, 2.65, 0.8, "Redis 7", "Streams + pub/sub", fill=PURPLE, ln=PURPLE, tc=WHITE)
can(s, 4.55, 5.5, 1.6, 1.05, "PostgreSQL 16", "records · audit", fill=ORANGE, ln=ORANGE, tc=WHITE)
can(s, 6.6, 5.5, 1.6, 1.05, "Object store", "SeaweedFS (S3)", fill=ORANGE, ln=ORANGE, tc=WHITE)
box(s, 10.05, 2.4, 2.55, 0.95, "Exhibit runtime", "verifies Ed25519 + hashes\npinned key · L0–L3", fill=GOLD, ln=DGOLD, tc=WHITE, ts=12)
can(s, 10.05, 4.05, 2.55, 1.05, "Transfer volume", "signed packages (read-only)", fill=GOLD, ln=DGOLD, tc=WHITE)
arrow(s, [(6.1, 1.85), (6.1, 2.4)])
label(s, 6.2, 2.03, 3.2, "HTTPS intended · demo: HTTP :8080", 11.5)
arrow(s, [(6.1, 3.15), (6.1, 3.65)])
label(s, 6.2, 3.25, 1.8, "REST /api/v1 · SSE")
arrow(s, [(3.8, 3.85), (4.85, 3.85)])
label(s, 3.82, 3.55, 1.1, "internal job API", 11.5)
arrow(s, [(4.85, 4.4), (4.4, 4.4), (4.4, 6.05), (3.6, 6.05)], "async")
label(s, 4.47, 4.75, 0.85, "outbox XADD\nPUBLISH", 11.5, PURPLE, h=0.42)
arrow(s, [(2.27, 5.15), (2.27, 5.65)], "async")
label(s, 2.35, 5.22, 1.4, "XREADGROUP", 11.5, PURPLE)
arrow(s, [(5.35, 4.6), (5.35, 5.5)])
label(s, 5.42, 4.9, 0.5, "SQL", 11.5)
arrow(s, [(7.0, 4.6), (7.0, 5.5)], "s3")
label(s, 7.07, 4.9, 0.7, "S3 API", 11.5, ORANGE)
arrow(s, [(0.85, 4.2), (0.65, 4.2), (0.65, 6.8), (8.45, 6.8), (8.45, 6.02), (8.2, 6.02)], "s3")
label(s, 3.9, 6.53, 2.3, "workers ↔ object store (S3 API)", 11.5, ORANGE)
arrow(s, [(7.35, 3.85), (9.7, 3.85), (9.7, 4.58), (10.05, 4.58)], "pkg")
label(s, 7.5, 3.55, 2.1, "writes signed package", 11.5, DGOLD)
arrow(s, [(11.33, 3.35), (11.33, 4.05)])
label(s, 11.4, 3.55, 1.3, "reads only", 11.5)
arrow(s, [(12.3, 1.85), (12.3, 2.4)])
rect(s, 9.85, 5.7, 2.95, 1.25, WHITE, BORDER, 1)
text(s, 9.95, 5.72, 2.8, 0.25, "Legend", 10.5, NAVY, bold=True)
for i, (k, lab) in enumerate([("sync", "request (HTTPS, REST, SQL)"), ("async", "async message / event"), ("s3", "object access (S3)"), ("pkg", "one-way signed package")]):
    arrow(s, [(9.97, 6.08 + i * 0.22), (10.35, 6.08 + i * 0.22)], k, 1.3)
    text(s, 10.42, 5.95 + i * 0.22, 2.35, 0.25, lab, 10, GREY)

# ---- component view
s = content(f"{S2} · Component view", "Core API components (C4 L3): ports and adapters",
            "Simplified from docs/diagrams/c4_component_core.drawio. Each domain module owns one responsibility of B1–B10 or X1/X2 and is reached "
            "only through its api.py. Modules depend on ports (interfaces); only the composition root wiring.py binds the adapters. Modules talk "
            "through the kernel event bus (mask_validated, mapping_completed, report_approved: ADR-020) instead of importing each other. These rules "
            "are checked automatically (slide 26).")
b = rect(s, 0.55, 1.4, 12.25, 0.5, MIDNAVY, MIDNAVY, 1, radius=0.12)
shape_text(b, [[("API layer  ", {"bold": True, "color": GOLD}), ("routers · problem+json errors · SSE  (main.py, modules/*/router.py)", {"color": WHITE})]], 12.5, align="l", margin=0.2)
zone(s, 0.55, 2.08, 12.25, 2.55, "Domain modules — each reached only through its api.py", "2E6DB4", "F3F6FB", 11.5)
MODS = [("Artifacts & Media", "B1"), ("Analysis Orchestration", "B2"), ("Review & GF", "B3"), ("Measurement", "B4"),
        ("Twin & Mapping", "B5–B6"), ("Reports & GC", "B7"), ("Restoration & GR", "B8"), ("Publication & GP", "B9–B10"),
        ("Jobs + Job Reaper", "async jobs"), ("Auth & Access", "X1 · RBAC, SoD"), ("Audit & Provenance", "X1 · hash chain"), ("Administration", "users · egress gate")]
for i, (n, c_) in enumerate(MODS):
    x = 0.75 + (i % 6) * 2.0
    y = 2.45 + (i // 6) * 1.05
    fill = SAND if n.endswith(("GF", "GC", "GR", "GP")) else LBLUE
    box(s, x, y, 1.85, 0.88, n, c_, fill=fill, ln=GOLD if fill == SAND else "8FA6C8", ts=11.5, ss=10.5)
box(s, 0.55, 4.95, 3.6, 0.8, "Kernel", "security · event bus · errors", fill=WHITE, ln=GREY, ts=12.5)
box(s, 4.45, 4.95, 4.2, 0.8, "Ports (interfaces)", "IObjectStore · IJobQueue · IEventBus · IInputRecognizer · ISigner",
    fill=WHITE, ln=NAVY, ts=12.5, ss=10)
box(s, 8.95, 4.95, 3.85, 0.8, "db.py", "SQLAlchemy models · integrity triggers", fill=WHITE, ln=GREY, ts=12.5)
box(s, 0.55, 6.05, 3.6, 0.7, "Composition root", "wiring.py", fill=NAVY, ln=NAVY, tc=WHITE, ts=12.5)
box(s, 4.45, 6.05, 4.2, 0.7, "Adapters", "s3_store · redis_bus · fixture_registry · signer", fill=BEIGE, ln=DGOLD, ts=12.5, ss=10)
arrow(s, [(6.65, 1.9), (6.65, 2.08)])
arrow(s, [(6.55, 4.63), (6.55, 4.95)])
label(s, 6.65, 4.62, 1.4, "use", 11.5)
arrow(s, [(2.35, 4.63), (2.35, 4.95)])
arrow(s, [(4.15, 6.4), (4.45, 6.4)])
label(s, 2.7, 5.8, 1.6, "only importer", 11.5)
arrow(s, [(6.55, 6.05), (6.55, 5.75)], "reply")
label(s, 6.65, 5.78, 1.2, "implements", 11.5)
rect(s, 8.95, 6.05, 3.85, 0.7, SAND, BORDER, 1)
text(s, 9.05, 6.07, 3.7, 0.66, "Rules checked in tests: modules use ports (R1) · no module imports another's router (R2) · only wiring imports adapters (R7)",
     10.5, INK, anchor="m")

# ---- patterns and tactics
s = content(f"{S2} · Patterns and tactics", "Patterns and tactics mapped to quality attributes",
            "M2 Section 2.4 (Tables 5 and 6), using the course tactic catalogue. Patterns shape the structure; tactics control one quality "
            "response each. QAS-7 has no catalogue category: it relies on pipe-and-filter with Bound Execution Times and Degradation (abstain).")
table(s, 0.55, 1.42, [3.2, 1.75, 1.15], [
    ["Pattern", "Quality", "QAS"],
    ["Modular monolith, enforced boundaries", "Modifiability", "QAS-4"],
    ["Strategy + registry (providers)", "Modifiability", "QAS-4, 6"],
    ["Ports and adapters", "Testability", "QAS-4, 6"],
    ["Competing consumers (Streams)", "Perf., avail.", "QAS-1, 2"],
    ["Publish-subscribe → SSE", "Perf. (perceived)", "QAS-1"],
    ["Checkpoint state machine", "Integrity", "QAS-3"],
    ["Reverse proxy as gateway", "Security", "QAS-3, 8"],
    ["Pipe-and-filter, cite-or-abstain", "Trust", "QAS-7"]], 0.52, size=12)
table(s, 6.8, 1.42, [1.75, 4.25], [
    ["Quality", "Tactics (course catalogue)"],
    ["Availability", "Heartbeat · Monitor/Timestamp · Sanity check · Retry (≤ 3) · Spare (restart) · Transactions · Degradation"],
    ["Performance", "Introduce Concurrency · Bound Queue Sizes · Bound Execution Times · Prioritise (stream per job family)"],
    ["Security", "Authenticate · Authorize · Limit Exposure · Separate Entities · Verify Integrity · Lock Account · Audit Trail"],
    ["Modifiability", "Encapsulate · Use an Intermediary · Restrict Dependencies · Runtime Registration · Defined Protocols"],
    ["Testability", "Localize State Storage · Limit Nondeterminism (SHA-256 pinned fixtures)"],
    ["Usability", "Undo · Task model (next allowed step) · Proactive feedback (SSE)"]], 0.72, size=11.5)

# ---- dynamic view 1
s = content(f"{S2} · Dynamic view 1", "Dynamic view: crack analysis with progress (QAS-1)",
            "Simplified from docs/diagrams/seq_analysis.drawio. The job row, its audit event and the outbox entry commit in one transaction; only "
            "then is the job published to Redis Streams. The browser follows progress over Server-Sent Events relayed by the Core API (first event "
            "under 1 s). A worker claims the job, sends heartbeats every 5 s, writes the mask to the object store and posts its result; the Core API "
            "sanity-checks it and the first result wins, so a late or stale attempt gets 409.")
XS = [1.35, 3.45, 5.55, 7.65, 9.75, 11.85]
participants(s, ["Web SPA", "Core API", "PostgreSQL", "Redis Streams", "Analysis worker", "Object store"], XS, 1.38, 6.45)
y = 2.25
D = 0.34
msg(s, XS[0], XS[1], y, "POST analysis job (Idempotency-Key)"); y += D
msg(s, XS[1], XS[2], y, "job + audit + outbox: one transaction"); y += D
msg(s, XS[1], XS[0], y, "202 + events URL (SSE)", "reply"); y += D
msg(s, XS[1], XS[3], y, "after commit: XADD", "async"); y += D
msg(s, XS[4], XS[3], y, "XREADGROUP", "async"); y += D
msg(s, XS[4], XS[1], y, "start (attempt n)"); y += D + 0.12
rect(s, 0.7, y - 0.3, 10.55, 0.98, None, PURPLE, 1, dash=True, radius=0.02)
text(s, 0.75, y - 0.29, 2.9, 0.26, "loop: every 5 s and each stage", 11.5, PURPLE, bold=True)
y += 0.12
msg(s, XS[4], XS[1], y, "heartbeat (stage, %)"); y += D
msg(s, XS[1], XS[0], y, "SSE progress (first ≤ 1 s)", "async"); y += D + 0.2
msg(s, XS[4], XS[5], y, "write mask (fixture)", "store"); y += D
msg(s, XS[4], XS[1], y, "POST result (attempt n)"); y += D
msg(s, XS[1], XS[2], y, "check → MaskVersion; COMPLETED"); y += D
msg(s, XS[1], XS[0], y, "SSE COMPLETED", "async")
legend(s, 0.55, 6.62, [("sync", "synchronous request"), ("reply", "reply"), ("async", "async message / event"), ("store", "object storage write")])

# ---- dynamic view 2
s = content(f"{S2} · Dynamic view 2", "Dynamic view: worker crash and recovery (QAS-2)",
            "Simplified from docs/diagrams/seq_recovery.drawio. Tactics T2–T5: heartbeat, Job Reaper (stale after 20 s, sweep every 10 s), bounded "
            "retry (max 3 attempts), first result wins, restart policy. Worst-case detection is 20 + 10 = 30 s, exactly the QAS-2 bound, which is "
            "why one of 20 measured trials exceeded it (30.06 s): sensitivity point SP2 in M4.")
XR = [1.3, 3.15, 5.05, 6.95, 8.85]
participants(s, ["Worker A", "Worker B", "Core API + Reaper", "Redis Streams", "Docker engine"], XR, 1.38, 6.45, w=1.65)
y = 2.15
msg(s, XR[0], XR[2], y, "heartbeat every 5 s"); y += 0.38
note_box(s, 0.55, y - 0.17, 1.7, 0.4, "SIGKILL: crash", 12); y += 0.39
msg(s, XR[4], XR[0], y, "restart policy restarts it (Spare)"); y += 0.39
self_msg(s, XR[2], y, "reaper every 10 s: heartbeat older than 20 s?"); y += 0.41
self_msg(s, XR[2], y, "attempt + 1 (max 3) · RETRYING · audit"); y += 0.58
msg(s, XR[2], XR[3], y, "XACK old · XADD new message", "async"); y += 0.38
msg(s, XR[1], XR[3], y, "XREADGROUP", "async"); y += 0.38
msg(s, XR[1], XR[2], y, "start (attempt 2) from checkpoint"); y += 0.38
msg(s, XR[1], XR[2], y, "result (attempt 2)"); y += 0.38
self_msg(s, XR[2], y, "COMPLETED — first result wins"); y += 0.39
note_box(s, 0.55, y - 0.12, 4.3, 0.4, "late result of attempt 1 → 409, ignored", 12)
rect(s, 9.95, 1.38, 2.85, 5.05, WHITE, BORDER, 1)
text(s, 10.12, 1.48, 2.6, 0.4, "Measured (QAS-2)", 17, NAVY, bold=True)
bullets(s, 10.12, 1.95, 2.6, 4.4, [
    [("Detection ", {"bold": True}), ("30.06 s: ", {}), ("not met", {"bold": True, "color": ROSE})],
    [("Recovery ", {"bold": True}), ("20/20, max 34.33 s: ", {}), ("met", {"bold": True, "color": GREEN})],
    [("No loss, ", {"bold": True}), ("0 duplicates", {})],
    [("Browse ", {"bold": True}), ("3,138/3,138", {})],
    [("Run ", {"bold": True}), ("11 Dec, 4 GB", {})]], 15, after=8)
legend(s, 0.55, 6.62, [("sync", "synchronous request"), ("async", "async message"), (("sw", SAND, GOLD), "note")])

# ---- deployment
s = content(f"{S2} · Deployment view", "Deployment view: one host, three networks",
            "Simplified from docs/diagrams/deployment.drawio. One Windows 11 laptop with Docker Desktop runs ten containers. backnet is declared "
            "internal: true, so PostgreSQL, Redis, the object store and every worker have no route to the internet (QAS-8 network test 20/20 "
            "blocked). The Core API is the only container on two networks, so for the Core API itself the audited data-policy gate is the egress "
            "control (SP4, RK6). The exhibit reads signed packages from a one-way volume. Endpoints: the local demonstration serves plain HTTP on "
            "localhost (web :8080, exhibit :8090); HTTPS with TLS in Caddy is the intended deployment and is prepared but not used on localhost.")
zone(s, 0.55, 1.4, 12.25, 5.3, "Host: Windows 11 laptop · Docker Desktop · docker compose up --build (10 containers)", NAVY, None, 12)
zone(s, 0.8, 1.85, 5.6, 1.2, "frontnet", "2E6DB4", "F3F6FB")
zone(s, 0.8, 3.25, 8.3, 2.55, "backnet  (internal: true)", GREEN, "F2F7F3")
zone(s, 9.35, 1.85, 3.2, 2.6, "exhibitnet  (isolated)", DGOLD, "FBF6EA")
box(s, 1.0, 2.2, 1.9, 0.7, "web", "Caddy + SPA · HTTP :8080", fill="2E6DB4", ln="2E6DB4", tc=WHITE)
box(s, 3.6, 2.45, 2.0, 1.05, "core-api", "frontnet + backnet", fill="2E6DB4", ln=NAVY, tc=WHITE, lw=2)
arrow(s, [(2.9, 2.55), (3.6, 2.85)])
for i, n in enumerate(["worker-analysis ×2", "worker-twin", "worker-knowledge"]):
    box(s, 1.0, 3.7 + i * 0.66, 2.2, 0.54, n, fill=GREEN, ln=GREEN, tc=WHITE, ts=12.5)
box(s, 3.5, 4.55, 1.5, 0.75, "redis", "Streams", fill=PURPLE, ln=PURPLE, tc=WHITE)
can(s, 5.25, 4.4, 1.6, 1.0, "postgres", "PostgreSQL 16", fill=ORANGE, ln=ORANGE, tc=WHITE)
can(s, 7.1, 4.4, 1.7, 1.0, "objectstore", "SeaweedFS S3", fill=ORANGE, ln=ORANGE, tc=WHITE)
box(s, 9.6, 2.25, 2.7, 0.85, "exhibit", "HTTP :8090 · verifies signature", fill=GOLD, ln=DGOLD, tc=WHITE)
can(s, 9.6, 4.75, 2.7, 0.95, "exhibit_transfer", "one-way volume", fill=GOLD, ln=DGOLD, tc=WHITE)
arrow(s, [(5.6, 3.0), (9.2, 3.0), (9.2, 5.2), (9.6, 5.2)], "pkg")
label(s, 6.4, 2.72, 2.6, "signed package (write)", 11.5, DGOLD)
arrow(s, [(10.95, 4.75), (10.95, 3.1)])
label(s, 11.02, 3.7, 1.2, "read only", 11.5)
arrow(s, [(4.6, 3.5), (4.6, 4.55)])
arrow(s, [(5.4, 3.5), (5.9, 4.4)])
arrow(s, [(5.6, 3.35), (7.9, 4.4)], "s3")
arrow(s, [(3.2, 3.97), (3.6, 3.3)])
text(s, 0.8, 5.95, 11.8, 0.6, [[("Volumes  ", {"bold": True, "color": NAVY}), ("pgdata · redisdata · s3data · keys · ./demo_assets (read-only bind) · "
     "exhibit_transfer (one-way) · exhibit_state (pinned key, last good package)", {})]], 12, INK)
legend(s, 0.55, 6.74, [("sync", "request"), ("s3", "S3 API"), ("pkg", "one-way package"), (("sw", "F2F7F3", GREEN, True), "Docker network")])

# ---- data view
s = content(f"{S2} · Data view", "Data view: immutable evidence, append-only decisions",
            "Simplified from docs/diagrams/data_view.drawio (PostgreSQL, as built). Originals are immutable and hashed; a mask version or report "
            "version is frozen once decided; approval records and audit events are append-only — enforced by database triggers (ADR-016). Files "
            "live in the S3 object store and are referenced by key and SHA-256. A restoration candidate stores the GF-validated mask version it "
            "was built from (ADR-014); a visitor pack may reference a GR-approved candidate.")
E = {}


def ent(key, x, y, name, sub, fill, ln):
    E[key] = (x, y)
    box(s, x, y, 2.2, 0.78, name, sub, fill=fill, ln=ln, ts=12.5, ss=11)


EV, GOV, TW, PUB = (LBLUE, "8FA6C8"), (LORANGE, ORANGE), (LGREEN, GREEN), (SAND, GOLD)
ent("art", 0.55, 1.5, "Artifact", "catalog facts", *EV)
ent("ses", 0.55, 2.75, "InspectionSession", "catalog confirmed", *EV)
ent("cap", 0.55, 4.0, "Capture", "original · SHA-256 · immutable", *EV)
ent("mask", 3.4, 4.0, "MaskVersion", "proposed → validated · frozen", *EV)
ent("meas", 3.4, 5.35, "Measurement", "px NOT CALIBRATED", *EV)
ent("rep", 3.4, 1.5, "ReportVersion", "cited · frozen after GC", *GOV)
ent("appr", 6.25, 2.75, "ApprovalRecord", "GF · GC · GR · GP · append-only", *GOV)
ent("rest", 6.25, 4.0, "RestorationCandidate", "source mask · HYPOTHESIS", *GOV)
ent("twin", 9.1, 1.5, "Twin (versions)", "validated · never modified", *TW)
ent("map", 9.1, 2.75, "Mapping + crack layer", "Complete · Partial · Failed", *TW)
ent("tsm", 9.1, 4.0, "TwinSurfaceMeasurement", "mm ± u · SIMULATED", *TW)
ent("pack", 6.25, 5.35, "VisitorPack → Package", "Ed25519 · file hashes", *PUB)
box(s, 9.1, 5.35, 3.7, 0.78, "AuditEvent · User · Job", "hash-chained · append-only", fill="EEEEEE", ln=GREY, ts=12.5, ss=11)


def rel(a, b, pts, lab=None, lx=None, ly=None):
    line(s, pts, GREY, 1.3, arrow=True)
    if lab:
        label(s, lx, ly, 0.6, lab, 11.5, GREY, italic=False)


rel("art", "ses", [(1.65, 2.28), (1.65, 2.75)], "1..*", 1.72, 2.37)
rel("ses", "cap", [(1.65, 3.53), (1.65, 4.0)], "1..*", 1.72, 3.62)
rel("cap", "mask", [(2.75, 4.39), (3.4, 4.39)], "1..*", 2.8, 4.1)
rel("mask", "meas", [(4.5, 4.78), (4.5, 5.35)])
rel("ses", "rep", [(2.75, 3.14), (3.0, 3.14), (3.0, 1.89), (3.4, 1.89)])
rel("mask", "rest", [(5.6, 4.39), (6.25, 4.39)], "GF", 5.75, 4.1)
line(s, [(7.35, 3.53), (7.35, 4.0)], ORANGE, 1.3, dash=True, arrow=False)
line(s, [(5.6, 1.89), (7.35, 1.89), (7.35, 2.75)], ORANGE, 1.3, dash=True, arrow=False)
line(s, [(5.6, 4.15), (5.95, 4.15), (5.95, 3.14), (6.25, 3.14)], ORANGE, 1.3, dash=True, arrow=False)
rel("twin", "map", [(10.2, 2.28), (10.2, 2.75)])
rel("map", "tsm", [(10.2, 3.53), (10.2, 4.0)])
line(s, [(7.35, 4.78), (7.35, 5.35)], GREY, 1.3, dash=True)
label(s, 7.42, 4.88, 1.3, "optional", 11.5, GREY)
legend(s, 0.55, 6.55, [(("sw", LBLUE, "8FA6C8"), "inspection evidence"), (("sw", LORANGE, ORANGE), "governed decision"),
                       (("sw", LGREEN, GREEN), "3D twin"), (("sw", SAND, GOLD), "publication")])
text(s, 8.5, 6.55, 4.3, 0.3, "dashed orange = approval decides that version", 11.5, ORANGE, italic=True)

# ---- interfaces + errors
s = content(f"{S2} · Interfaces", "Interface specifications and error handling",
            "M2 Section 4. Public API under /api/v1 (OpenAPI 3.1 generated by FastAPI); internal API only for workers with a service token and "
            "answered 404 at the edge; versioned JSON job messages on Redis Streams; progress as SSE; the exhibit package as a signed manifest. "
            "Every error is RFC 9457 problem+json with a stable code; refused decisions are audited.")
for i, (t, items) in enumerate([
        ("Public REST  /api/v1", ["JWT bearer; OpenAPI 3.1", "artifacts, sessions, captures, masks, reports, twins, restorations, visitor packs"]),
        ("Internal job API  /internal", ["worker service token; 404 at the edge", "start · heartbeat · progress · result; first result wins"]),
        ("Asynchronous contracts", ["job message: type, input keys + SHA-256, idempotency key, attempt", "progress events as SSE",
                                    "exhibit package: manifest + Ed25519 signature"])]):
    x = 0.55
    y = 1.42 + i * 1.72
    rect(s, x, y, 5.5, 1.6, WHITE, BORDER, 1)
    text(s, x + 0.2, y + 0.1, 5.1, 0.35, t, 14.5, NAVY, bold=True)
    bullets(s, x + 0.2, y + 0.5, 5.25, 1.1, items, 12, after=2)
table(s, 6.3, 1.42, [0.8, 3.55, 2.15], [
    ["Status", "Code", "Client behaviour"],
    ["401", "unauthenticated", "sign in again (audited)"],
    ["403", "forbidden_role\nseparation_of_duties · egress_blocked", "explain; no retry (audited)"],
    ["409", "gf_missing · frozen · stale_attempt · empty_mask", "reload the latest version"],
    ["413 / 415", "too_large · unsupported_media (content sniffed)", "fix the file"],
    ["422", "validation_error · unsupported_input", "show the message"],
    ["429", "locked (5 failed sign-ins)", "wait"],
    ["503", "worker_unavailable (queue full)", "retry after Retry-After"]], 0.6, size=11.5)
text(s, 6.3, 6.5, 6.5, 0.35, "Format: application/problem+json {type, status, code, title}", 11.5, GREY, italic=True)

# ---- ADRs
s = content(f"{S2} · Architecture decisions", "ADR-001 to ADR-009: alternatives and consequences",
            "M2 Section 5 (Nygard template). Each ADR lists context, alternatives with pros and cons, decision, rationale and consequences in the "
            "document; the slide gives the main rejected alternative and the most important consequence. Details: 001 microservices would need "
            "sagas across checkpoint, version freeze and audit; 002 Django is heavier and weaker for async and SSE, the team builds auth itself; "
            "003 synchronous model calls time out and cannot recover; 004 later amended by ADR-011 (SeaweedFS) and ADR-012 (no pgvector); 005 "
            "superuser risk R9; 006 deferred by ADR-012; 007 implemented by ADR-017; 008 implemented with fixtures by ADR-013; 009 amended by "
            "ADR-019 (CPU laptop). ADR-001 and ADR-002 are Accepted (team, 20 Nov 2026); ADR-003 to ADR-009 remain Proposed.")
table(s, 0.55, 1.4, [0.9, 3.25, 3.35, 3.35, 1.4], [
    ["ADR", "Decision", "Rejected — why", "Consequence", "Status"],
    ["001", "Modular monolith + workers", "Microservices: sagas", "+ one transaction", ("Accepted", "green")],
    ["002", "FastAPI Core API", "Django: weak async/SSE", "+ OpenAPI · − own auth", ("Accepted", "green")],
    ["003", "Redis Streams + progress", "Sync call: no recovery", "+ instant reply", ("Proposed", "gold")],
    ["004", "PostgreSQL + S3 store", "Separate vector DB", "+ one backup", ("Proposed", "gold")],
    ["005", "State machine + hash chain", "Event sourcing: hard to test", "+ tamper-evident", ("Proposed", "gold")],
    ["006", "Cite-or-abstain, local LLM", "Hosted LLM: BC-2", "+ QAS-7 · deferred", ("Proposed", "gold")],
    ["007", "One-way signed package", "Kiosk calls Core API", "+ no path to core", ("Proposed", "gold")],
    ["008", "Provider registry", "Hard-coded models", "+ model = adapter", ("Proposed", "gold")],
    ["009", "Compose on own host", "Cloud: cost, data rights", "− single host", ("Proposed", "gold")]],
      0.5, size=15, head_size=15, gap=0.06, aligns=["c", "l", "l", "l", "c"])

# ---- RTM
s = content(f"{S2} · Traceability", "Requirements Traceability Matrix",
            "M2 Section 6 (Table 28), updated with the M3 verification. Elements in full: QAS-1 Web App, Job Orchestrator, Redis Streams, "
            "analysis workers, SSE; QAS-2 workers, Job Reaper, restart policy, transactions; QAS-3 Auth, checkpoint modules, Audit, DB triggers; "
            "QAS-4 provider ports, adapters; QAS-5 mask editor and versions; QAS-6 Evaluation Runner (not built, TD-1); QAS-7 knowledge worker and "
            "citation verifier; QAS-8 Caddy, internal network, egress gate. Numbers: repeated runs of 11 Dec 2026 (4 GB Docker engine) except "
            "QAS-8 (10–11 Dec, 1.9 GB). QAS-5 traces to the usability ranking (rank 7), not to an ASR.")
table(s, 0.55, 1.4, [1.9, 1.15, 3.0, 2.6, 1.45, 2.15], [
    ["Scenario", "ASR", "Key elements", "Tactics", "ADRs", "M3 result"],
    ["QAS-1 Perf.", "ASR-4", "Queue, workers, SSE", "Concurrency", "001, 003", ("p95 not met", "rose")],
    ["QAS-2 Avail.", "ASR-4", "Workers, Job Reaper", "Heartbeat, retry", "001, 003", ("Detect not met", "rose")],
    ["QAS-3 Security", "ASR-2", "Auth, Audit, triggers", "Authorize, SoD", "005, 010", ("Met", "green")],
    ["QAS-4 Modif.", "ASR-1", "Ports, adapters", "Encapsulate", "008, 013", ("Not measured", "gold")],
    ["QAS-5 Usab.", "—", "Mask editor", "Undo", "005", ("Not measured", "gold")],
    ["QAS-6 Test.", "ASR-5", "Eval. runner (none)", "Pinned inputs", "008", ("Not measured", "gold")],
    ["QAS-7 Trust", "ASR-3", "Verifier, Reports", "Abstain", "006, 012", ("Not measured", "gold")],
    ["QAS-8 Data", "ASR-6", "Network, egress gate", "Limit exposure", "009, 017", ("Met", "green")]],
      0.56, size=15, head_size=15, gap=0.06)

# ---- security, risks, open issues
s = content(f"{S2} · Security, risks, open issues", "Security, risks and open issues at design time",
            "M2 Sections 2.4 and 7. Security controls answer the main threats; MFA was planned but is technical debt (TD-4). The risk register "
            "has 19 risks; the largest concern evidence rather than software. Shown: the high-priority and still-open ones with their status "
            "after M3.")
table(s, 0.55, 1.4, [2.3, 3.6], [
    ["Threat", "Control"],
    ["Unauthorised approval", "Deny-by-default RBAC; SoD at GF, GC, GR, GP"],
    ["Credential attack", "Argon2, JWT, lockout after 5 failures"],
    ["Record tampering", "Frozen versions + DB triggers; SHA-256 originals"],
    ["Hidden history change", "Append-only hash-chained audit + verifier"],
    ["Data leaving the host", "Internal network; one audited egress gate"],
    ["Tampered exhibit content", "Ed25519 package; pinned key; last good package"]], 0.66, size=11.5)
table(s, 6.7, 1.4, [0.75, 3.15, 0.75, 1.45], [
    ["ID", "Risk / open issue", "P/I", "After M3"],
    ["R1", "Crack models weak on Egyptian stone", "H/H", ("Open", "rose")],
    ["R6", "GPU capacity too low for QAS-1", "M/H", ("Open, raised", "rose")],
    ["R10", "Defects in team-built auth", "M/H", ("Reduced", "gold")],
    ["R12", "Loss of the single demo host", "M/M", ("Open", "rose")],
    ["R18", "No conservator advisor (OC-1)", "H/H", ("Open", "rose")],
    ["OI-1", "Exhibit engine (hardware)", "—", ("Partly", "gold")],
    ["OI-2", "GPU model and memory", "—", ("Open", "rose")],
    ["OI-5", "External speech service allowed?", "—", ("Open", "rose")]], 0.5, size=11.5, aligns=["l", "l", "c", "c"])

# ================================================================= M3
s = content(f"{S3} · Prototype", "The architectural prototype: one command, ten containers",
            "Commands as in the repository README (Run it, Tests). Requirements: Docker 24+ with Compose v2, about 4 GB RAM for Docker, ports 8080 "
            "and 8090 free. From empty volumes all ten containers report healthy 24 s after docker compose up -d with images already built "
            "(M3 Section 12). The local demonstration uses plain HTTP on localhost: web app http://localhost:8080, exhibit http://localhost:8090; "
            "TLS is prepared in Caddy for a real deployment but not used on localhost (M2 Table 6). The API port 8000 is bound to 127.0.0.1 only. "
            "Linux/macOS: activate with . .venv/bin/activate and run (cd backend && lint-imports --config ../.importlinter). The e2e run comes "
            "before the integration tests because they use its records. Stop with docker compose down (add -v only to delete all data).")
text(s, 0.55, 1.4, 6.0, 0.4, "Run it", 17, NAVY, bold=True)
code_block(s, 0.55, 1.82, 6.0, 1.62, ["git clone https://github.com/youssefmohamedabdelhamid/",
                                       "          The-Pharaohs-Twinverse.git",
                                       "cd The-Pharaohs-Twinverse",
                                       "cp .env.example .env      # optional",
                                       "docker compose up --build"], 13)
text(s, 6.8, 1.4, 6.0, 0.4, "Test it  (PowerShell, from the repository root)", 17, NAVY, bold=True)
code_block(s, 6.8, 1.82, 6.0, 3.0, ["python -m venv .venv; .\\.venv\\Scripts\\Activate.ps1",
                                     "pip install -r tests/requirements.txt",
                                     "python -m pytest tests/unit tests/architecture -q",
                                     "cd backend; lint-imports --config ..\\.importlinter; cd ..",
                                     "docker compose up -d --build",
                                     "python tests/e2e/run_demo_workflow.py",
                                     "python -m pytest tests/integration -q"], 12.5)
for i, (v, l_) in enumerate([("10", "containers, health-checked"), ("24 s", "to all healthy (built images)")]):
    x = 0.55 + i * 3.05
    rect(s, x, 3.6, 2.95, 1.22, WHITE, BORDER, 1)
    text(s, x + 0.15, 3.66, 2.7, 0.55, v, 26, GOLD, bold=True, font="Cambria", anchor="m")
    text(s, x + 0.15, 4.25, 2.7, 0.5, l_, 14, INK)
rect(s, 0.55, 5.0, 12.25, 1.7, LBLUE, "A9BBD6", 1)
text(s, 0.75, 5.08, 11.8, 0.4, "Endpoints in the local demonstration", 16, NAVY, bold=True)
bullets(s, 0.75, 5.5, 5.9, 1.2, [[("Web app ", {"bold": True}), ("http://localhost:8080", {"font": "Consolas"})],
                                  [("Exhibit ", {"bold": True}), ("http://localhost:8090", {"font": "Consolas"})]], 15, after=4)
bullets(s, 6.75, 5.5, 5.95, 1.2, [[("Local demo: plain HTTP ", {"bold": True}), ("on localhost", {})],
                                   [("Intended deployment: HTTPS ", {"bold": True}), ("(TLS prepared in Caddy)", {})]], 15, after=4)

s = content(f"{S3} · Use cases", "Must use cases implemented end to end",
            "M3 Section 4. Six Must stories run through the UI and the API (more than the three the course requires). The Could and Won't paths "
            "(3D twin UC-8, restoration UC-9, exhibit UC-10) also run end to end, backed by labelled fixtures. Screenshots are from the running "
            "prototype (12 Dec 2026). e2e: 238/238 checks over six demo cases plus unsupported inputs.")
table(s, 0.55, 1.4, [1.05, 1.25, 4.2], [
    ["UC", "FR (Must)", "What runs"],
    ["UC-1", "FR-01", "Upload with provenance; content sniffing, SHA-256, QC job (B1)"],
    ["UC-2", "FR-02", "Catalog confirmation per inspection session"],
    ["UC-3", "FR-03", "Analysis job via outbox and queue; SSE progress (B2)"],
    ["UC-4", "FR-04", "Mask editor; new version; GF by an independent reviewer (B3)"],
    ["UC-6", "FR-07–09", "Cited report draft; PDF; GC by a lead conservator, not the author (B7)"],
    ["UC-7", "FR-10", "Users and roles; hash-chained audit with verification"]], 0.68, size=12)
picture(s, crop(SC / "08_mask_editor_brush_eraser.png", "uc_a.png", (0.18, 0.04, 1.0, 0.48)), 7.2, 1.4, 5.6, 2.45, frame=BORDER)
text(s, 7.2, 3.88, 5.6, 0.3, "UC-4 mask editor: each save is a new immutable version", 11, NAVY, bold=True, align="c")
picture(s, crop(SC / "15_condition_report_gc_approved.png", "uc_b.png", (0.18, 0.2, 1.0, 0.56)), 7.2, 4.25, 5.6, 2.1, frame=BORDER)
text(s, 7.2, 6.37, 5.6, 0.3, "UC-6 condition report approved at GC (cited, versioned)", 11, NAVY, bold=True, align="c")

s = content(f"{S3} · Tactics and communication", "Tactics implemented and communication mechanisms",
            "M3 Sections 3 and 5. Thirteen tactics T1–T13 with the code location and the evidence that verifies each (unit, integration, e2e, QAS). "
            "Communication: REST through Caddy, SSE for progress, a transactional outbox into Redis Streams, an internal REST API for workers, S3 "
            "for files and a one-way signed package for the exhibit.")
table(s, 0.55, 1.4, [0.8, 3.75, 1.55], [
    ["#", "Tactic", "Verified by"],
    ["T1", "Concurrency; queue, competing consumers, outbox", "QAS-1, 2"],
    ["T2", "Heartbeat 5 s + Job Reaper (20 s / 10 s)", "QAS-2"],
    ["T3–T4", "Bounded retry; first result wins; idempotency", "QAS-2, integr."],
    ["T5", "Restart policy + health checks", "QAS-2"],
    ["T6–T8", "Authenticate; authorize; separation of duties", "QAS-3, unit"],
    ["T9–T10", "DB-enforced immutability; hash-chained audit", "integr., e2e"],
    ["T11", "Limit exposure: internal net, edge, egress gate", "QAS-8"],
    ["T12", "Provider ports with fixture adapters", "conformance"],
    ["T13", "Signed package, key pinning, L0–L3", "unit, e2e"]], 0.5, size=11.5)
table(s, 6.85, 1.4, [2.0, 2.15, 1.95], [
    ["From → to", "Mechanism", "Why"],
    ["Browser → core-api", "REST/JSON via Caddy", "/internal → 404 at edge"],
    ["core-api → browser", "Server-Sent Events", "progress ≤ 1 s"],
    ["core-api → workers", "outbox → Redis Streams", "enqueue only on commit"],
    ["workers → core-api", "internal REST + token", "workers never touch DB"],
    ["workers ↔ store", "S3 API", "images stay out of queue"],
    ["core-api → exhibit", "signed package, one-way volume", "no network path"]], 0.62, size=11.5)

s = content(f"{S3} · Architecture-to-code mapping", "Architecture-to-code mapping",
            "M3 Section 7.1. Every element of the M2 views maps to a container and a package (paths under backend/statuetwin/ unless stated). "
            "Further detail: API layer = main.py, modules/*/router.py, kernel/errors.py; measurement uses the shared/ imaging library; the Job Reaper "
            "and outbox live in modules/jobs/; DB triggers are created in db.py. Data stores: PostgreSQL 16 (pgvector deferred, ADR-012), Redis 7 "
            "Streams + pub/sub with AOF, SeaweedFS S3 gateway (ADR-011).")
table(s, 0.55, 1.4, [3.6, 2.25, 6.4], [
    ["Architecture element", "Container", "Package / module"],
    ["Web App + reverse proxy", "web", "frontend/src/ · deploy/Caddyfile"],
    ["API layer, Auth, Audit (X1)", "core-api", "main.py · modules/auth/, audit/"],
    ["Artifacts, Measurement (B1, B4)", "core-api", "modules/artifacts/, measurement/"],
    ["Analysis + jobs (B2)", "core-api", "modules/analysis/, jobs/"],
    ["Checkpoints GF · GC · GR · GP", "core-api", "modules/review/, reports/, restoration/, publication/"],
    ["Twin & Mapping (B5–B6)", "core-api, worker-twin", "modules/twin/"],
    ["Ports, adapters, wiring", "core-api", "ports/ · adapters/ · wiring.py"],
    ["Workers + providers", "worker-*", "workers/statuetwin_workers/"],
    ["Exhibit", "exhibit", "exhibit/server.py · frontend/src/exhibit/"]],
      0.52, size=15, head_size=15, gap=0.06)

s = content(f"{S3} · Conformance", "Conformance, erosion prevention and test results",
            "M3 Sections 7.2 and 9. Two real violations were found while building: kernel/security.py imported db (kernel → infrastructure), and the "
            "first AST resolver mis-prefixed module names so the rules passed vacuously — hence the planted-violation test. Results: re-run 12 Dec "
            "2026 on Windows 11 + Docker Desktop.")
for i, (t, b_) in enumerate([("import-linter", "layers main → modules → wiring → ports → kernel; modules never import adapters, boto3, redis"),
                             ("AST conformance tests", "rules R1–R8 + module shape + a planted-violation test"),
                             ("Runtime boundaries", "separate containers, internal network, worker token, edge 404"),
                             ("Database triggers", "immutability holds even if application code regresses")]):
    card(s, 0.55, 1.4 + i * 1.25, 5.9, 1.15, t, b_, num=i + 1, title_size=14, body_size=12)
for i, (v, t, b_) in enumerate([("2 / 2", "import-linter contracts", "kept, 0 broken"), ("10 / 10", "architecture tests", "R1–R8 + planted violation"),
                                ("31 / 31", "unit tests", "providers, imaging, RBAC, package"), ("8 / 8", "integration tests", "real stack boundaries"),
                                ("238 / 238", "end-to-end checks", "6 cases + unsupported inputs"), ("2", "real violations fixed", "found by the checks")]):
    x = 6.7 + (i % 2) * 3.08
    y = 1.4 + (i // 2) * 1.68
    rect(s, x, y, 2.95, 1.55, WHITE, BORDER, 1)
    text(s, x + 0.18, y + 0.08, 2.7, 0.62, v, 28, GOLD, bold=True, font="Cambria")
    text(s, x + 0.18, y + 0.72, 2.7, 0.35, t, 13, NAVY, bold=True)
    text(s, x + 0.18, y + 1.08, 2.7, 0.4, b_, 11.5, INK)

s = content(f"{S3} · Design changes", "Design changes since Milestone 2 and new ADRs",
            "M3 Section 8 and Appendix A. Original M2 design on the left, the prototype on the right. All eleven new ADRs (ADR-010 to ADR-020) are "
            "Proposed and await team approval; supersessions are recorded in the ADR index instead of editing old records. Not on the slide: C11 "
            "only field technicians upload (OI-9); C12 evidence refresh is explicit; C16 twin-surface mm with uncertainty from a SIMULATED scale "
            "(TD-11). C13–C14 were not built: two API replicas (TD-6) and MFA (TD-4) remain technical debt.")
table(s, 0.55, 1.4, [0.9, 3.85, 5.1, 2.4], [
    ["#", "Milestone 2 design", "Milestone 3 prototype", "Record"],
    ["C1", "Gates G1–G3", "Checkpoints GF, GC, GR, GP + SoD", "ADR-010"],
    ["C2", "MinIO object store", "SeaweedFS S3 gateway", "ADR-011"],
    ["C3", "pgvector + local LLM", "Template drafter + verifier", "ADR-012"],
    ["C4", "Real analysis models", "Fixtures (filename + SHA-256)", "ADR-013"],
    ["C5", "Restoration mask (open)", "GF-validated mask only", "ADR-014"],
    ["C6", "Auth: built-in or IdP", "Built-in Argon2 + JWT", "ADR-015"],
    ["C7", "Alembic migrations", "create_all + triggers", "ADR-016"],
    ["C8", "Exhibit / hologram", "Isolated screen simulation", "ADR-017"],
    ["C9", "Mapping on request", "Readiness-triggered", "ADR-018"],
    ["C10", "GPU workstation", "CPU laptop, simulated latency", "ADR-019"],
    ["C15", "—", "Order-independent events", "ADR-020"]], 0.36, size=14, head_size=14.5, gap=0.04)
chip(s, 0.55, 6.62, 12.25, 0.38, "ADR-010 to ADR-020: all Proposed  ·  C13–C14 not built (two replicas, MFA) → TD-6, TD-4", "gold", 13)

s = content(f"{S3} · Quality evidence", "Quality attribute experiments: results",
            "M3 Section 6 and 6.6. Test host: Windows 11 laptop, 20 logical CPUs, 16 GB RAM, Docker Desktop, CPU only; inference latency is "
            "simulated (ADR-019), so performance numbers describe queueing and overhead, not model speed. Two Docker engine memory settings: 1.9 GB "
            "(10–11 Dec) and 4 GB (11 Dec). The reported QAS-1 (2 workers), QAS-2 and QAS-3 results are the repeated 4 GB runs after the workflow "
            "corrections; QAS-8 is the 1.9 GB run and was not repeated because the gate, networks and Compose file did not change. Details: "
            "QAS-1 long requests 18/18 applicable; QAS-2 no loss 20/20 versions, 0 duplicates, browse 3,138/3,138; QAS-3 40×403 and 10×401, chain "
            "valid over 1,609 events; QAS-8 gate max 0.122 s plus 20/20 network attempts failed. The optional restoration input of 12 Dec was "
            "verified by tests; the experiments were not repeated after it. Thresholds were never relaxed; failed and out-of-memory runs are kept "
            "in experiments/*/results/.")
table(s, 0.55, 1.4, [3.15, 2.2, 3.0, 2.35, 1.55], [
    ["Scenario · measure", "Threshold", "Result", "Run · Docker", "Verdict"],
    ["QAS-1 p95 (2 workers)", "≤ 8 s", "21.21 s", "11 Dec · 4 GB", ("Not met", "rose")],
    ["QAS-1 first progress", "≤ 1 s", "max 0.14 s", "11 Dec · 4 GB", ("Met", "green")],
    ["QAS-1 long requests", "≥ 95 % ≤ 60 s", "18/18", "11 Dec · 4 GB", ("Met", "green")],
    ["QAS-2 detection", "≤ 30 s", "19/20; 30.06 s", "11 Dec · 4 GB", ("Not met", "rose")],
    ["QAS-2 recovery", "≥ 95 % ≤ 60 s", "20/20; 34.33 s", "11 Dec · 4 GB", ("Met", "green")],
    ["QAS-2 no loss · browse", "0 lost · ≥ 99 %", "0 lost · 100 %", "11 Dec · 4 GB", ("Met", "green")],
    ["QAS-3 unauthorised", "50/50 ≤ 1 s", "50/50; 0.104 s", "11 Dec · 4 GB", ("Met", "green")],
    ["QAS-8 egress", "20/20 ≤ 1 s", "20/20; 0.122 s", "10–11 Dec · 1.9 GB", ("Met", "green")],
    ["QAS-4 to QAS-7", "M1 measures", "not measured", "—", ("Open", "gold")]], 0.5, size=15, head_size=15, gap=0.06,
      aligns=["l", "c", "l", "c", "c"])

s = content(f"{S3} · Interpretation", "What the experiments mean for the architecture",
            "Left chart: QAS-1 result p95 by analysis worker count — 2 workers 21.21 s (11 Dec, 4 GB), 5 workers 9.35 s (10–11 Dec, 1.9 GB), "
            "10 workers 4.50 s (11 Dec, 4 GB). The 10-worker configuration met the 8 s target in the tested 4 GB Docker environment; two "
            "10-worker attempts on the 1.9 GB engine ran out of memory (object store and one Core API process killed) and are kept but not used as "
            "results. This shows memory matters on one host; it does not establish 4 GB as a general minimum. Queue wait was about 17 s with 2 "
            "workers against a simulated 4 s service time. Right chart: 20 crash-injection trials, detection (grey) and recovery (navy) against "
            "the 30 s and 60 s thresholds. Proposal TD-5: stale threshold 15 s with a 5 s reaper sweep gives a theoretical worst-case detection "
            "bound of 15 + 5 = 20 s. It is a proposal only; it was not implemented or measured.")
picture(s, EX / "qas1_sensitivity_workers.png", 0.55, 1.4, 6.0, 3.3, frame=BORDER)
picture(s, EX / "qas2_detection_recovery.png", 6.8, 1.4, 6.0, 3.3, frame=BORDER)
bullets(s, 0.55, 4.88, 6.0, 1.9, [
    [("Queueing, not the API: ", {"bold": True}), ("~17 s wait with 2 workers", {})],
    [("SP1 worker count: ", {"bold": True}), ("10 workers met 8 s in the tested 4 GB setup", {})],
    [("Browse stays fast: ", {"bold": True}), ("no analysis in the API", {})]], 15, after=5)
bullets(s, 6.8, 4.88, 6.0, 1.9, [
    [("Worst case = bound: ", {"bold": True}), ("20 s + 10 s sweep = 30 s", {})],
    [("Recovery holds: ", {"bold": True}), ("20/20, 0 duplicates", {})],
    [("Proposal TD-5: ", {"bold": True}), ("15 s + 5 s = 20 s bound; not implemented or measured", {})]], 15, after=5)

s = content(f"{S3} · Demonstration", "Live demonstration plan (8 minutes)",
            "Accounts: password StatueTwin-Demo-2026. Fallback: screenshots in docs/screenshots/ and the e2e run output if the stack is not "
            "available. Point out at each step which block and checkpoint runs, and that AI, 3D and restoration outputs are labelled fixtures.")
DEMO = [("ft.demo uploads 2.png → QC verdict; 6.png → unusable", "B1"),
        ("co.demo requests analysis → SSE progress → AI proposal; edits the mask", "B2"),
        ("co2.demo validates at GF; co.demo's own GF attempt is refused (SoD)", "B3 · GF"),
        ("Measurements (px, NOT CALIBRATED) → lc.demo drafts the report; lc2.demo approves", "B4 · B7 · GC"),
        ("Twin import → mapping Complete; case 5 Failed (2.31 px > τ 1.0)", "B5 · B6"),
        ("Restoration HYPOTHESIS → GR; mc.demo adds it to the pack; mc2.demo approves", "B8 · B9 · GP"),
        ("Exhibit :8090 answers, refuses, Arabic; admin verifies the audit chain", "B10 · X1")]
for i, (t, b_) in enumerate(DEMO):
    y = 1.42 + i * 0.72
    rect(s, 0.55, y, 12.25, 0.62, WHITE, BORDER, 1)
    cc = rect(s, 0.72, y + 0.08, 0.46, 0.46, NAVY, GOLD, 1.25, shape=MSO_SHAPE.OVAL)
    shape_text(cc, str(i + 1), 14, GOLD, bold=True, font="Cambria", margin=0)
    text(s, 1.4, y + 0.1, 9.0, 0.42, t, 14, INK, anchor="m")
    chip(s, 10.6, y + 0.12, 2.0, 0.38, b_, "gold", 11.5)

# ================================================================= M4
s = content(f"{S4} · Lightweight ATAM", "Lightweight ATAM and the prioritised utility tree",
            "M4 Sections 1 and 3. Lightweight because the stakeholders were represented by the five team members in their roles; external "
            "conservators and curators did not take part, so priorities are the team's proposal. Steps: business drivers (M1 goals, BC-1..4, "
            "ASR-1..6), architecture as built, approaches (T1–T13), utility tree, analysis of the six top scenarios, results (SP, TO, risks, "
            "non-risks, debt), one evolution scenario. Unlike a paper evaluation, several scenarios were measured on the running prototype. "
            "Not starred: S2 audit tamper found by verifier (H,M); S5 tampered package keeps last good (M,L); S7 4096² upload QC ≤ 60 s (M,M); "
            "S9 swap store or queue (M,L); S10 ≥ 95 % abstain (H,H, not measurable without the retrieval pipeline, TD-3); S12 usability (H,M); "
            "S13 repeatable evaluation (M,M); S14 one-command deployment (M,L). ★ = analysed on the next two slides.")
for i, (t, b_) in enumerate([("Drivers", "M1 goals, ASRs"), ("Architecture", "as built"), ("Approaches", "tactics T1–T13"),
                             ("Utility tree", "14 scenarios"), ("Analysis", "top six ★"), ("Results", "SP, TO, risks, debt"),
                             ("Evolution", "one scenario")]):
    y = 1.42 + i * 0.75
    cc = rect(s, 0.55, y + 0.06, 0.5, 0.5, NAVY, GOLD, 1.25, shape=MSO_SHAPE.OVAL)
    shape_text(cc, str(i + 1), 14, GOLD, bold=True, font="Cambria", margin=0)
    text(s, 1.15, y - 0.02, 2.75, 0.35, t, 15, NAVY, bold=True)
    text(s, 1.15, y + 0.31, 2.75, 0.33, b_, 13, INK)
table(s, 4.0, 1.4, [1.05, 2.25, 4.4, 1.1], [
    ["", "Attribute", "Top scenarios ★", "(I, D)"],
    ["★ S1", "Security", "50 unauthorised approvals blocked", "H, M"],
    ["★ S3", "Data protection", "20 egress attempts blocked", "H, M"],
    ["★ S4", "Availability", "Crash: detect ≤ 30 s, recover ≤ 60 s", "H, M"],
    ["★ S6", "Performance", "10 users: p95 ≤ 8 s, progress ≤ 1 s", "H, H"],
    ["★ S8", "Modifiability", "Swap the model ≤ 2 person-days", "H, M"],
    ["★ S11", "Trust", "Unknown photo gets no fixture results", "H, L"]], 0.56, size=15, head_size=15, gap=0.06,
      aligns=["l", "l", "l", "c"])
chip(s, 4.0, 5.68, 8.8, 0.95, "Also in the tree (not analysed): S2 audit tamper · S5 tampered package · S7 large upload · S9 swap store · "
     "S10 abstention · S12 usability · S13 repeatable evaluation · S14 one-command deployment", "grey", 13)

def scen(x, w, sid, title, rows):
    rect(s, x, 1.4, w, 5.35, WHITE, BORDER, 1)
    b_ = rect(s, x, 1.4, w, 0.62, NAVY, NAVY, 1, radius=0.12)
    shape_text(b_, [[(sid + "  ", {"color": GOLD, "bold": True, "font": "Cambria", "size": 19}), (title, {"color": WHITE, "bold": True})]], 15, margin=0.12)
    yy = 2.12
    for k, v in rows:
        text(s, x + 0.15, yy, w - 0.3, 0.27, k, 12.5, DGOLD, bold=True)
        text(s, x + 0.15, yy + 0.27, w - 0.3, 0.85, v, 14, INK, line=1.0)
        yy += 0.27 + 0.25 * (1 + len(v) // 38) + 0.2


s = content(f"{S4} · Scenario analysis (1/2)", "Scenario analysis: security, data protection, availability",
            "M4 Sections 4.1–4.3. S1: Argon2 + JWT + lockout, deny-by-default RBAC, SoD at GF, GC, GR, GP, append-only approvals and audit enforced "
            "by triggers; 50/50 rejected (40×403, 10×401), max 0.104 s, chain valid over 1,609 events. S3: backnet internal: true, the data-policy "
            "gate is the only outbound path, the edge hides /internal; gate 20/20 blocked and logged (max 0.122 s), 20/20 direct worker connections "
            "failed, allowed controls passed. S4: heartbeat 5 s, Job Reaper stale 20 s / sweep 10 s, retry ≤ 3, first result wins, idempotency "
            "keys, restart policy; detection is not met as measured (30.06 s, one of 20 trials) because the design worst case equals the bound. "
            "Further non-risk: NR4 originals are immutable.")
scen(0.55, 3.95, "S1", "Unauthorised approvals", [
    ("Approaches", "RBAC, SoD at four checkpoints, DB-enforced audit"),
    ("Evidence", "50/50 rejected and logged ≤ 0.104 s — met"),
    ("Sensitivity · trade-off", "SP3 audit in transaction · TO2 SoD needs two people"),
    ("Risks · non-risk", "RK4 shared secret · RK5 no MFA · NR1 DB-enforced")])
scen(4.7, 3.95, "S3", "Restricted-data egress", [
    ("Approaches", "Internal network; one audited egress gate"),
    ("Evidence", "Gate 20/20, network 20/20 blocked — met"),
    ("Sensitivity · trade-off", "SP4 Core API on two networks · TO3 isolation vs. cost"),
    ("Risk · non-risk", "RK6 Core API egress in code · NR2 workers cannot leak")])
scen(8.85, 3.95, "S4", "Worker crash", [
    ("Approaches", "Heartbeat, reaper 20 s / 10 s, retry, restart"),
    ("Evidence", "Recovery 20/20 met · detection 30.06 s not met"),
    ("Sensitivity · trade-off", "SP2 worst case = 30 s · TO1 speed vs. false retries"),
    ("Risks · non-risk", "RK2 no margin · RK3 one replica · NR3 no duplicates")])

s = content(f"{S4} · Scenario analysis (2/2)", "Scenario analysis: performance, modifiability, honesty",
            "M4 Sections 4.4–4.6. S6: asynchronous jobs, queue, worker pool, SSE progress and transactional outbox; progress max 0.14 s and long "
            "requests 18/18 met; p95 21.21 s with the designed 2 workers not met (9.35 s with 5, 4.50 s with 10 in the tested setups); TO5 async "
            "vs. a longer result path. S8: provider interfaces (ICrackSegmenter …), PROVIDER_* settings, composition root, import rules; supported "
            "only structurally (conformance 10/10, contracts 2/2) — no timed change exercise, so QAS-4 is not evidenced. S11: input recognition "
            "needs filename and SHA-256; unknown input raises a non-retryable UnsupportedInput; every fixture is labelled; unit tests cover renamed, "
            "altered and unknown files; e2e 238/238 includes disguised files; case 5 fails mapping at 2.31 px > τ 1.0.")
scen(0.55, 3.95, "S6", "Latency under load", [
    ("Approaches", "Async jobs, queue, worker pool, SSE"),
    ("Evidence", "Progress met · p95 21.21 s (2 workers) not met"),
    ("Sensitivity · trade-off", "SP1 worker count · TO4 workers vs. memory"),
    ("Risks · non-risk", "RK1 GPU time unknown · RK9 memory · NR5 browse")])
scen(4.7, 3.95, "S8", "Swap the analysis model", [
    ("Approaches", "Provider ports, settings, composition root"),
    ("Evidence", "Structural only (10/10, 2/2) — not timed"),
    ("Sensitivity", "SP5 the shared mask contract"),
    ("Risk · non-risk", "RK7 real models change runtime · NR6 isolated")])
scen(8.85, 3.95, "S11", "Honest outputs", [
    ("Approaches", "Fixture lookup by filename + SHA-256; labels"),
    ("Evidence", "Unit tests; e2e 238/238 incl. disguised files"),
    ("Sensitivity", "SP6 mapping tolerance τ = 1.0 px"),
    ("Risk · non-risk", "RK10 SIMULATED mm misread · NR7 no false results")])

s = content(f"{S4} · Sensitivity and trade-offs", "Sensitivity points and trade-off points",
            "M4 Sections 5 and 6. A sensitivity point is a parameter whose value drives a quality response; a trade-off point affects two or "
            "more attributes in opposite directions. SP1 and SP2 were measured directly.")
text(s, 0.55, 1.42, 6.0, 0.4, "Sensitivity points", 16, NAVY, bold=True)
text(s, 6.8, 1.42, 6.0, 0.4, "Trade-off points", 16, NAVY, bold=True)
SP = [("SP1 Worker pool size", "p95 21.21 → 9.35 → 4.50 s (2 → 5 → 10)"), ("SP2 Stale threshold + sweep", "worst case 20 + 10 = 30 s"),
      ("SP3 Audit in decision txn", "logged ≤ 0.104 s; slows every approval if slow"), ("SP4 Core API network placement", "gate is its only egress control"),
      ("SP5 Mask contract", "used by measurement, GF, mapping, restoration"), ("SP6 Mapping tolerance τ", "case 5 fails 2.31 px; case 4 partial 0.92 px")]
TO = [("TO1 Stale threshold", "fast detection vs. false retries"), ("TO2 Separation of duties", "integrity vs. usability, staffing"),
      ("TO3 Isolated back end", "data protection vs. performance, cost"), ("TO4 Workers on one host", "latency vs. memory (RK9)"),
      ("TO5 Asynchronous jobs", "responsiveness vs. complexity"), ("TO6 Monolith vs. services", "transactional integrity vs. scaling")]
for col, items in ((0.55, SP), (6.8, TO)):
    for i, (a, b_) in enumerate(items):
        y = 1.9 + i * 0.78
        rect(s, col, y, 6.0, 0.68, WHITE, BORDER, 1)
        text(s, col + 0.18, y + 0.06, 5.7, 0.3, a, 13, NAVY, bold=True)
        text(s, col + 0.18, y + 0.35, 5.7, 0.3, b_, 12, INK)

s = content(f"{S4} · Risks", "Risks, non-risks and risk themes",
            "M4 Section 7. Risk IDs continue the M2 register (RK1 = R20 … RK10 = R29). RK9 came from the out-of-memory runs; RK10 from TD-11. "
            "Full mitigations: RK1 measure on a GPU and size workers from SP1; RK2 stale 15 s + sweep 5 s then re-run QAS-2; RK3 second replica, "
            "backups, restore drill; RK4 asymmetric keys or OIDC; RK5 TOTP for GC, GR, GP and admin; RK6 dedicated egress worker; RK7 spike one real "
            "provider early; RK8 move subscribers to the outbox if they grow; RK9 mem_limit and host sizing; RK10 SIMULATED label, new version + GC. "
            "Non-risks NR1–NR7 are shown with their scenarios on slides 32–33: DB-enforced approval integrity, workers have no route out, no "
            "duplicate corruption, immutable originals, browse unaffected, model code isolated, unknown photos refused.")
table(s, 0.55, 1.4, [1.0, 5.4, 1.1, 4.75], [
    ["ID", "Risk", "L / I", "Mitigation"],
    ["RK1", "p95 missed; GPU time unknown", "H / H", "Measure on GPU (SP1)"],
    ["RK2", "Detection has no margin", "H / M", "Tune and re-run QAS-2"],
    ["RK3", "One Core API replica, one host", "M / H", "Replica, backups"],
    ["RK4", "Shared HS256 secret", "L / H", "Asymmetric keys / OIDC"],
    ["RK5", "No MFA for approvers", "M / H", "TOTP for approvers"],
    ["RK6", "Core API egress only in code", "L / H", "Egress worker"],
    ["RK7", "Real models change runtime", "H / M", "Early provider spike"],
    ["RK8", "Subscribers in publisher txn", "L / M", "Outbox if they grow"],
    ["RK9", "No memory limits (OOM seen)", "M / H", "Limits, host sizing"],
    ["RK10", "SIMULATED mm read as real", "M / M", "Label; new version + GC"]], 0.4, size=15, head_size=15, gap=0.04,
      aligns=["l", "l", "c", "l"])
chip(s, 0.55, 6.6, 12.25, 0.4, "Themes: (1) single-host capacity  ·  (2) identity hardening  ·  (3) unproven AI integration", "gold", 14)

s = content(f"{S4} · Technical debt", "Prioritised technical debt and what we change next",
            "M4 Section 8, in priority order. The cheapest fixes are tactic parameters and container limits (TD-5, TD-10: about one person-day "
            "together); the largest are real model integration (TD-1), the retrieval pipeline (TD-3) and identity hardening (TD-4). Details: TD-1 "
            "real segmentation adapter on a GPU plus a timed QAS-4 exercise; TD-3 local embeddings, pgvector and the verifier, so QAS-7 can be "
            "measured; TD-5 stale 15 s / sweep 5 s (theoretical 20 s bound, not yet implemented); TD-8 pin images by digest, SBOM; TD-9 port the "
            "QAS-1 script to k6. TD-11 is resolved for the prototype with a SIMULATED fixture scale; a metric twin needs a calibrated scan.")
table(s, 0.55, 1.4, [1.1, 5.0, 4.7, 1.45], [
    ["ID", "Debt", "Next step", "p-d"],
    ["TD-1", "Fixture providers", "Real GPU adapter", "5–8"],
    ["TD-2", "No schema migrations", "Alembic baseline", "2"],
    ["TD-3", "No retrieval / LLM pipeline", "Embeddings + verifier", "6–10"],
    ["TD-4", "Shared secret, no MFA", "OIDC or TOTP", "3–4"],
    ["TD-5", "Detection margin (SP2)", "Tune, re-run QAS-2", "0.5"],
    ["TD-6", "One replica, no backups", "Replica, pg_dump", "2–3"],
    ["TD-7", "Measurements in pixels", "Calibration target", "3"],
    ["TD-8", "Images pinned by tag", "Pin by digest", "0.5"],
    ["TD-9", "Python load script", "Port to k6", "1"],
    ["TD-10", "No memory limits", "Limits, sizing", "0.5"],
    ["TD-11", ("Twin mm: resolved (SIMULATED)", "green"), "Calibrated scan", "3"]], 0.4, size=15, head_size=15, gap=0.05,
      aligns=["l", "l", "l", "c"])

s = content(f"{S4} · Evolution", "Evolution: five partner museums and the real model",
            "M4 Section 9. Scenario E1: five partner museums share the platform, concurrent conservators grow tenfold from 10 to 100, and the trained "
            "segmentation model replaces the fixture. What does not change: module boundaries, ports, the outbox/queue pattern, the audit chain and "
            "the checkpoint state machine — the benefit of TO6. A second GPU host needs a private inter-host network with TLS, and QAS-8 must be "
            "re-run across hosts. Effort detail: real provider + GPU worker image 6; multi-tenant data, migrations, tests 5; OIDC per museum 4; "
            "Core API replicas + PgBouncer 2; second host (Swarm/k3s, private TLS) 5; re-run QAS-1/2/3/8 + tenant test 4; docs, ADRs, contingency 4. "
            "The estimate is the team's judgement, not a measured value.")
b = rect(s, 0.55, 1.4, 12.25, 0.72, NAVY, NAVY, 1, radius=0.15)
shape_text(b, [[("Scenario E1  ", {"bold": True, "color": GOLD}), ("10 → 100 concurrent conservators across five museums, "
               "and the real segmentation model replaces the fixture", {"color": WHITE})]], 16, align="l", margin=0.25)
table(s, 0.55, 2.3, [2.85, 1.35, 3.25], [
    ["Element", "Impact", "Change"],
    ["Analysis workers", ("High", "rose"), "Scale (SP1); GPU host"],
    ["Segmentation provider", ("Medium", "gold"), "New adapter"],
    ["Core API", ("Medium", "gold"), "2–3 replicas"],
    ["PostgreSQL / Auth", ("Medium", "gold"), "Tenants, OIDC"],
    ["Network", ("Medium", "gold"), "Private TLS link"],
    ["Checkpoints, exhibit", ("Low", "green"), "Unchanged"]], 0.5, size=15, head_size=15, gap=0.06, aligns=["l", "c", "l"])
table(s, 8.25, 2.3, [3.3, 1.25], [
    ["Work", "p-d"],
    ["Real provider, GPU", "6"],
    ["Multi-tenant data", "5"],
    ["Identity per museum", "4"],
    ["Replicas, 2nd host", "7"],
    ["Re-run QAS tests", "4"],
    ["Docs, contingency", "4"],
    [("Total", "blue"), ("≈ 30", "blue")]], 0.44, size=15, head_size=15, gap=0.06, aligns=["l", "c"])
chip(s, 0.55, 6.35, 12.25, 0.46, "Unchanged: modules, ports, outbox + queue, audit chain, checkpoints (TO6)  ·  estimate = team judgement",
     "green", 14)

# ================================================================= closing
s = base(dark=True)
text(s, 0.7, 0.45, 8, 0.35, "CONCLUSIONS AND LIMITATIONS", 13, GOLD, bold=True, spacing=200)
text(s, 0.7, 0.85, 9.0, 0.8, "Architecture that keeps evidence trustworthy", 28, WHITE, bold=True, font="Cambria")
text(s, 0.7, 1.85, 4.2, 0.35, "What the evidence shows", 15, "E8D9B5", bold=True)
bullets(s, 0.7, 2.25, 4.2, 3.2, ["Security and data protection met with measured evidence (QAS-3, QAS-8)",
                                 "Every injected worker crash recovered without data loss",
                                 "Structure resists erosion: automated rules, 2 violations caught",
                                 "Main weakness: capacity and timing on one host (QAS-1 p95, QAS-2 detection)"], 13, "E8E2D2", after=6)
text(s, 5.1, 1.85, 4.2, 0.35, "Limitations stated openly", 15, "E8D9B5", bold=True)
bullets(s, 5.1, 2.25, 4.2, 3.2, ["All AI outputs (masks, restoration, 3D twin, twin scale) are labelled fixtures; no trained model",
                                 "QAS-4 to QAS-7 not measured; experiments not repeated after 12 Dec",
                                 "Measurements in pixels (NOT CALIBRATED); twin mm SIMULATED",
                                 "One Core API replica, no MFA, no memory limits",
                                 "ADR-003 to ADR-020 remain Proposed until the team approves them"], 13, "E8E2D2", after=6)
picture(s, crop(R / "demo_assets/B03_Validated_Masks/previews/2.png", "close.png", (0.05, 0.03, 0.95, 0.97)), 9.75, 0.55, 3.0, 4.6, frame=GOLD)
text(s, 9.75, 5.2, 3.0, 0.5, "Case 2 after review: crack mask validated at GF (prototype fixture).", 10, "C9D1DE", italic=True, align="c")
text(s, 0.7, 5.6, 8.6, 0.8, "Thank you — questions?", 34, GOLD, bold=True, font="Cambria")
text(s, 0.7, 6.5, 9, 0.4, "StatueTwin · CSE4203 Principles of Software Architecture · Team The Pharaohs · December 2026", 12, "C9D1DE")
s.notes_slide.notes_text_frame.text = (
    "Close (30 s). AI proposes; trained people validate and approve; evidence stays separate from hypothesis; only approved content "
    "reaches the public. Restate the two unmet measures and the cheapest fixes (TD-5, TD-10), then take questions.")

out = H / "The Pharaohs_StatueTwin.pptx"
prs.save(out)
print("saved", out, len(prs.slides), "slides")
