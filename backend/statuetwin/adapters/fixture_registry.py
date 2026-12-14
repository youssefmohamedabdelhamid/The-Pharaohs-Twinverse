"""Fixture provider registry (IInputRecognizer).

Reads demo_assets/manifest.json. A case is recognized only when BOTH the uploaded
filename and the SHA-256 of its bytes match a manifest entry, so an unrelated
image called 3.png is never mistaken for case 3.
"""
from __future__ import annotations

import json
from functools import cached_property
from pathlib import Path

from ..config import settings

PROVIDERS = [
    {"name": "classical-qc", "version": "1.0.0", "stage": "B1", "kind": "classical", "status": "Production",
     "note": "Laplacian sharpness, exposure and resolution checks; no AI."},
    {"name": "fixture-crack-seg", "version": "1.0.0", "stage": "B2", "kind": "fixture", "status": "Prototype",
     "note": "Returns the prepared mask for a recognized demo case. Not a trained model."},
    {"name": "fixture-restoration", "version": "1.0.0", "stage": "B8", "kind": "fixture", "status": "Prototype",
     "note": "Returns the prepared candidate (classical Telea fill inside the B2 mask)."},
    {"name": "fixture-twin", "version": "1.0.0", "stage": "B5", "kind": "fixture", "status": "Prototype",
     "note": "Imports a prepared 2.5D relief proxy GLB. No photogrammetry is run."},
    {"name": "fixture-mapping", "version": "1.0.0", "stage": "B6", "kind": "fixture", "status": "Prototype",
     "note": "Returns a prepared crack-layer node and scripted outcome. No registration is computed."},
    {"name": "template-report-drafter", "version": "1.0.0", "stage": "B7", "kind": "deterministic", "status": "Prototype",
     "note": "Deterministic typed-claim drafter with cite-or-abstain; no language model."},
    {"name": "fixture-narration", "version": "1.0.0", "stage": "B9", "kind": "fixture", "status": "Prototype",
     "note": "Prepared espeak-ng WAV files; Piper TTS is planned for production."},
]

PLANNED = [
    {"name": "crack-seg (selected by pre-registered evaluation)", "stage": "B2", "status": "Not registered",
     "note": "Trained checkpoints are on the university computer; offline pipeline M1-M5 is not part of the prototype."},
    {"name": "LaMa inpainting", "stage": "B8", "status": "Not registered", "note": "Planned production provider; not integrated in the prototype."},
    {"name": "Qwen3-8B (local) + NLI verifier", "stage": "B7", "status": "Not registered", "note": "Planned production provider; not integrated in the prototype."},
]


class FixtureRegistry:
    def __init__(self, root: str | None = None):
        self.root = Path(root or settings.demo_assets_dir)

    @cached_property
    def manifest(self) -> dict:
        p = self.root / "manifest.json"
        if not p.exists():
            return {"cases": []}
        return json.loads(p.read_text(encoding="utf-8"))

    def cases(self) -> list[dict]:
        return list(self.manifest.get("cases", []))

    def case(self, case_id: str) -> dict | None:
        for c in self.manifest.get("cases", []):
            if c["case_id"] == case_id:
                return c
        return None

    def recognize(self, filename: str, sha256: str) -> dict:
        base = Path(filename).name
        by_hash = next((c for c in self.manifest.get("cases", []) if c["sha256"] == sha256), None)
        by_name = next((c for c in self.manifest.get("cases", []) if c["original_filename"] == base), None)
        if by_hash and by_hash["original_filename"] == base:
            return {"status": "recognized", "case_id": by_hash["case_id"],
                    "supported_stages": by_hash.get("supported_stages", []),
                    "message": f"Recognized prepared demonstration case {by_hash['case_id']} (filename and SHA-256 match)."}
        if by_hash:
            return {"status": "unsupported", "case_id": None, "supported_stages": ["B1"],
                    "message": (f"The image content matches demonstration case {by_hash['case_id']}, but the filename "
                                f"'{base}' does not. Fixture outputs are only served when both match.")}
        if by_name:
            return {"status": "unsupported", "case_id": None, "supported_stages": ["B1"],
                    "message": (f"The filename '{base}' matches demonstration case {by_name['case_id']}, but the image "
                                "content (SHA-256) does not. This prototype only analyses the prepared demonstration "
                                "dataset; the production inference provider is not yet integrated.")}
        return {"status": "unsupported", "case_id": None, "supported_stages": ["B1"],
                "message": ("This image is not part of the prepared demonstration dataset. Quality control runs, but "
                            "crack analysis, restoration and 3D use prepared fixtures only; the production inference "
                            "provider is not yet integrated.")}

    def read_json(self, rel_path: str) -> dict:
        p = (self.root / rel_path).resolve()
        if not str(p).startswith(str(self.root.resolve())):
            raise ValueError("path escapes the fixture root")
        return json.loads(p.read_text(encoding="utf-8"))

    def registered_providers(self) -> list[dict]:
        return PROVIDERS + PLANNED
