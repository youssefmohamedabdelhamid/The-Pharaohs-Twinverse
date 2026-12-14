#!/usr/bin/env python3
"""Prepare the StatueTwin prototype demonstration fixtures (demo_assets/).

Every output written here is a PROTOTYPE FIXTURE. None of it was produced by the
StatueTwin AI models (they are not integrated; checkpoints are unavailable).

  B01  input photographs: public-domain (CC0) photographs from The Metropolitan
       Museum of Art Open Access API, normalized to a 1600-px long side.
  B02  "AI" masks: rendered from hand-traced polylines (annotation_sources.json),
       snapped to dark pixels near each line with classical thresholding.
  B03  validated masks: prepared reviewer outcome from the same traced lines.
  B04  measurements: computed by statuetwin_imaging.measure from the B03 mask.
  B05  3D: a 2.5D relief proxy displaced from the photograph's luminance inside
       a GrabCut silhouette. It is NOT a photogrammetric reconstruction.
  B06  crack layer: the B03 mask projected onto the same relief proxy as a
       separate node; outcomes are scripted (complete/empty/partial/failed).
  B07  report previews and evidence: catalog facts copied from the Met record.
  B08  restoration candidates: classical OpenCV Telea inpainting inside the B3
       GF-validated mask, composited so pixels outside the mask are byte-identical.
       No candidate is prepared when the validated mask is empty.
  B09  bilingual visitor pack and espeak-ng narration (synthetic voice).
  B10  hologram-style previews (screen simulation) and approved answer banks.

Usage:  python tools/fixtures/prepare_demo_assets.py [--download] [--cases 2 ...] [--narration-only]

--cases regenerates only the listed cases and merges them into the existing manifest,
so the other cases keep their files and SHA-256 values byte for byte.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import shutil
import subprocess
import sys
import textwrap
import urllib.request
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "shared"))
from statuetwin_imaging import measure, qc  # noqa: E402
from statuetwin_imaging.masks import composite_inside_mask, outside_mask_changes  # noqa: E402

DA = ROOT / "demo_assets"
SRC = DA / "_sources"
CACHE = ROOT / ".cache" / "met_originals"
ANN = json.loads((Path(__file__).parent / "annotation_sources.json").read_text(encoding="utf-8"))["cases"]
FIXTURE_VERSION = "fixtures@2026-12-10"
LABEL = "PROTOTYPE FIXTURE - simulated model output, not produced by a StatueTwin AI model"

FONT_DIRS = ["/usr/share/fonts/truetype/dejavu", "/usr/share/fonts/dejavu"]
try:  # same DejaVu fonts on Windows/macOS: matplotlib ships them
    import matplotlib as _mpl
    FONT_DIRS.append(str(Path(_mpl.get_data_path()) / "fonts" / "ttf"))
except ImportError:  # pragma: no cover
    pass


def font(size: int, bold: bool = False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    for d in FONT_DIRS:
        p = Path(d) / name
        if p.exists():
            return ImageFont.truetype(str(p), size)
    return ImageFont.load_default()


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def met(case: str) -> dict:
    oid = ANN[case]["met_object_id"]
    return json.loads((SRC / f"met_{oid}.json").read_text(encoding="utf-8"))


def out(*parts: str) -> Path:
    p = DA.joinpath(*parts)
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def banner(im: Image.Image, text: str, color=(122, 31, 61)) -> Image.Image:
    im = im.convert("RGB").copy()
    d = ImageDraw.Draw(im)
    f = font(max(14, im.width // 60), True)
    tw = d.textlength(text, font=f)
    h = int(f.size * 1.7)
    d.rectangle([0, 0, min(im.width, tw + 24), h], fill=color)
    d.text((12, int(f.size * 0.3)), text, fill="white", font=f)
    return im


def footer(im: Image.Image, text: str) -> Image.Image:
    im = im.convert("RGB").copy()
    d = ImageDraw.Draw(im)
    f = font(max(11, im.width // 95))
    lines = textwrap.wrap(text, width=int(im.width / (f.size * 0.55)))
    h = int(len(lines) * f.size * 1.35 + 10)
    d.rectangle([0, im.height - h, im.width, im.height], fill=(253, 246, 227))
    y = im.height - h + 5
    for ln in lines:
        d.text((8, y), ln, fill=(90, 60, 10), font=f)
        y += int(f.size * 1.35)
    return im


# ---------------------------------------------------------------- B01 inputs
def prepare_inputs(download: bool, cases) -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    for case, a in ANN.items():
        if case not in cases:
            continue
        m = met(case)
        raw = CACHE / f"{a['met_object_id']}.jpg"
        if not raw.exists():
            if not download:
                raise SystemExit(f"Missing {raw}; run with --download")
            print("downloading", m["primaryImage"])
            urllib.request.urlretrieve(m["primaryImage"], raw)
        im = Image.open(raw).convert("RGB")
        if a["expected_qc"] == "unusable":
            im.thumbnail((520, 520), Image.LANCZOS)
            im = im.filter(ImageFilter.GaussianBlur(4))
        else:
            im.thumbnail((1600, 1600), Image.LANCZOS)
        im.save(out("B01_Input", f"{case}.png"), optimize=True)


# ---------------------------------------------------------------- B02/B03 masks
def render_lines(size, lines, width) -> np.ndarray:
    m = Image.new("L", size, 0)
    d = ImageDraw.Draw(m)
    for ln in lines:
        d.line([tuple(p) for p in ln], fill=255, width=width, joint="curve")
        for p in (ln[0], ln[-1]):
            r = width // 2
            d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=255)
    return np.asarray(m) > 0


def snap_mask(img: np.ndarray, lines) -> np.ndarray:
    """Hand-traced line -> crack-like mask that follows nearby dark pixels."""
    h, w = img.shape[:2]
    if not lines:
        return np.zeros((h, w), np.uint8)
    gray = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY).astype(np.float32)
    local = cv2.GaussianBlur(gray, (0, 0), 6)
    dark = gray < (local - 10)
    core = render_lines((w, h), lines, 3)
    band = render_lines((w, h), lines, 7)
    m = (core | (band & dark)).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    n, lab = cv2.connectedComponents(m, connectivity=8)
    keep = np.isin(lab, np.unique(lab[core & (lab > 0)]))
    return keep.astype(np.uint8)


def overlay(img: np.ndarray, mask: np.ndarray, color=(230, 40, 40), alpha=0.85) -> Image.Image:
    o = img.copy().astype(np.float32)
    m = mask > 0
    o[m] = o[m] * (1 - alpha) + np.array(color) * alpha
    return Image.fromarray(o.astype(np.uint8))


def confidence_map(img: np.ndarray, mask: np.ndarray, seed: int) -> tuple[np.ndarray, Image.Image]:
    rng = np.random.default_rng(seed)
    soft = cv2.GaussianBlur(mask.astype(np.float32), (0, 0), 3)
    soft = soft / max(soft.max(), 1e-6)
    noise = cv2.GaussianBlur(rng.random(mask.shape).astype(np.float32), (0, 0), 25)
    conf = np.clip(0.55 + 0.4 * soft + 0.15 * (noise - noise.mean()), 0, 1) * (soft > 0.05)
    cm = cv2.applyColorMap((conf * 255).astype(np.uint8), cv2.COLORMAP_INFERNO)[:, :, ::-1]
    base = (img.astype(np.float32) * 0.45).astype(np.uint8)
    vis = np.where((conf > 0)[..., None], cm, base)
    return conf, Image.fromarray(vis.astype(np.uint8))


# ---------------------------------------------------------------- 3D proxy
def silhouette(img: np.ndarray) -> np.ndarray:
    h, w = img.shape[:2]
    s = 400 / max(h, w)
    small = cv2.resize(img, (int(w * s), int(h * s)), interpolation=cv2.INTER_AREA)
    mask = np.zeros(small.shape[:2], np.uint8)
    rect = (int(small.shape[1] * 0.04), int(small.shape[0] * 0.02),
            int(small.shape[1] * 0.92), int(small.shape[0] * 0.96))
    bgd, fgd = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
    cv2.grabCut(cv2.cvtColor(small, cv2.COLOR_RGB2BGR), mask, rect, bgd, fgd, 6, cv2.GC_INIT_WITH_RECT)
    fg = ((mask == 1) | (mask == 3)).astype(np.uint8)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(fg)
    if n > 1:
        fg = (lab == 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))).astype(np.uint8)
    fg = cv2.morphologyEx(fg, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    return cv2.resize(fg, (w, h), interpolation=cv2.INTER_NEAREST)


def relief_mesh(img: np.ndarray, sil: np.ndarray, grid: int = 150):
    """Return vertices, faces, uvs and the (row, col) sample grid of a 2.5D relief."""
    h, w = img.shape[:2]
    gx = grid if w >= h else max(20, int(grid * w / h))
    gy = grid if h >= w else max(20, int(grid * h / w))
    xs = np.linspace(0, w - 1, gx)
    ys = np.linspace(0, h - 1, gy)
    gray = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY).astype(np.float32) / 255.0
    dist = cv2.distanceTransform(sil.astype(np.uint8), cv2.DIST_L2, 5)
    dist = dist / max(dist.max(), 1)
    height = 0.18 * np.sqrt(dist) + 0.04 * cv2.GaussianBlur(gray, (0, 0), 4)
    scale = 2.0 / max(w, h)
    verts, uvs, idx = [], [], -np.ones((gy, gx), int)
    for j, y in enumerate(ys):
        for i, x in enumerate(xs):
            yi, xi = int(round(y)), int(round(x))
            if sil[yi, xi]:
                idx[j, i] = len(verts)
                verts.append(((x - w / 2) * scale, (h / 2 - y) * scale, float(height[yi, xi])))
                uvs.append((x / (w - 1), y / (h - 1)))
    faces = []
    for j in range(gy - 1):
        for i in range(gx - 1):
            a, b, c, d = idx[j, i], idx[j, i + 1], idx[j + 1, i], idx[j + 1, i + 1]
            if min(a, b, c, d) >= 0:
                faces += [(a, c, b), (b, c, d)]
    return np.array(verts, np.float32), np.array(faces, np.int64), np.array(uvs, np.float32), (xs, ys, idx)


def export_glb(path: Path, img: np.ndarray, verts, faces, uvs, crack_faces=None) -> None:
    import trimesh
    from trimesh.visual import TextureVisuals
    from trimesh.visual.material import PBRMaterial

    tex = Image.fromarray(img)
    tex.thumbnail((1024, 1024))
    mat = PBRMaterial(baseColorTexture=tex, metallicFactor=0.0, roughnessFactor=0.9, name="actual_state_texture")
    body = trimesh.Trimesh(vertices=verts, faces=faces, process=False,
                           visual=TextureVisuals(uv=uvs, material=mat))
    scene = trimesh.Scene()
    scene.add_geometry(body, node_name="actual_state_twin", geom_name="actual_state_twin")
    if crack_faces is not None and len(crack_faces):
        cf = faces[crack_faces]
        used = np.unique(cf)
        remap = -np.ones(len(verts), int)
        remap[used] = np.arange(len(used))
        cv_ = verts[used].copy()
        cv_[:, 2] += 0.004  # separate node floating just above the surface; twin geometry untouched
        layer = trimesh.Trimesh(vertices=cv_, faces=remap[cf], process=False)
        layer.visual.face_colors = np.tile([0, 229, 255, 255], (len(cf), 1))
        scene.add_geometry(layer, node_name="crack_layer", geom_name="crack_layer")
    path.parent.mkdir(parents=True, exist_ok=True)
    scene.export(str(path), file_type="glb")


def render_preview(img, verts, faces, uvs, crack_faces, title, path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection

    tex = np.asarray(Image.fromarray(img).resize((256, 256)))
    fig = plt.figure(figsize=(6, 7.5), dpi=110, facecolor="#0b1220")
    ax = fig.add_subplot(111, projection="3d", facecolor="#0b1220")
    tri = verts[faces]
    uv = uvs[faces].mean(axis=1)
    cols = tex[(uv[:, 1] * 255).astype(int), (uv[:, 0] * 255).astype(int)] / 255.0
    nrm = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    nrm /= np.linalg.norm(nrm, axis=1, keepdims=True) + 1e-9
    shade = np.clip(0.35 + 0.65 * np.abs(nrm @ np.array([0.4, 0.3, 0.86])), 0, 1)
    fc = np.clip(cols * shade[:, None], 0, 1)
    if crack_faces is not None and len(crack_faces):
        fc[crack_faces] = [0.0, 0.9, 1.0]
    ax.add_collection3d(Poly3DCollection(tri[:, :, [0, 2, 1]], facecolors=fc, linewidths=0))
    x, z, y = verts[:, 0], verts[:, 2], verts[:, 1]
    ax.set_xlim(x.min(), x.max()); ax.set_ylim(z.min() - 0.3, z.max() + 0.3); ax.set_zlim(y.min(), y.max())
    ax.set_box_aspect((np.ptp(x), np.ptp(z) + 0.6, np.ptp(y)), zoom=1.25)
    fig.subplots_adjust(0, 0, 1, 1)
    ax.view_init(elev=8, azim=-62)
    ax.set_axis_off()
    fig.text(0.02, 0.97, title, color="white", fontsize=9, va="top", wrap=True)
    fig.savefig(path, facecolor=fig.get_facecolor())
    plt.close(fig)


# ---------------------------------------------------------------- text helpers
def restoration_fixture(case: str, img: np.ndarray, val: np.ndarray) -> bool:
    """Write the B8 candidate and preview for one case; False when the validated mask is empty."""
    for sub in ("candidates", "previews"):
        out("B08_2D_Restoration", sub, f"{case}.png").unlink(missing_ok=True)
    if not val.any():
        return False
    h, w = val.shape
    filled = cv2.inpaint(cv2.cvtColor(img, cv2.COLOR_RGB2BGR), val * 255, 5, cv2.INPAINT_TELEA)
    filled = cv2.cvtColor(filled, cv2.COLOR_BGR2RGB)
    cand = composite_inside_mask(img, filled, val)
    assert outside_mask_changes(img, cand, val) == 0
    Image.fromarray(cand).save(out("B08_2D_Restoration", "candidates", f"{case}.png"))
    side = Image.new("RGB", (w * 2 + 20, h), (15, 27, 45))
    side.paste(Image.fromarray(img), (0, 0))
    side.paste(banner(Image.fromarray(cand), "HYPOTHESIS - display overlay"), (w + 20, 0))
    side.thumbnail((1600, 1600))
    side.save(out("B08_2D_Restoration", "previews", f"{case}.png"), optimize=True)
    return True


def restoration_entry(case: str, restorable: bool) -> dict:
    if not restorable:
        return {"candidate": None, "preview": None, "outside_mask_changed_pixels": None,
                "method": "Not applicable: the GF-validated mask is empty, so there is no damage region to restore"}
    return {"candidate": f"B08_2D_Restoration/candidates/{case}.png",
            "preview": f"B08_2D_Restoration/previews/{case}.png",
            "method": "OpenCV Telea inpainting inside the B3 GF-validated mask (classical; fixture)",
            "outside_mask_changed_pixels": 0}


def card(size, title, rows, note=None, accent=(15, 27, 45)) -> Image.Image:
    W, H = size
    im = Image.new("RGB", size, (247, 245, 240))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, 64], fill=accent)
    d.text((24, 18), title, fill="white", font=font(24, True))
    y = 84
    for k, v in rows:
        if k is None:
            d.text((24, y), v, fill=(122, 31, 61), font=font(18, True)); y += 34; continue
        d.text((24, y), str(k), fill=(90, 90, 90), font=font(16))
        for i, ln in enumerate(textwrap.wrap(str(v), 62) or [""]):
            d.text((300, y + i * 22), ln, fill=(20, 20, 20), font=font(16))
        y += 22 * max(1, len(textwrap.wrap(str(v), 62))) + 10
    if note:
        y = H - 80
        d.rectangle([0, y - 10, W, H], fill=(253, 246, 227))
        for i, ln in enumerate(textwrap.wrap(note, 110)):
            d.text((24, y + i * 20), ln, fill=(90, 60, 10), font=font(14))
    return im


def tts(text: str, voice: str, path: Path) -> bool:
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        subprocess.run(["espeak-ng", "-v", voice, "-s", "150", "-w", str(path), text], check=True,
                       capture_output=True)
        return True
    except (OSError, subprocess.CalledProcessError):
        path.unlink(missing_ok=True)  # never leave narration of a previous artifact behind
        print(f"WARNING: espeak-ng unavailable; {path.name} not generated", file=sys.stderr)
        return False


AR_TITLES = {
    "1": "تمثال جالس كبير للملكة حتشبسوت",
    "2": "تمثال لرجل جالس يرتدي عباءة",
    "3": "تمثال جالس للملك منكاورع",
    "4": "تمثال راكع كبير للملكة حتشبسوت",
    "5": "تمثال للملك نب حبت رع منتوحتب الثاني في رداء اليوبيل",
}
AR_MEDIUM = {"Granite": "جرانيت", "Limestone": "حجر جيري",
             "Indurated limestone": "حجر جيري متصلب", "Sandstone, paint": "حجر رملي مع آثار ألوان"}
AR_DATE = {"1": "نحو 1473–1458 قبل الميلاد", "2": "نحو 1802–1640 قبل الميلاد",
           "3": "نحو 2490–2472 قبل الميلاد", "4": "نحو 1473–1458 قبل الميلاد",
           "5": "نحو 2051–2000 قبل الميلاد"}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--download", action="store_true")
    ap.add_argument("--cases", nargs="*", help="only these case ids (others are kept as they are)")
    ap.add_argument("--restoration-only", action="store_true",
                    help="rebuild only B8 candidates from the stored B03 validated masks")
    ap.add_argument("--narration-only", action="store_true",
                    help="only (re)synthesise B09 narration WAVs from the existing visitor packs; needs espeak-ng")
    ap.add_argument("--surface-only", action="store_true",
                    help="add the twin-surface measurement inputs to the stored B06 mapping fixtures")
    args = ap.parse_args()
    if args.surface_only:
        surface_only(set(args.cases or []))
        return
    if args.restoration_only:
        restoration_only(set(args.cases or []))
        return
    if args.narration_only:
        for pack_path in sorted((DA / "B09_Exhibit_Preparation" / "packages").glob("*.json")):
            case = pack_path.stem
            if args.cases and case not in args.cases:
                continue
            pack = json.loads(pack_path.read_text(encoding="utf-8"))
            for lang, voice in (("en", "en-us"), ("ar", "ar")):
                ok = tts(pack["story"][lang], voice, DA / pack["narration"][lang])
                print(f"case {case} {lang}: {'written' if ok else 'FAILED'}")
        return
    cases = set(args.cases) if args.cases else set(ANN)
    prepare_inputs(args.download, cases)

    manifest = {
        "schema": "statuetwin.fixture-manifest/v1",
        "fixture_version": FIXTURE_VERSION,
        "disclaimer": ("All stage outputs are prototype fixtures prepared for the CSE4203 architectural prototype. "
                       "No output was produced by a trained StatueTwin AI model. Input photographs are public-domain "
                       "(CC0) images from The Metropolitan Museum of Art Open Access program."),
        "matching_rule": "A case is recognized only when BOTH the uploaded filename and its SHA-256 match the manifest.",
        "cases": [],
    }
    measurements_rows = []
    for case, a in ANN.items():
        if case not in cases:
            continue
        m = met(case)
        inp = DA / "B01_Input" / f"{case}.png"
        img = np.asarray(Image.open(inp).convert("RGB"))
        h, w = img.shape[:2]
        q = qc.assess(inp.read_bytes())
        (out("B01_Quality_Control", f"{case}.json")).write_text(json.dumps(q.to_dict(), indent=2), encoding="utf-8")
        qrows = [("Verdict", q.verdict.replace("_", " ").upper()), ("Size", f"{w} x {h} px"),
                 ("Sharpness (Laplacian var.)", q.sharpness), ("Mean luminance", q.mean_luma),
                 ("Clipped pixels", q.clipped_fraction), ("Scale", "no valid scale target (NOT CALIBRATED)")]
        qprev = Image.fromarray(img.copy())
        qprev.thumbnail((900, 900))
        qcard = card((900, 520), f"B1 quality control - case {case}", qrows + [(None, "Reasons")] +
                     [("-", r) for r in q.reasons],
                     note="Computed by the classical checker statuetwin_imaging.qc (no AI).")
        canvas = Image.new("RGB", (qprev.width + 900, max(qprev.height, 520)), (247, 245, 240))
        canvas.paste(qprev, (0, 0)); canvas.paste(qcard, (qprev.width, 0))
        canvas.save(out("B01_Quality_Control", f"{case}.png"), optimize=True)

        entry = {
            "case_id": case,
            "original_filename": f"{case}.png",
            "sha256": sha256_file(inp),
            "artifact": {
                "accession_number": m["accessionNumber"], "title": m["title"], "title_ar": AR_TITLES.get(case),
                "object_date": m["objectDate"], "medium": m["medium"], "dimensions": m["dimensions"],
                "period": m.get("period"), "dynasty": m.get("dynasty"), "reign": m.get("reign"),
                "department": m["department"], "credit_line": m["creditLine"],
                "find_context": " ".join(x for x in [m.get("geographyType"), m.get("region"), m.get("country")] if x).strip(),
            },
            "source": {
                "provider": "The Metropolitan Museum of Art Open Access", "object_id": m["objectID"],
                "object_url": m["objectURL"], "image_url": m["primaryImage"],
                "license": "CC0 1.0 (isPublicDomain=true in the Met API record)",
                "usage": "Prototype demonstration only; photograph is not a StatueTwin inspection capture.",
                "retrieved": "2026-12-10",
                "processing": ("Downscaled to 520 px and Gaussian-blurred (radius 4) to create a QC rejection case"
                               if a["expected_qc"] == "unusable" else "Downscaled to a 1600-px long side (Lanczos)"),
            },
            "expected_qc": a["expected_qc"],
            "computed_qc": q.verdict,
            "review_scenario": a["review_scenario"],
            "label": LABEL,
        }
        if a["ai"] is None:
            entry["stages"] = {"B01_Quality_Control": {"preview": f"B01_Quality_Control/{case}.png",
                                                      "data": f"B01_Quality_Control/{case}.json"}}
            entry["supported_stages"] = ["B1"]
            manifest["cases"].append(entry)
            continue

        ai = snap_mask(img, a["ai"])
        val_lines = a["ai"] if a["validated"] == "same_as_ai" else a["validated"]
        val = snap_mask(img, val_lines)
        Image.fromarray(ai * 255).save(out("B02_Crack_Segmentation", "masks", f"{case}.png"), optimize=True)
        banner(overlay(img, ai), "SIMULATED AI OUTPUT - prototype fixture").save(
            out("B02_Crack_Segmentation", "overlays", f"{case}.png"), optimize=True)
        conf, conf_vis = confidence_map(img, ai, int(case))
        banner(conf_vis, "SIMULATED CONFIDENCE MAP - prototype fixture").save(
            out("B02_Crack_Segmentation", "confidence", f"{case}.png"), optimize=True)
        Image.fromarray(val * 255).save(out("B03_Validated_Masks", f"{case}.png"), optimize=True)
        diff = img.copy().astype(np.float32) * 0.55
        keep, add, rem = (ai > 0) & (val > 0), (val > 0) & ~(ai > 0), (ai > 0) & ~(val > 0)
        diff[keep] = (240, 200, 40); diff[add] = (40, 200, 90); diff[rem] = (230, 40, 40)
        banner(Image.fromarray(diff.astype(np.uint8)), "B3 prepared review: yellow kept, green added, red removed").save(
            out("B03_Validated_Masks", "previews", f"{case}.png"), optimize=True)

        mres = measure.measure_mask(val)
        (out("B04_Measurements", f"{case}.json")).write_text(json.dumps(mres, indent=2), encoding="utf-8")
        from skimage.morphology import skeletonize
        mv = img.copy().astype(np.float32) * 0.6
        mv[val > 0] = (40, 200, 90)
        sk = skeletonize(val > 0)
        mv[cv2.dilate(sk.astype(np.uint8), np.ones((2, 2), np.uint8)) > 0] = (255, 255, 255)
        mprev = footer(Image.fromarray(mv.astype(np.uint8)),
                       f"length {mres['length']['value']} px, mean width {mres['mean_width']['value']} px, "
                       f"max width {mres['max_width']['value']} px, area {mres['area']['value']} px² "
                       f"({mres['affected_percent_of_image']}% of image) - NOT CALIBRATED (no valid scale). "
                       "Severity: Not Assessed.")
        mprev.save(out("B04_Measurements", f"{case}.png"), optimize=True)
        measurements_rows.append((case, mres))

        sil = silhouette(img)
        verts, faces, uvs, (xs, ys, idx) = relief_mesh(img, sil)
        export_glb(out("B05_3D_Reconstruction", "models", f"{case}.glb"), img, verts, faces, uvs)
        render_preview(img, verts, faces, uvs, None,
                       f"B5 case {case}: 2.5D relief PROXY from one photograph - not a photogrammetric twin "
                       "(prototype fixture)", out("B05_3D_Reconstruction", "previews", f"{case}.png"))
        twin_meta = {
            "kind": "relief_proxy_fixture", "vertices": int(len(verts)), "faces": int(len(faces)),
            "source": "Displacement of the B01 photograph inside a GrabCut silhouette",
            "is_photogrammetric": False,
            "scale_validation": {"status": "fixture", "relative_scale_error_pct": None,
                                 "note": "No reference distances exist for a single museum photograph."},
            "geometry_sha256": hashlib.sha256(verts.tobytes() + faces.tobytes()).hexdigest(),
            "label": "PROTOTYPE FIXTURE - not reconstructed by StatueTwin",
        }
        (out("B05_3D_Reconstruction", "models", f"{case}.json")).write_text(json.dumps(twin_meta, indent=2), encoding="utf-8")

        # B6 mapping fixture: faces whose sample point lies on the validated mask.
        outcome = a["mapping_outcome"]
        face_hits = []
        vm = cv2.dilate(val, np.ones((9, 9), np.uint8))
        inv = {}
        gy, gx = idx.shape
        for j in range(gy):
            for i in range(gx):
                if idx[j, i] >= 0:
                    inv[idx[j, i]] = (int(round(ys[j])), int(round(xs[i])))
        for fi, f in enumerate(faces):
            pts = [inv[v] for v in f]
            cy = int(np.mean([p[0] for p in pts])); cx = int(np.mean([p[1] for p in pts]))
            if vm[cy, cx]:
                face_hits.append((fi, cy))
        hits = np.array([fi for fi, _ in face_hits], int)
        mapped_fraction = 1.0
        if outcome == "partial" and len(hits):
            ycut = np.percentile([cy for _, cy in face_hits], 60)
            hits = np.array([fi for fi, cy in face_hits if cy <= ycut], int)
            mapped_fraction = round(len(hits) / max(len(face_hits), 1), 3)
        mapping = {
            "outcome": {"complete": "Complete", "complete_empty": "Complete (empty layer)", "partial": "Partial",
                        "failed": "Failed"}[outcome],
            "mapped_fraction": 0.0 if outcome == "failed" else (None if outcome == "complete_empty" else mapped_fraction),
            "registration_residual_px": 0.64,
            "registration_limit_px": 1.0,
            "mapping_error_px": {"failed": 2.31, "partial": 0.92}.get(outcome, 0.41),
            "mapping_error_tau_px": 1.0,
            "crack_faces": 0 if outcome == "failed" else int(len(hits)),
            "note": {
                "complete": "All validated crack pixels fall on proxy faces.",
                "complete_empty": "Validated mask set is empty: Complete with an empty layer (no observed crack in the assessed region).",
                "partial": "Scripted partial outcome: the lower part of the image is treated as outside the verified registration.",
                "failed": "Scripted failure: registration was verified (0.64 px), but the crack-projection error (2.31 px) exceeds tau = 1.0 px, so no crack layer is produced and the twin is unchanged.",
            }[outcome],
            "label": "PROTOTYPE FIXTURE - scripted outcome; no geometric registration or projection was computed",
            "twin_geometry_sha256": twin_meta["geometry_sha256"],
        }
        mapping.update(surface_fields(m["dimensions"], img.shape, verts, verts, faces[hits] if len(hits) else None, outcome))
        (out("B06_3D_Crack_Mapping", f"{case}.json")).write_text(json.dumps(mapping, indent=2), encoding="utf-8")
        if outcome != "failed":
            export_glb(out("B06_3D_Crack_Mapping", "models", f"{case}.glb"), img, verts, faces, uvs, hits)
        render_preview(img, verts, faces, uvs, hits if outcome != "failed" else None,
                       f"B6 case {case}: {mapping['outcome']} - crack layer as separate node on the relief proxy "
                       "(prototype fixture)", out("B06_3D_Crack_Mapping", "previews", f"{case}.png"))
        ov = overlay(img, val, (0, 229, 255))
        if outcome == "failed":
            ov = footer(Image.fromarray(img), "Mapping FAILED: projection error 2.31 px > tau 1.0 px. "
                        "No crack layer; actual-state twin unchanged. (scripted prototype outcome)")
        banner(ov, f"B6 mapping input/outcome: {mapping['outcome']} (fixture)").save(
            out("B06_3D_Crack_Mapping", "overlays", f"{case}.png"), optimize=True)

        # B7 evidence: catalog facts with their source; nothing else is asserted.
        evidence = {
            "case_id": case,
            "catalog_facts": [
                {"field": k, "value": m[k], "source": m["objectURL"], "status": "verified_from_catalog_record"}
                for k in ["title", "objectDate", "medium", "dimensions", "accessionNumber", "creditLine"] if m.get(k)
            ],
            "prepared_measurements": f"B04_Measurements/{case}.json",
            "excluded": ["B08 restoration candidates (hypotheses never enter conservation evidence)"],
            "label": "PROTOTYPE FIXTURE",
        }
        (out("B07_Conservation_Reports", "evidence", f"{case}.json")).write_text(json.dumps(evidence, indent=2), encoding="utf-8")
        structured = {
            "case_id": case, "artifact": entry["artifact"], "measurement": mres, "mapping_outcome": mapping["outcome"],
            "condition_interpretation": "examination required",
            "reason": "No verified conservation-corpus passage supports an interpretation of cause or treatment.",
        }
        (out("B07_Conservation_Reports", "structured_data", f"{case}.json")).write_text(json.dumps(structured, indent=2), encoding="utf-8")
        card((900, 640), f"Condition report draft - case {case}", [
            (None, "Verified facts"),
            ("Object", m["title"]), ("Date", m["objectDate"]), ("Medium", m["medium"]),
            ("Accession", m["accessionNumber"]), ("Source", m["objectURL"]),
            (None, "Measured (image-plane, NOT CALIBRATED)"),
            ("Crack length", f"{mres['length']['value']} px"), ("Area", f"{mres['area']['value']} px²"),
            (None, "Interpretation"), ("Cause / treatment", "Examination required (no supported claim)"),
        ], note="Prototype fixture preview. The running application renders its own reports from stored records.").save(
            out("B07_Conservation_Reports", "previews", f"{case}.png"), optimize=True)

        # B8 restoration: Telea fill inside the B3 GF-validated mask; outside pixels copied.
        restorable = restoration_fixture(case, img, val)

        # B9 visitor pack + narration; B10 approved answers and hologram-style preview.
        en_title, ar_title = m["title"], AR_TITLES[case]
        en_story = (f"{en_title}. {m['medium']}, {m['objectDate']}. "
                    f"Accession number {m['accessionNumber']} at The Metropolitan Museum of Art. "
                    f"The highlighted lines show cracks recorded in the approved condition record.")
        ar_story = (f"{ar_title}. المادة: {AR_MEDIUM.get(m['medium'], m['medium'])}. التاريخ: {AR_DATE[case]}. "
                    "تُظهر الخطوط المضيئة الشقوق المسجلة في سجل الحالة المعتمد.")
        qa = [
            {"id": "material", "q_en": ["what is it made of", "material", "what stone"],
             "q_ar": ["ما المادة", "من أي حجر", "مادة التمثال"],
             "a_en": f"The statue is made of {m['medium'].lower()}, according to the museum catalog record.",
             "a_ar": f"التمثال مصنوع من {AR_MEDIUM.get(m['medium'], m['medium'])} وفق سجل المتحف."},
            {"id": "date", "q_en": ["how old", "when was it made", "date"],
             "q_ar": ["كم عمر التمثال", "متى صنع", "التاريخ"],
             "a_en": f"The catalog dates it to {m['objectDate']}.",
             "a_ar": f"يؤرخ السجل التمثال إلى {AR_DATE[case]}."},
            {"id": "cracks", "q_en": ["what are the lines", "cracks", "is it damaged"],
             "q_ar": ["ما هذه الخطوط", "الشقوق", "هل التمثال متضرر"],
             "a_en": "The glowing lines are cracks documented in the approved condition record. They were reviewed by a person before publication.",
             "a_ar": "الخطوط المضيئة شقوق موثقة في سجل الحالة المعتمد، وقد راجعها شخص مختص قبل النشر."},
        ]
        fallback = {"en": "I am sorry, I do not have approved information to answer that question.",
                    "ar": "عذراً، لا توجد لدي معلومات معتمدة للإجابة عن هذا السؤال."}
        pack = {"case_id": case, "title": {"en": en_title, "ar": ar_title}, "story": {"en": en_story, "ar": ar_story},
                "answers": qa, "fallback": fallback,
                "narration": {"en": f"B09_Exhibit_Preparation/narration/{case}_en.wav",
                              "ar": f"B09_Exhibit_Preparation/narration/{case}_ar.wav"},
                "narration_engine": "espeak-ng (prototype synthetic voice; Piper TTS planned for production)",
                "label": "PROTOTYPE FIXTURE - visitor text written by the prototype author from catalog facts; "
                         "Arabic text requires native-speaker review before GP"}
        (out("B09_Exhibit_Preparation", "packages", f"{case}.json")).write_text(json.dumps(pack, ensure_ascii=False, indent=2), encoding="utf-8")
        tts(en_story, "en-us", out("B09_Exhibit_Preparation", "narration", f"{case}_en.wav"))
        tts(ar_story, "ar", out("B09_Exhibit_Preparation", "narration", f"{case}_ar.wav"))
        card((900, 560), f"Visitor knowledge pack - case {case}", [
            ("Title (EN)", en_title), ("Story (EN)", en_story), ("Questions", ", ".join(x["id"] for x in qa)),
            ("Fallback (EN)", fallback["en"]), ("Narration", "EN + AR WAV (espeak-ng)")],
            note="Arabic text is shown in the application (right-to-left). Prototype fixture.").save(
            out("B09_Exhibit_Preparation", "previews", f"{case}.png"), optimize=True)
        (out("B10_Hologram_Exhibition", "content", f"{case}.json")).write_text(json.dumps(
            {"case_id": case, "answers": qa, "fallback": fallback,
             "layers": {"twin": f"B05_3D_Reconstruction/models/{case}.glb",
                        "crack_layer": None if outcome == "failed" else f"B06_3D_Crack_Mapping/models/{case}.glb"}},
            ensure_ascii=False, indent=2), encoding="utf-8")
        holo = np.zeros_like(img)
        holo[sil > 0] = (img[sil > 0].astype(np.float32) * 1.1).clip(0, 255).astype(np.uint8)
        if outcome != "failed":
            holo[cv2.dilate(val, np.ones((3, 3), np.uint8)) > 0] = (0, 229, 255)
        hp = Image.fromarray(holo)
        side_ = max(w, h)
        sq = Image.new("RGB", (side_, side_), "black"); sq.paste(hp, ((side_ - w) // 2, (side_ - h) // 2))
        dd = ImageDraw.Draw(sq); dd.ellipse([4, 4, side_ - 4, side_ - 4], outline=(60, 60, 60), width=3)
        sq = banner(sq.resize((900, 900)), "SCREEN SIMULATION of the LED hologram fan (no device integrated)", (40, 40, 40))
        sq.save(out("B10_Hologram_Exhibition", "previews", f"{case}.png"), optimize=True)

        entry["stages"] = {
            "B01_Quality_Control": {"preview": f"B01_Quality_Control/{case}.png", "data": f"B01_Quality_Control/{case}.json"},
            "B02_Crack_Segmentation": {"mask": f"B02_Crack_Segmentation/masks/{case}.png",
                                       "overlay": f"B02_Crack_Segmentation/overlays/{case}.png",
                                       "confidence": f"B02_Crack_Segmentation/confidence/{case}.png",
                                       "simulated_mean_confidence": round(float(conf[conf > 0].mean()), 3),
                                       "provider": "fixture-crack-seg@1.0.0"},
            "B03_Validated_Masks": {"mask": f"B03_Validated_Masks/{case}.png",
                                    "preview": f"B03_Validated_Masks/previews/{case}.png"},
            "B04_Measurements": {"data": f"B04_Measurements/{case}.json", "preview": f"B04_Measurements/{case}.png"},
            "B05_3D_Reconstruction": {"model": f"B05_3D_Reconstruction/models/{case}.glb",
                                      "metadata": f"B05_3D_Reconstruction/models/{case}.json",
                                      "preview": f"B05_3D_Reconstruction/previews/{case}.png"},
            "B06_3D_Crack_Mapping": {"model": None if outcome == "failed" else f"B06_3D_Crack_Mapping/models/{case}.glb",
                                     "data": f"B06_3D_Crack_Mapping/{case}.json",
                                     "overlay": f"B06_3D_Crack_Mapping/overlays/{case}.png",
                                     "preview": f"B06_3D_Crack_Mapping/previews/{case}.png"},
            "B07_Conservation_Reports": {"evidence": f"B07_Conservation_Reports/evidence/{case}.json",
                                         "structured_data": f"B07_Conservation_Reports/structured_data/{case}.json",
                                         "preview": f"B07_Conservation_Reports/previews/{case}.png"},
            "B08_2D_Restoration": restoration_entry(case, restorable),
            "B09_Exhibit_Preparation": {"package": f"B09_Exhibit_Preparation/packages/{case}.json",
                                        "narration_en": f"B09_Exhibit_Preparation/narration/{case}_en.wav",
                                        "narration_ar": f"B09_Exhibit_Preparation/narration/{case}_ar.wav",
                                        "preview": f"B09_Exhibit_Preparation/previews/{case}.png"},
            "B10_Hologram_Exhibition": {"content": f"B10_Hologram_Exhibition/content/{case}.json",
                                        "preview": f"B10_Hologram_Exhibition/previews/{case}.png"},
        }
        entry["supported_stages"] = ["B1", "B2", "B3", "B4", "B5", "B6", "B7"] + (["B8"] if restorable else []) + ["B9", "B10"]
        entry["mapping_outcome"] = mapping["outcome"]
        manifest["cases"].append(entry)
        print("case", case, "done", mres["length"], mapping["outcome"])

    if cases != set(ANN):  # partial run: keep the other cases exactly as they are
        old = json.loads((DA / "manifest.json").read_text(encoding="utf-8"))
        new = {c["case_id"]: c for c in manifest["cases"]}
        manifest["cases"] = [new.get(c["case_id"], c) for c in old["cases"]]
    (DA / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print("manifest written")


SCALE_REL_UNCERTAINTY = 0.05


def catalog_height_mm(dimensions: str) -> float:
    """Height from the museum catalog text, e.g. "H. 229.9 × W. 61 cm" -> 2299 mm."""
    import re
    m = re.search(r"H\.\s*([\d.]+)", dimensions)
    return round(float(m.group(1)) * 10, 1)


def surface_fields(dimensions: str, img_shape, body_verts, layer_verts, layer_faces, outcome: str) -> dict:
    """Fixture inputs for the twin-surface measurement (TD-11), read from the relief proxy and
    the crack layer. The scale is SIMULATED: catalog height / statue height in the photograph.
    For a Partial layer, ``mapped_rows`` is the first image row below the last mapped crack face."""
    if outcome == "failed":
        return {"surface_scale": None, "mapped_rows": None}
    h, w = img_shape[:2]
    k = max(w, h) / 2.0                       # proxy units -> pixels (relief_mesh uses scale = 2 / max(w, h))
    yb = np.asarray(body_verts)[:, 1]
    h_px = int(round((float(yb.max()) - float(yb.min())) * k))
    h_mm = catalog_height_mm(dimensions)
    mapped_rows = None
    if outcome == "partial" and layer_faces is not None and len(layer_faces):
        rows = np.rint(h / 2 - np.asarray(layer_verts)[:, 1] * k).astype(int)
        mapped_rows = int(max(int(np.mean(rows[f])) for f in np.asarray(layer_faces))) + 1
    return {
        "surface_scale": {"mm_per_px": round(h_mm / h_px, 4), "relative_uncertainty": SCALE_REL_UNCERTAINTY,
                          "catalog_height_mm": h_mm, "statue_height_px": h_px,
                          "derivation": "catalog height / statue height in the photograph (simulated scale)",
                          "label": "SIMULATED - fixture scale, not a calibrated scan"},
        "mapped_rows": mapped_rows,
    }


def surface_only(cases) -> None:
    """--surface-only: add the twin-surface measurement inputs (simulated scale, mapped rows) to
    the stored B06 mapping fixtures, reading the stored relief proxy and crack layer (GLB).
    Every other fixture value stays unchanged."""
    import trimesh
    man = json.loads((DA / "manifest.json").read_text(encoding="utf-8"))
    for entry in man["cases"]:
        case = entry["case_id"]
        st = entry.get("stages", {})
        b6 = st.get("B06_3D_Crack_Mapping")
        if (cases and case not in cases) or not b6:
            continue
        path = DA / b6["data"]
        data = json.loads(path.read_text(encoding="utf-8"))
        outcome = {"Complete": "complete", "Complete (empty layer)": "complete_empty", "Partial": "partial",
                   "Failed": "failed"}[data["outcome"]]
        shape = np.asarray(Image.open(DA / "B01_Input" / entry["original_filename"])).shape
        body = trimesh.load(DA / st["B05_3D_Reconstruction"]["model"], force="scene").geometry["actual_state_twin"]
        lv = lf = None
        if b6.get("model"):
            g = trimesh.load(DA / b6["model"], force="scene").geometry
            if "crack_layer" in g:
                lv, lf = g["crack_layer"].vertices, g["crack_layer"].faces
                if len(lf) != data["crack_faces"]:
                    raise SystemExit(f"case {case}: crack layer has {len(lf)} faces, fixture says {data['crack_faces']}")
        data.update(surface_fields(entry["artifact"]["dimensions"], shape, body.vertices, lv, lf, outcome))
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        print("B6 surface inputs", case, data["outcome"], data["surface_scale"] and data["surface_scale"]["mm_per_px"],
              data["mapped_rows"])


def restoration_only(cases) -> None:
    """--restoration-only: rebuild B8 from the stored B01 inputs and B03 validated masks and
    update the manifest, leaving every other fixture byte for byte unchanged."""
    mpath = DA / "manifest.json"
    man = json.loads(mpath.read_text(encoding="utf-8"))
    for entry in man["cases"]:
        case = entry["case_id"]
        b3 = entry.get("stages", {}).get("B03_Validated_Masks")
        if (cases and case not in cases) or not b3:
            continue
        img = np.asarray(Image.open(DA / "B01_Input" / entry["original_filename"]).convert("RGB"))
        val = (np.asarray(Image.open(DA / b3["mask"]).convert("L")) > 0).astype(np.uint8)
        entry["stages"]["B08_2D_Restoration"] = restoration_entry(case, restoration_fixture(case, img, val))
        if not entry["stages"]["B08_2D_Restoration"]["candidate"]:
            entry["supported_stages"] = [s for s in entry["supported_stages"] if s != "B8"]
        print("B8", case, entry["stages"]["B08_2D_Restoration"]["method"])
    mpath.write_text(json.dumps(man, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
