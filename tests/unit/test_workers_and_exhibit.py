import base64
import hashlib
import json
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from statuetwin.modules.reports.api import verify_claims
from statuetwin_workers.providers import UnsupportedInput, fixture
from statuetwin_workers.providers.template_drafter import TemplateReportDrafter

ROOT = Path(__file__).resolve().parents[2]


def test_fixture_provider_refuses_wrong_input_hash():
    with pytest.raises(UnsupportedInput):
        fixture.FixtureCrackSegmenter().segment("1", "0" * 64)


def test_fixture_provider_returns_prepared_mask_for_exact_input():
    c = fixture.case("1")
    out = fixture.FixtureCrackSegmenter().segment("1", c["sha256"])
    assert out["mask"][:8] == b"\x89PNG\r\n\x1a\n"


def test_unsupported_stage_is_reported_not_faked():
    with pytest.raises(UnsupportedInput):
        fixture.FixtureCrackMapper().map_cracks("6", "x")


def _asset(rel: str) -> bytes:
    return (ROOT / "demo_assets" / rel).read_bytes()


def test_restorer_uses_the_gf_validated_mask_not_the_raw_proposal():
    """B8 contract: the candidate belongs to the GF-validated mask (case 2 was edited at review)."""
    c = fixture.case("2")
    r = fixture.FixtureRestorer()
    out = r.restore("2", c["sha256"], _asset(c["stages"]["B03_Validated_Masks"]["mask"]))
    assert out["candidate"] == _asset(c["stages"]["B08_2D_Restoration"]["candidate"])
    with pytest.raises(UnsupportedInput):
        r.restore("2", c["sha256"], _asset(c["stages"]["B02_Crack_Segmentation"]["mask"]))


def test_restorer_refuses_a_validated_empty_mask():
    c = fixture.case("3")
    with pytest.raises(UnsupportedInput):
        fixture.FixtureRestorer().restore("3", c["sha256"], _asset(c["stages"]["B03_Validated_Masks"]["mask"]))


def test_drafter_labels_twin_surface_measurements():
    ev = {"items": [{"id": "E1", "kind": "measurement", "label": "Twin-surface re-measurement (Partial)",
                     "value": "crack faces 12, status not_supported, NOT CALIBRATED", "source": "t"}], "corpus": []}
    claims = TemplateReportDrafter().draft(ev)
    assert "(twin surface)" in claims[0]["text"]
    assert all(c["support"] == "supported" for c in verify_claims(claims, ev))


def test_drafter_output_passes_core_verifier():
    """Contract test across the worker/core boundary: drafted claims are all supported."""
    ev = {"items": [{"id": "E1", "kind": "catalog", "label": "Title", "value": "Statue of a Seated Man in a Cloak", "source": "met"},
                    {"id": "E2", "kind": "measurement", "label": "Crack length (mask v2)", "value": "375.42 px",
                     "source": "m"},
                    {"id": "E3", "kind": "assessment", "label": "Severity", "value": "Not Assessed", "source": "a"}],
          "corpus": []}
    claims = verify_claims(TemplateReportDrafter().draft(ev), ev)
    assert claims and all(c["support"] == "supported" for c in claims)
    assert any(c["kind"] == "examination_required" for c in claims)  # abstains without a verified source


def _package(tmp: Path, key: Ed25519PrivateKey):
    pkg = tmp / "transfer" / "packages" / "p1"
    pkg.mkdir(parents=True)
    (pkg / "visitor_pack.json").write_text("{}")
    files = [{"name": "visitor_pack.json", "sha256": hashlib.sha256(b"{}").hexdigest()}]
    raw = json.dumps({"package_id": "p1", "files": files}, sort_keys=True).encode()
    (pkg / "manifest.json").write_bytes(raw)
    (pkg / "manifest.sig").write_text(base64.b64encode(key.sign(raw)).decode())
    (tmp / "transfer" / "publisher_public_key.pem").write_bytes(key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))
    (tmp / "transfer" / "CURRENT").write_text("p1")
    return pkg


def test_exhibit_verifies_signature_and_detects_tampering(tmp_path, monkeypatch):
    import server
    monkeypatch.setattr(server, "TRANSFER", tmp_path / "transfer")
    monkeypatch.setattr(server, "STATE", tmp_path / "state")
    pkg = _package(tmp_path, Ed25519PrivateKey.generate())
    ok, why, _ = server.verify(pkg)
    assert ok, why
    assert server.refresh()["verified"] is True
    (pkg / "visitor_pack.json").write_text('{"tampered": true}')
    ok, why, _ = server.verify(pkg)
    assert not ok and "hash mismatch" in why
    # the last verified package keeps being served (fallback), tampered candidate rejected
    st = server.refresh()
    assert st["candidate_status"].startswith("hash mismatch") and st["verified"] is True


def test_exhibit_rejects_package_signed_by_another_key(tmp_path, monkeypatch):
    import server
    monkeypatch.setattr(server, "TRANSFER", tmp_path / "transfer")
    monkeypatch.setattr(server, "STATE", tmp_path / "state")
    pkg = _package(tmp_path, Ed25519PrivateKey.generate())
    server.trusted_key()  # pins the first key
    raw = (pkg / "manifest.json").read_bytes()
    (pkg / "manifest.sig").write_text(base64.b64encode(Ed25519PrivateKey.generate().sign(raw)).decode())
    ok, why, _ = server.verify(pkg)
    assert not ok and why == "signature invalid"


class _Store:
    def __init__(self, objects):
        self.objects = dict(objects)

    def get(self, key):
        return self.objects[key]

    def put(self, key, data, ctype):
        self.objects[key] = data


class _Ctx:
    def __init__(self, store):
        self.store = store

    def progress(self, stage, percent):
        pass

    def simulate(self, **kw):
        pass


class _Narration:
    name, version = "test-narration", "0"

    def narration(self, case_id):
        return []


def _package_payload(restoration=None):
    return {"case_id": "2", "pack": {"title": {"en": "t"}}, "pack_hash": "h", "twin_key": "twin.glb",
            "layer_key": "layer.glb", "mapping_outcome": "Complete", "output_prefix": "out", "restoration": restoration}


@pytest.fixture
def package_build(monkeypatch):
    from statuetwin_workers import handlers
    monkeypatch.setattr(handlers.providers, "get", lambda kind: _Narration())
    return handlers.HANDLERS["package_build"]


def test_package_without_restoration_has_no_hypothesis(package_build):
    store = _Store({"twin.glb": b"twin", "layer.glb": b"layer"})
    out = package_build(_package_payload(), _Ctx(store))
    assert "restoration_hypothesis" not in {f["role"] for f in out["files"]}
    assert store.objects["twin.glb"] == b"twin"  # the documentation twin is copied, never changed


def test_package_includes_gr_approved_hypothesis_with_matching_hash(package_build):
    img = b"approved candidate bytes"
    store = _Store({"twin.glb": b"twin", "layer.glb": b"layer", "cand.png": img})
    out = package_build(_package_payload({"key": "cand.png", "sha256": hashlib.sha256(img).hexdigest()}), _Ctx(store))
    f = next(f for f in out["files"] if f["role"] == "restoration_hypothesis")
    assert f["name"] == "restoration_hypothesis.png" and f["sha256"] == hashlib.sha256(img).hexdigest()


def test_package_refuses_restoration_bytes_that_differ_from_the_approved_candidate(package_build):
    store = _Store({"twin.glb": b"twin", "layer.glb": b"layer", "cand.png": b"changed after GR"})
    with pytest.raises(UnsupportedInput):
        package_build(_package_payload({"key": "cand.png", "sha256": "0" * 64}), _Ctx(store))


def test_exhibit_rejects_a_package_whose_restoration_hypothesis_was_altered(tmp_path, monkeypatch):
    """The hypothesis image is a signed package file: replacing it after signing breaks verification."""
    import server
    monkeypatch.setattr(server, "TRANSFER", tmp_path / "transfer")
    monkeypatch.setattr(server, "STATE", tmp_path / "state")
    key = Ed25519PrivateKey.generate()
    pkg = _package(tmp_path, key)
    img = b"\x89PNG approved hypothesis"
    (pkg / "restoration_hypothesis.png").write_bytes(img)
    files = [{"name": "visitor_pack.json", "sha256": hashlib.sha256(b"{}").hexdigest()},
             {"name": "restoration_hypothesis.png", "role": "restoration_hypothesis",
              "sha256": hashlib.sha256(img).hexdigest()}]
    raw = json.dumps({"package_id": "p1", "files": files}, sort_keys=True).encode()
    (pkg / "manifest.json").write_bytes(raw)
    (pkg / "manifest.sig").write_text(base64.b64encode(key.sign(raw)).decode())
    ok, why, _ = server.verify(pkg)
    assert ok, why
    (pkg / "restoration_hypothesis.png").write_bytes(b"\x89PNG other image")
    ok, why, _ = server.verify(pkg)
    assert not ok and why == "hash mismatch: restoration_hypothesis.png"
