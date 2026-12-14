"""Fixture providers: return prepared outputs from demo_assets for recognized cases.

Every output carries the PROTOTYPE FIXTURE label. Nothing here runs a trained model,
photogrammetry or geometric registration."""
from __future__ import annotations

import hashlib
import json
from functools import lru_cache
from pathlib import Path

from .. import config
from . import Artefact, ProviderError, UnsupportedInput

FIXTURE_VERSION = "demo-assets@1.0.0"


def same_mask(a: bytes, b: bytes) -> bool:
    """Compare two binary masks by pixels, not by PNG bytes (encoders differ)."""
    import io

    import numpy as np
    from PIL import Image
    x, y = (np.asarray(Image.open(io.BytesIO(d)).convert("L")) > 0 for d in (a, b))
    return x.shape == y.shape and bool((x == y).all())


@lru_cache
def manifest() -> dict:
    p = Path(config.DEMO_ASSETS_DIR) / "manifest.json"
    if not p.exists():
        raise ProviderError("Fixture manifest is missing")
    return json.loads(p.read_text(encoding="utf-8"))


def case(case_id: str, image_sha256: str | None = None) -> dict:
    c = next((c for c in manifest()["cases"] if c["case_id"] == case_id), None)
    if not c:
        raise UnsupportedInput(f"No prepared fixture for case {case_id}")
    if image_sha256 and c["sha256"] != image_sha256:
        raise UnsupportedInput("Input SHA-256 does not match the prepared case; fixture refused")
    return c


def read(rel: str) -> bytes:
    p = (Path(config.DEMO_ASSETS_DIR) / rel).resolve()
    if not str(p).startswith(str(Path(config.DEMO_ASSETS_DIR).resolve())):
        raise ProviderError("fixture path escapes the asset root")
    return p.read_bytes()


def stage(c: dict, name: str) -> dict:
    st = c.get("stages", {}).get(name)
    if not st:
        raise UnsupportedInput(f"Case {c['case_id']} has no {name} fixture (stage not supported for this input)")
    return st


class FixtureCrackSegmenter:
    name, version = "fixture-crack-seg", "1.0.0"

    def segment(self, case_id: str, image_sha256: str) -> dict:
        c = case(case_id, image_sha256)
        st = stage(c, "B02_Crack_Segmentation")
        return {"mask": read(st["mask"]), "overlay": read(st["overlay"]), "confidence": read(st["confidence"]),
                "mean_confidence": st.get("simulated_mean_confidence"), "fixture_version": FIXTURE_VERSION}


class FixtureRestorer:
    name, version = "fixture-restoration", "1.0.0"

    def restore(self, case_id: str, image_sha256: str, mask_png: bytes) -> dict:
        c = case(case_id, image_sha256)
        st = stage(c, "B08_2D_Restoration")
        if not st.get("candidate"):
            raise UnsupportedInput("No restoration candidate is prepared: the validated mask of this case is empty")
        if not same_mask(read(c["stages"]["B03_Validated_Masks"]["mask"]), mask_png):
            raise UnsupportedInput("The prepared candidate was made for the prepared GF-validated mask; "
                                   "this mask version differs, and the prototype has no live inpainting model")
        return {"candidate": read(st["candidate"]), "method": st["method"], "fixture_version": FIXTURE_VERSION}


class FixtureTwinProvider:
    name, version = "fixture-twin", "1.0.0"

    def import_twin(self, case_id: str) -> dict:
        c = case(case_id)
        st = stage(c, "B05_3D_Reconstruction")
        meta = json.loads(read(st["metadata"]))
        return {"model": read(st["model"]), "geometry_sha256": meta["geometry_sha256"], "metadata": meta}


class FixtureCrackMapper:
    name, version = "fixture-mapping", "1.0.0"

    def map_cracks(self, case_id: str, twin_geometry_sha256: str) -> dict:
        c = case(case_id)
        st = stage(c, "B06_3D_Crack_Mapping")
        data = json.loads(read(st["data"]))
        if data["twin_geometry_sha256"] != twin_geometry_sha256:
            raise UnsupportedInput("Prepared mapping belongs to a different twin geometry")
        layer = read(st["model"]) if data["outcome"] != "Failed" and st.get("model") else None
        return {"data": data, "layer": layer}


class FixtureNarration:
    name, version = "fixture-narration", "1.0.0"

    def narration(self, case_id: str) -> list[Artefact]:
        c = case(case_id)
        st = stage(c, "B09_Exhibit_Preparation")
        out = [Artefact("narration_en.wav", read(st["narration_en"]), "audio/wav"),
               Artefact("narration_ar.wav", read(st["narration_ar"]), "audio/wav")]
        b10 = c["stages"].get("B10_Hologram_Exhibition")
        if b10:
            out.append(Artefact("hologram_content.json", read(b10["content"]), "application/json"))
        return out
