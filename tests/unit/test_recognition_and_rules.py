import json
from pathlib import Path

from statuetwin.adapters.fixture_registry import FixtureRegistry
from statuetwin.modules.auth.api import Actor
from statuetwin.modules.reports.api import verify_claims

ROOT = Path(__file__).resolve().parents[2]
REG = FixtureRegistry(str(ROOT / "demo_assets"))
CASE = REG.cases()[0]


def test_recognized_only_when_filename_and_hash_match():
    r = REG.recognize(CASE["original_filename"], CASE["sha256"])
    assert r["status"] == "recognized" and r["case_id"] == CASE["case_id"]


def test_same_name_different_content_is_unsupported():
    r = REG.recognize(CASE["original_filename"], "0" * 64)
    assert r["status"] == "unsupported" and r["case_id"] is None
    assert "SHA-256" in r["message"]


def test_same_content_different_name_is_unsupported():
    r = REG.recognize("renamed.png", CASE["sha256"])
    assert r["status"] == "unsupported" and "filename" in r["message"]


def test_unknown_image_is_unsupported_with_professional_message():
    r = REG.recognize("holiday.jpg", "1" * 64)
    assert r["status"] == "unsupported" and "not yet integrated" in r["message"]


def test_manifest_labels_every_case_as_fixture():
    m = json.loads((ROOT / "demo_assets" / "manifest.json").read_text(encoding="utf-8"))
    assert len(m["cases"]) >= 5
    assert all("FIXTURE" in c["label"].upper() for c in m["cases"])


def actor(*roles, **quals):
    return Actor("u1", "u", "U", list(roles), None, quals)


def test_permissions_rbac_matrix():
    assert actor("field_technician").has("capture.upload")
    assert not actor("field_technician").has("mask.validate")
    assert not actor("conservator").has("report.approve")
    assert actor("lead_conservator").has("report.approve")
    assert actor("lead_conservator").has("mask.edit")          # LC inherits CO
    assert not actor("researcher").has("restoration.request")
    assert not actor("curator").has("mask.validate")
    assert actor("curator").has("pack.approve")
    assert not actor("admin").has("report.approve")           # admins cannot approve conservation records


EVID = {"items": [{"id": "E1", "kind": "measurement", "label": "Crack length (mask v2)", "value": "375.42 px",
                   "source": "m"}],
        "corpus": [{"id": "S:ICOMOS", "verified": True}, {"id": "S:OTHER", "verified": False}]}


def test_cite_or_abstain_verifier():
    out = verify_claims([
        {"id": "a", "kind": "measurement", "text": "Crack length (mask v2): 375.42 px.", "citations": ["E1"]},
        {"id": "b", "kind": "measurement", "text": "Crack length: 999 px.", "citations": ["E1"]},
        {"id": "c", "kind": "fact", "text": "Something.", "citations": []},
        {"id": "d", "kind": "interpretation", "text": "Likely salt damage.", "citations": ["S:OTHER"]},
        {"id": "e", "kind": "interpretation", "text": "Described as cracks.", "citations": ["S:ICOMOS"]},
        {"id": "f", "kind": "examination_required", "text": "Examination required.", "citations": []},
    ], EVID)
    s = {c["id"]: c["support"] for c in out}
    assert s == {"a": "supported", "b": "unsupported", "c": "unsupported", "d": "unsupported",
                 "e": "supported", "f": "supported"}
