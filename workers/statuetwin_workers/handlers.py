"""Job handlers. Each handler receives the job payload and a context for progress,
checkpoints and storage, and returns the outputs reported to the core."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

from . import providers
from .providers import UnsupportedInput

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "shared"))  # local runs; the image installs it
from statuetwin_imaging import qc  # noqa: E402

HANDLERS = {}


def handler(job_type):
    def deco(fn):
        HANDLERS[job_type] = fn
        return fn
    return deco


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


@handler("quality_check")
def quality_check(p: dict, ctx) -> dict:
    ctx.progress("loading original", 20)
    data = ctx.store.get(p["object_key"])
    if _sha(data) != p["sha256"]:
        raise UnsupportedInput("Stored original does not match its recorded SHA-256")
    ctx.progress("classical quality checks", 60)
    ctx.simulate()
    return {"qc": qc.assess(data).to_dict(), "provider": qc.QC_VERSION}


@handler("crack_segmentation")
def crack_segmentation(p: dict, ctx) -> dict:
    seg = providers.get("segmenter")
    ctx.progress("verifying input", 10)
    data = ctx.store.get(p["object_key"])
    if _sha(data) != p["sha256"]:
        raise UnsupportedInput("Stored original does not match its recorded SHA-256")
    ctx.progress("segmenting (fixture provider)", 25)
    out = seg.segment(p["case_id"], p["sha256"])
    ctx.simulate(start=25, end=80, stage="segmenting (fixture provider)")
    pre = p["output_prefix"]
    done = ctx.checkpointed("outputs_written")
    if not done:
        ctx.store.put(f"{pre}/mask.png", out["mask"], "image/png")
        ctx.store.put(f"{pre}/overlay.png", out["overlay"], "image/png")
        ctx.store.put(f"{pre}/confidence.png", out["confidence"], "image/png")
        ctx.checkpoint("outputs_written", {"prefix": pre})
    ctx.progress("writing outputs", 95)
    return {"mask_key": f"{pre}/mask.png", "mask_sha256": _sha(out["mask"]), "overlay_key": f"{pre}/overlay.png",
            "confidence_key": f"{pre}/confidence.png", "mean_confidence": out["mean_confidence"],
            "input_sha256": p["sha256"], "provider": f"{seg.name}@{seg.version}",
            "fixture_version": out["fixture_version"], "label": "SIMULATED AI OUTPUT (prototype fixture)"}


@handler("restoration")
def restoration(p: dict, ctx) -> dict:
    r = providers.get("restorer")
    ctx.progress("loading mask", 15)
    mask = ctx.store.get(p["mask_key"])
    if _sha(mask) != p["mask_sha256"]:
        raise UnsupportedInput("Mask bytes do not match the requested mask version")
    out = r.restore(p["case_id"], p["sha256"], mask)
    ctx.simulate(start=20, end=85, stage="inpainting inside the mask (fixture)")
    key = f"{p['output_prefix']}/candidate.png"
    ctx.store.put(key, out["candidate"], "image/png")
    return {"candidate_key": key, "candidate_sha256": _sha(out["candidate"]), "method": out["method"],
            "provider": f"{r.name}@{r.version}", "label": "HYPOTHESIS (prototype fixture)"}


@handler("twin_import")
def twin_import(p: dict, ctx) -> dict:
    t = providers.get("twin")
    out = t.import_twin(p["case_id"])
    ctx.simulate(start=10, end=80, stage="importing scan (fixture)")
    key = f"{p['output_prefix']}/twin.glb"
    ctx.store.put(key, out["model"], "model/gltf-binary")
    meta = out["metadata"]
    prov = {"kind": meta["kind"], "is_photogrammetric": bool(meta.get("is_photogrammetric", False)),
            "vertices": meta["vertices"], "faces": meta["faces"], "label": meta["label"]}
    if meta["kind"] == "imported_scan_fixture":  # a third-party scan of the same museum object (display fixture)
        prov.update({"attribution": meta["attribution"], "license": meta["license"],
                     "license_url": meta["license_url"], "texture": meta["texture"],
                     "honesty_note": "PROTOTYPE FIXTURE: a third-party 3D scan of the same museum object, imported "
                                     "for the demonstration. StatueTwin did not reconstruct it from the uploaded "
                                     "photograph, and no metric scale is claimed."})
    return {"model_key": key, "geometry_sha256": out["geometry_sha256"], "provider": f"{t.name}@{t.version}",
            "provenance": prov}


@handler("crack_mapping")
def crack_mapping(p: dict, ctx) -> dict:
    m = providers.get("mapper")
    out = m.map_cracks(p["case_id"], p["twin_geometry_sha256"])
    ctx.simulate(start=10, end=85, stage="projecting validated masks (fixture)")
    d = out["data"]
    layer_key = None
    if out["layer"] is not None:
        layer_key = f"{p['output_prefix']}/twin_with_crack_layer.glb"
        ctx.store.put(layer_key, out["layer"], "model/gltf-binary")
    return {"outcome": d["outcome"], "layer_key": layer_key, "twin_geometry_sha256": d["twin_geometry_sha256"],
            "stats": {k: d.get(k) for k in ("mapped_fraction", "registration_residual_px", "registration_limit_px",
                                            "mapping_error_px", "mapping_error_tau_px", "crack_faces", "note",
                                            "label", "surface_scale", "mapped_rows")},
            "provider": f"{m.name}@{m.version}"}


@handler("report_draft")
def report_draft(p: dict, ctx) -> dict:
    d = providers.get("drafter")
    ctx.progress("drafting typed claims", 30)
    claims = d.draft(p["evidence"], p.get("language", "en"))
    ctx.simulate(start=30, end=90, stage="drafting typed claims")
    return {"claims": claims, "provider": f"{d.name}@{d.version}"}


@handler("package_build")
def package_build(p: dict, ctx) -> dict:
    n = providers.get("narration")
    pre = p["output_prefix"]
    files = []

    def put(name, data, ctype, role):
        key = f"{pre}/{name}"
        ctx.store.put(key, data, ctype)
        files.append({"name": name, "key": key, "sha256": _sha(data), "role": role})

    ctx.progress("collecting approved content", 20)
    put("visitor_pack.json", json.dumps({**p["pack"], "pack_hash": p["pack_hash"],
                                         "mapping_outcome": p["mapping_outcome"]}, ensure_ascii=False,
                                        indent=2).encode(), "application/json", "content")
    put("twin.glb", ctx.store.get(p["twin_key"]), "model/gltf-binary", "twin")
    if p.get("layer_key"):
        put("twin_with_crack_layer.glb", ctx.store.get(p["layer_key"]), "model/gltf-binary", "crack_layer")
    if p.get("restoration"):  # optional GR-approved hypothesis, included only in GP-approved packs
        data = ctx.store.get(p["restoration"]["key"])
        if _sha(data) != p["restoration"]["sha256"]:
            raise UnsupportedInput("Restoration hypothesis bytes do not match the GR-approved candidate")
        put("restoration_hypothesis.png", data, "image/png", "restoration_hypothesis")
    for a in n.narration(p["case_id"]):
        put(a.name, a.data, a.content_type, "narration" if a.name.endswith(".wav") else "exhibit_content")
    ctx.simulate(start=40, end=90, stage="hashing package files")
    return {"files": files, "provider": f"package-builder@1.0.0 + {n.name}@{n.version}"}
