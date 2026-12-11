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
