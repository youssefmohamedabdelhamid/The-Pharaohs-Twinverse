"""Exhibit Publication (B9) and the GP checkpoint; package build for the offline exhibit (B10).

Publication is optional. A visitor pack needs three prerequisites:
a GC-approved condition record, a validated twin and a suitable crack layer computed on
that twin (Complete, Complete (empty layer) or Partial). A GR-approved restoration is not
a prerequisite. A request made while a prerequisite is missing stays pending as
"awaiting_prereqs" and is filled automatically when the GC approval or the crack
layer arrives, in either order; the curator can cancel it at any time before GP.
Nothing else in the workflow depends on publication.

Optional B8 -> B9 input: while a pack is a draft, the preparing curator may attach one
GR-approved restoration hypothesis of the same session. Only approved, frozen candidates
are accepted; the reference (candidate id and version, SHA-256, source mask version, GR
approval) becomes part of the pack content, so GP approves it together with the text.
The image enters the signed package only after GP approval and is always shown with the
HYPOTHESIS label. It is never conservation evidence (B7) and never changes the twin.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
from pathlib import Path

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ... import wiring
from ...config import settings
from ...db import get_db, utcnow
from ...kernel import events
from ...kernel.errors import ApiError, not_found
from ..artifacts import api as artifacts
from ..audit import api as audit
from ..auth.api import Actor, current_actor, log_denial, require, require_independent, user_brief
from ..jobs import api as jobs
from ..reports.models import Report, ReportVersion
from ..restoration.models import RestorationCandidate
from ..review import api as review
from ..twin import api as twin
from .models import ExhibitPackage, VisitorPack

router = APIRouter(tags=["exhibit publication & GP (B9, B10)"])


def _hash(content: dict) -> str:
    return hashlib.sha256(json.dumps(content, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def prerequisites(db: Session, session_id: str) -> dict:
    rep = db.execute(select(Report).where(Report.session_id == session_id,
                                          Report.current_approved_version_id.is_not(None))
                     .order_by(Report.created_at.desc()).limit(1)).scalar_one_or_none()
    t = twin.latest_twin(db, session_id, "validated")
    layer = twin.best_layer(db, session_id, twin_id=t.id) if t else None
    failed = db.execute(select(func.count()).select_from(twin.Mapping)
                        .where(twin.Mapping.session_id == session_id, twin.Mapping.outcome == "Failed")).scalar()
    missing = []
    if not rep:
        missing.append("GC-approved condition record")
    if not t:
        missing.append("validated documentation twin")
    if not layer:
        missing.append("suitable crack layer on the validated twin (Complete, Complete (empty layer) or Partial)"
                       + (" - the latest mapping Failed" if failed else ""))
    return {"ok": not missing, "missing": missing, "report_version_id": rep.current_approved_version_id if rep else None,
            "twin_id": t.id if t else None, "mapping_id": layer.id if layer else None,
            "mapping_outcome": layer.outcome if layer else None}


HYPOTHESIS_LABEL = "HYPOTHESIS - virtual restoration, not evidence of the original appearance"


def approved_restorations(db: Session, session_id: str) -> list[RestorationCandidate]:
    return list(db.execute(select(RestorationCandidate).where(RestorationCandidate.session_id == session_id,
                                                              RestorationCandidate.status == "approved",
                                                              RestorationCandidate.frozen.is_(True))
                           .order_by(RestorationCandidate.created_at)).scalars())


def _restoration_ref(db: Session, session_id: str, candidate_id: str) -> dict:
    """Validate a restoration hypothesis for the visitor pack and return its provenance reference."""
    r = db.get(RestorationCandidate, candidate_id)
    if not r:
        raise not_found("Restoration candidate")
    if r.session_id != session_id:
        raise ApiError(409, "restoration_other_session", "The restoration candidate belongs to another session")
    gr = [d for d in review.decisions_for(db, r.id) if d["checkpoint"] == "GR" and d["decision"] == "approve"]
    if r.status != "approved" or not r.frozen or not gr:
        raise ApiError(409, "restoration_not_approved",
                       "Only a GR-approved restoration hypothesis can be included in a visitor pack",
                       f"Candidate is {r.status}")
    return {"candidate_id": r.id, "capture_id": r.capture_id, "source_mask_version_id": r.source_mask_version_id,
            "object_key": r.object_key, "sha256": r.sha256, "method": r.method, "provider": r.provider,
            "gr_approval_id": gr[-1]["id"], "gr_decided_by": r.decided_by, "label": HYPOTHESIS_LABEL}


def pack_dict(db: Session, p: VisitorPack) -> dict:
    pk = db.execute(select(ExhibitPackage).where(ExhibitPackage.pack_id == p.id)
                    .order_by(ExhibitPackage.created_at.desc())).scalars().all()
    return {"id": p.id, "session_id": p.session_id, "version_no": p.version_no, "status": p.status,
            "content": p.content, "content_hash": p.content_hash, "prepared_by": user_brief(db, p.prepared_by),
            "approved_by": user_brief(db, p.approved_by), "report_version_id": p.report_version_id,
            "twin_id": p.twin_id, "mapping_id": p.mapping_id, "frozen": p.frozen,
            "decisions": review.decisions_for(db, p.id),
            "packages": [{"id": x.id, "status": x.status, "job_id": x.job_id, "manifest_sha256": x.manifest_sha256,
                          "transfer_path": x.transfer_path, "files": len(x.manifest.get("files", [])),
                          "file_roles": sorted({f.get("role") or "" for f in x.manifest.get("files", [])}),
                          "note": x.note, "created_at": x.created_at.isoformat()} for x in pk],
            "created_at": p.created_at.isoformat() if p.created_at else None}


@router.get("/sessions/{session_id}/publication")
def publication_state(session_id: str, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    require(actor, "artifact.read")
    packs = db.execute(select(VisitorPack).where(VisitorPack.session_id == session_id)
                       .order_by(VisitorPack.version_no)).scalars()
    options = [{"candidate_id": r.id, "capture_id": r.capture_id, "sha256": r.sha256,
                "source_mask_version_id": r.source_mask_version_id,
                "candidate_url": f"/api/v1/files/{r.object_key}" if r.object_key else None, "label": HYPOTHESIS_LABEL}
               for r in approved_restorations(db, session_id)]
    return {"prerequisites": prerequisites(db, session_id), "packs": [pack_dict(db, p) for p in packs],
            "restoration_options": options}


def _fill(db: Session, p: VisitorPack, pre: dict) -> None:
    """Build the pack content from the approved record, the validated twin and its crack layer."""
    caps = twin.analysable_captures(db, p.session_id)
    case = wiring.recognizer().case(caps[0].case_id)
    fixture = wiring.recognizer().read_json(case["stages"]["B09_Exhibit_Preparation"]["package"])
    a = artifacts.get_artifact(db, artifacts.get_session(db, p.session_id).artifact_id)
    rv = db.get(ReportVersion, pre["report_version_id"])
    content = {"title": fixture["title"], "story": fixture["story"], "answers": fixture["answers"],
               "accession_number": a.accession_number, "case_id": case["case_id"],
               "source": {"report_version": rv.version_no, "report_content_hash": rv.content_hash,
                          "mapping_outcome": pre["mapping_outcome"]},
               "fallback_answer": {"en": "I can only answer questions about this object's approved record. "
                                         "Please ask a member of the museum staff.",
                                   "ar": "يمكنني الإجابة فقط عن الأسئلة المتعلقة بالسجل المعتمد لهذه القطعة. "
                                         "يرجى سؤال أحد موظفي المتحف."},
               "label": "PROTOTYPE FIXTURE - visitor text prepared from the museum catalog record"}
    p.content, p.content_hash, p.status = content, _hash(content), "draft"
    p.report_version_id, p.twin_id, p.mapping_id = pre["report_version_id"], pre["twin_id"], pre["mapping_id"]


@router.post("/sessions/{session_id}/visitor-packs", status_code=201)
def prepare_pack(session_id: str, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    require(actor, "pack.prepare", subject_type="session", subject_id=session_id)
    s = artifacts.get_session(db, session_id)
    pre = prerequisites(db, s.id)
    waiting = db.execute(select(VisitorPack).where(VisitorPack.session_id == s.id,
                                                   VisitorPack.status == "awaiting_prereqs")).scalars().first()
    if waiting:
        return pack_dict(db, waiting)
    no = (db.execute(select(func.max(VisitorPack.version_no)).where(VisitorPack.session_id == s.id)).scalar() or 0) + 1
    p = VisitorPack(session_id=s.id, version_no=no, prepared_by=actor.id, report_version_id="", twin_id="",
                    mapping_id="", status="awaiting_prereqs", content={"missing": pre["missing"]})
    db.add(p)
    if pre["ok"]:
        _fill(db, p, pre)
    db.flush()
    audit.record(db, action="pack.prepare", actor=actor, subject_type="visitor_pack", subject_id=p.id,
                 detail={"version": no, "status": p.status, "missing": pre["missing"]})
    db.commit()
    return pack_dict(db, p)


def _resume(db: Session, session_id: str) -> list[str]:
    """Fill publication requests that were waiting for prerequisites (order-independent)."""
    pre = prerequisites(db, session_id)
    filled = []
    for p in db.execute(select(VisitorPack).where(VisitorPack.session_id == session_id,
                                                  VisitorPack.status == "awaiting_prereqs")).scalars():
        if pre["ok"]:
            _fill(db, p, pre)
            audit.record(db, action="pack.prerequisites_met", subject_type="visitor_pack", subject_id=p.id)
            filled.append(p.id)
        else:
            p.content = {"missing": pre["missing"]}
    return filled


@events.subscribe("report_approved")
def _after_gc(db: Session, report, version):
    return _resume(db, report.session_id)


@events.subscribe("mapping_completed")
def _after_mapping(db: Session, mapping):
    return _resume(db, mapping.session_id)


@router.post("/visitor-packs/{pack_id}/cancel")
def cancel_pack(pack_id: str, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    """Withdraw a publication request before GP; decided packs stay frozen."""
    require(actor, "pack.prepare", subject_type="visitor_pack", subject_id=pack_id)
    p = _pack(db, pack_id)
    if p.frozen or p.status not in ("awaiting_prereqs", "draft", "pending"):
        raise ApiError(409, "invalid_state", f"Pack is {p.status}")
    prev, p.status, p.frozen = p.status, "cancelled", True
    audit.record(db, action="pack.cancel", actor=actor, subject_type="visitor_pack", subject_id=p.id,
                 detail={"from": prev})
    db.commit()
    return pack_dict(db, p)


class PackEditIn(BaseModel):
    story_en: str | None = None
    story_ar: str | None = None


@router.put("/visitor-packs/{pack_id}")
def edit_pack(pack_id: str, body: PackEditIn, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    require(actor, "pack.prepare", subject_type="visitor_pack", subject_id=pack_id)
    p = _pack(db, pack_id)
    if p.frozen or p.status != "draft":
        raise ApiError(409, "invalid_state", f"Pack is {p.status}")
    c = dict(p.content)
    story = dict(c["story"])
    if body.story_en is not None:
        story["en"] = body.story_en
    if body.story_ar is not None:
        story["ar"] = body.story_ar
    c["story"] = story
    p.content, p.content_hash = c, _hash(c)
    audit.record(db, action="pack.edit", actor=actor, subject_type="visitor_pack", subject_id=p.id)
    db.commit()
    return pack_dict(db, p)


class PackRestorationIn(BaseModel):
    candidate_id: str | None = None


@router.put("/visitor-packs/{pack_id}/restoration")
def set_pack_restoration(pack_id: str, body: PackRestorationIn, actor: Actor = Depends(current_actor),
                         db: Session = Depends(get_db)):
    """Attach (or remove, with candidate_id null) an optional GR-approved restoration hypothesis."""
    require(actor, "pack.prepare", subject_type="visitor_pack", subject_id=pack_id)
    p = _pack(db, pack_id)
    if p.frozen or p.status != "draft":
        raise ApiError(409, "invalid_state", f"Pack is {p.status}")
    if actor.id != p.prepared_by:  # GP stays independent of everyone who shaped the content
        rule = "Only the curator who prepared the visitor pack may change its restoration content."
        log_denial(actor, "pack.prepare", "visitor_pack", p.id, f"Separation of duties: {rule}")
        raise ApiError(403, "separation_of_duties", "Separation of duties violated", rule)
    c = dict(p.content)
    if body.candidate_id:
        try:
            c["restoration"] = _restoration_ref(db, p.session_id, body.candidate_id)
        except ApiError:
            audit.record(db, action="pack.restoration_refused", actor=actor, outcome="denied",
                         subject_type="visitor_pack", subject_id=p.id, detail={"candidate_id": body.candidate_id})
            db.commit()
            raise
    else:
        c.pop("restoration", None)
    p.content, p.content_hash = c, _hash(c)
    audit.record(db, action="pack.restoration_set", actor=actor, subject_type="visitor_pack", subject_id=p.id,
                 detail={"candidate_id": body.candidate_id, "content_hash": p.content_hash})
    db.commit()
    return pack_dict(db, p)


def _pack(db: Session, pack_id: str) -> VisitorPack:
    p = db.execute(select(VisitorPack).where(VisitorPack.id == pack_id).with_for_update()).scalar_one_or_none()
    if not p:
        raise not_found("Visitor pack")
    return p


@router.post("/visitor-packs/{pack_id}/submit")
def submit_pack(pack_id: str, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    require(actor, "pack.prepare", subject_type="visitor_pack", subject_id=pack_id)
    p = _pack(db, pack_id)
    if p.status != "draft":
        raise ApiError(409, "invalid_state", f"Pack is {p.status}")
    p.status = "pending"
    audit.record(db, action="pack.submit", actor=actor, subject_type="visitor_pack", subject_id=p.id)
    db.commit()
    return pack_dict(db, p)


class GpIn(BaseModel):
    decision: str = Field(pattern="^(approve|reject)$")
    reason: str | None = None


@router.post("/visitor-packs/{pack_id}/gp")
def gp_decision(pack_id: str, body: GpIn, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    require(actor, "pack.approve", subject_type="visitor_pack", subject_id=pack_id)
    p = _pack(db, pack_id)
    require_independent(actor, "pack.approve", {p.prepared_by},
                        "The curator who prepared a visitor pack cannot approve it (GP).",
                        subject_type="visitor_pack", subject_id=p.id)
    if p.status != "pending" or p.frozen:
        raise ApiError(409, "invalid_state", f"Pack is {p.status}")
    if body.decision == "reject" and not body.reason:
        raise ApiError(422, "validation_error", "A reason is required when rejecting")
    pre = prerequisites(db, p.session_id)
    if body.decision == "approve" and not pre["ok"]:
        raise ApiError(409, "publication_prerequisites", "Prerequisites changed since the pack was prepared",
                       "; ".join(pre["missing"]))
    ref = p.content.get("restoration")
    if body.decision == "approve" and ref and _restoration_ref(db, p.session_id, ref["candidate_id"])["sha256"] != ref["sha256"]:
        raise ApiError(409, "restoration_not_approved", "The attached restoration hypothesis changed since it was attached")
    p.status = "approved" if body.decision == "approve" else "rejected"
    p.frozen, p.approved_by = True, actor.id if body.decision == "approve" else None
    rec = review.record_decision(db, checkpoint="GP", subject_type="visitor_pack", subject_id=p.id,
                                 decision=body.decision, actor=actor, reason=body.reason,
                                 subject_version=p.version_no, subject_hash=p.content_hash)
    audit.record(db, action="gp.decide", actor=actor, subject_type="visitor_pack", subject_id=p.id,
                 detail={"decision": body.decision, "approval_id": rec.id}, reason=body.reason)
    db.commit()
    return pack_dict(db, p)


@router.post("/visitor-packs/{pack_id}/packages", status_code=202)
def build_package(pack_id: str, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    require(actor, "package.build", subject_type="visitor_pack", subject_id=pack_id)
    p = _pack(db, pack_id)
    if p.status != "approved":
        raise ApiError(409, "gp_missing", "Only GP-approved visitor packs can be packaged for the exhibit")
    t = db.get(twin.Twin, p.twin_id)
    m = db.get(twin.Mapping, p.mapping_id)
    pkg = ExhibitPackage(pack_id=p.id, session_id=p.session_id, built_by=actor.id)
    db.add(pkg)
    db.flush()
    caps = twin.analysable_captures(db, p.session_id)
    job, _ = jobs.enqueue(db, job_type="package_build", subject_type="exhibit_package", subject_id=pkg.id,
                          session_id=p.session_id,
                          payload={"case_id": caps[0].case_id, "pack": p.content, "pack_hash": p.content_hash,
                                   "twin_key": t.object_key, "layer_key": m.layer_key, "mapping_outcome": m.outcome,
                                   "restoration": ({"key": p.content["restoration"]["object_key"],
                                                    "sha256": p.content["restoration"]["sha256"]}
                                                   if p.content.get("restoration") else None),
                                   "output_prefix": f"output/exhibit/{p.session_id}/{pkg.id}"},
                          idempotency_key=f"pkg:{pkg.id}", actor=actor)
    pkg.job_id = job.id
    db.commit()
    return {"package_id": pkg.id, "job": jobs.to_dict(job)}


@jobs.on_result("package_build")
def _ingest_package(db: Session, job, outputs: dict) -> dict:
    """The core signs the manifest (the key never leaves the core) and writes the package
    to the one-way transfer volume read by the offline exhibit."""
    pkg = db.get(ExhibitPackage, job.subject_id)
    store = wiring.object_store()
    files = []
    root = Path(settings.exhibit_transfer_dir) / "packages" / pkg.id
    root.mkdir(parents=True, exist_ok=True)
    for f in outputs["files"]:
        data = store.get(f["key"])
        digest = hashlib.sha256(data).hexdigest()
        if digest != f["sha256"]:
            raise ApiError(422, "contract_violation", f"Hash mismatch for {f['name']}")
        (root / f["name"]).write_bytes(data)
        files.append({"name": f["name"], "sha256": digest, "bytes": len(data), "role": f.get("role")})
    manifest = {"schema": "statuetwin.exhibit-package/v1", "package_id": pkg.id, "pack_id": pkg.pack_id,
                "session_id": pkg.session_id, "built_at": utcnow().isoformat(), "files": files,
                "label": "PROTOTYPE - hologram screen simulation; no hologram hardware is integrated"}
    raw = json.dumps(manifest, sort_keys=True, ensure_ascii=False).encode()
    sig = wiring.signer().sign(raw)
    (root / "manifest.json").write_bytes(raw)
    (root / "manifest.sig").write_text(base64.b64encode(sig).decode())
    (Path(settings.exhibit_transfer_dir) / "publisher_public_key.pem").write_bytes(wiring.signer().public_key_pem())
    tmp = Path(settings.exhibit_transfer_dir) / ".current.tmp"
    tmp.write_text(pkg.id)
    os.replace(tmp, Path(settings.exhibit_transfer_dir) / "CURRENT")  # atomic switch for the exhibit
    pkg.manifest, pkg.manifest_sha256 = manifest, hashlib.sha256(raw).hexdigest()
    pkg.signature_b64, pkg.transfer_path, pkg.status = base64.b64encode(sig).decode(), str(root), "published"
    audit.record(db, action="package.published", subject_type="exhibit_package", subject_id=pkg.id,
                 detail={"manifest_sha256": pkg.manifest_sha256, "files": len(files)})
    return {"package_id": pkg.id, "manifest_sha256": pkg.manifest_sha256}


@jobs.on_failure("package_build")
def _package_failed(db: Session, job):
    pkg = db.get(ExhibitPackage, job.subject_id)
    if pkg:
        pkg.status, pkg.note = "failed", job.error


@router.get("/visitor-packs")
def all_packs(actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    require(actor, "artifact.read")
    return [pack_dict(db, p) for p in db.execute(select(VisitorPack).order_by(VisitorPack.created_at.desc())).scalars()]
