from __future__ import annotations

import io

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ...db import get_db
from ...kernel import events
from ...kernel.errors import ApiError, not_found
from ..artifacts import api as artifacts
from ..audit import api as audit
from ..auth.api import Actor, current_actor, require, require_independent, user_brief
from ..jobs import api as jobs
from ..review import api as review
from ..twin import api as twin
from . import api
from .models import CorpusSource, Report, ReportVersion

router = APIRouter(tags=["conservation reports & GC (B7)"])


def report_dict(db: Session, r: Report) -> dict:
    vs = db.execute(select(ReportVersion).where(ReportVersion.report_id == r.id)
                    .order_by(ReportVersion.version_no)).scalars().all()
    return {"id": r.id, "session_id": r.session_id, "requested_by": user_brief(db, r.requested_by),
            "language": r.language, "current_approved_version_id": r.current_approved_version_id,
            "versions": [{**api.version_dict(v), "last_editor": user_brief(db, v.last_editor_id),
                          "decisions": review.decisions_for(db, v.id)} for v in vs],
            "created_at": r.created_at.isoformat() if r.created_at else None}


@router.post("/sessions/{session_id}/reports", status_code=202)
def request_report(session_id: str, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    require(actor, "report.draft", subject_type="session", subject_id=session_id)
    s = artifacts.get_session(db, session_id)
    if twin.masks_validated(db, s.id) is None:
        raise ApiError(409, "gf_missing", "Reports need GF-validated masks for every analysed photograph",
                       "3D reconstruction is NOT required for reporting; only GF-validated evidence is.")
    evidence = api.build_evidence(db, s.id)
    r = Report(session_id=s.id, requested_by=actor.id)
    db.add(r)
    db.flush()
    v = ReportVersion(report_id=r.id, version_no=1, status="drafting", evidence=evidence)
    db.add(v)
    db.flush()
    job, _ = jobs.enqueue(db, job_type="report_draft", subject_type="report_version", subject_id=v.id, session_id=s.id,
                          payload={"evidence": evidence, "language": "en"}, idempotency_key=f"draft:{v.id}",
                          actor=actor)
    v.job_id = job.id
    db.commit()
    return {"report": report_dict(db, r), "job": jobs.to_dict(job)}


@jobs.on_result("report_draft")
def _ingest_draft(db: Session, job, outputs: dict) -> dict:
    v = db.get(ReportVersion, job.subject_id)
    claims = api.verify_claims(outputs.get("claims", []), v.evidence)
    v.claims = claims
    v.unsupported_count = sum(1 for c in claims if c["support"] != "supported")
    v.content_hash = api.content_hash(claims)
    v.status = "draft"
    v.note = f"Drafted by {outputs.get('provider')}"
    return {"report_version_id": v.id, "claims": len(claims), "unsupported": v.unsupported_count}


@router.get("/sessions/{session_id}/reports")
def list_reports(session_id: str, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    require(actor, "records.browse")
    return [report_dict(db, r) for r in db.execute(select(Report).where(Report.session_id == session_id)
                                                   .order_by(Report.created_at)).scalars()]


@router.get("/reports")
def all_reports(actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    require(actor, "records.browse")
    return [report_dict(db, r) for r in db.execute(select(Report).order_by(Report.created_at.desc())).scalars()]


@router.get("/reports/{report_id}")
def get_report(report_id: str, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    require(actor, "records.browse")
    r = db.get(Report, report_id)
    if not r:
        raise not_found("Report")
    return report_dict(db, r)


class EditIn(BaseModel):
    base_version_no: int
    claims: list[dict]


@router.post("/reports/{report_id}/versions", status_code=201)
def edit_report(report_id: str, body: EditIn, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    """Editing creates a new version; edited claims are re-verified (S16)."""
    require(actor, "report.draft", subject_type="report", subject_id=report_id)
    r = db.get(Report, report_id)
    if not r:
        raise not_found("Report")
    last = db.execute(select(ReportVersion).where(ReportVersion.report_id == r.id)
                      .order_by(ReportVersion.version_no.desc()).limit(1)).scalar_one()
    if body.base_version_no != last.version_no:
        raise ApiError(409, "version_conflict", f"Edit is based on v{body.base_version_no}; latest is v{last.version_no}")
    if last.status in ("drafting", "pending"):
        raise ApiError(409, "invalid_state", f"Version v{last.version_no} is {last.status}")
    cleaned = [{k: c.get(k) for k in ("id", "kind", "text", "citations")} for c in body.claims]
    claims = api.verify_claims(cleaned, last.evidence)
    old = [(c.get("kind"), c.get("text"), tuple(c.get("citations") or [])) for c in last.claims]
    new = [(c.get("kind"), c.get("text"), tuple(c.get("citations") or [])) for c in claims]
    v = ReportVersion(report_id=r.id, version_no=last.version_no + 1, parent_id=last.id, status="draft",
                      claims=claims, evidence=last.evidence, last_editor_id=actor.id, substantive_edit=old != new,
                      unsupported_count=sum(1 for c in claims if c["support"] != "supported"),
                      content_hash=api.content_hash(claims))
    db.add(v)
    db.flush()
    audit.record(db, action="report.edit", actor=actor, subject_type="report_version", subject_id=v.id,
                 detail={"from": last.version_no, "to": v.version_no, "substantive": v.substantive_edit,
                         "unsupported": v.unsupported_count})
    db.commit()
    return report_dict(db, r)


@router.post("/reports/{report_id}/evidence-refresh", status_code=202)
def refresh_evidence(report_id: str, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    """New evidence (for example a crack layer that finished after approval) never changes an
    approved version: it opens a new version that is drafted again and needs its own GC decision."""
    require(actor, "report.draft", subject_type="report", subject_id=report_id)
    r = db.get(Report, report_id)
    if not r:
        raise not_found("Report")
    last = db.execute(select(ReportVersion).where(ReportVersion.report_id == r.id)
                      .order_by(ReportVersion.version_no.desc()).limit(1)).scalar_one()
    if last.status in ("drafting", "pending"):
        raise ApiError(409, "invalid_state", f"Version v{last.version_no} is {last.status}")
    evidence = api.build_evidence(db, r.session_id)
    if evidence["items"] == last.evidence.get("items"):
        raise ApiError(409, "no_new_evidence", "The evidence has not changed since the latest version")
    v = ReportVersion(report_id=r.id, version_no=last.version_no + 1, parent_id=last.id, status="drafting",
                      evidence=evidence, last_editor_id=actor.id, substantive_edit=True)
    db.add(v)
    db.flush()
    job, _ = jobs.enqueue(db, job_type="report_draft", subject_type="report_version", subject_id=v.id,
                          session_id=r.session_id, payload={"evidence": evidence, "language": r.language or "en"},
                          idempotency_key=f"draft:{v.id}", actor=actor)
    v.job_id = job.id
    audit.record(db, action="report.evidence_refresh", actor=actor, subject_type="report_version", subject_id=v.id,
                 detail={"from": last.version_no, "to": v.version_no, "mapping_included": evidence["mapping_included"]})
    db.commit()
    return {"report": report_dict(db, r), "job": jobs.to_dict(job)}


@router.post("/reports/{report_id}/versions/{version_no}/submit")
def submit(report_id: str, version_no: int, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    require(actor, "report.draft", subject_type="report", subject_id=report_id)
    v = _version(db, report_id, version_no)
    if v.status != "draft":
        raise ApiError(409, "invalid_state", f"Version is {v.status}")
    if v.unsupported_count:
        raise ApiError(409, "unsupported_claims", f"{v.unsupported_count} claim(s) lack support",
                       "Cite evidence, or replace the claim with an 'examination required' statement.")
    v.status = "pending"
    audit.record(db, action="report.submit", actor=actor, subject_type="report_version", subject_id=v.id)
    db.commit()
    return api.version_dict(v)


def _version(db, report_id, version_no) -> ReportVersion:
    v = db.execute(select(ReportVersion).where(ReportVersion.report_id == report_id,
                                               ReportVersion.version_no == version_no)
                   .with_for_update()).scalar_one_or_none()
    if not v:
        raise not_found("Report version")
    return v


class DecisionIn(BaseModel):
    decision: str = Field(pattern="^(approve|reject)$")
    reason: str | None = None


@router.post("/reports/{report_id}/versions/{version_no}/decision")
def gc_decision(report_id: str, version_no: int, body: DecisionIn, actor: Actor = Depends(current_actor),
                db: Session = Depends(get_db)):
    """GC: a Lead Conservator who is neither the author nor the last substantive editor."""
    require(actor, "report.approve", subject_type="report", subject_id=report_id)
    r = db.get(Report, report_id)
    if not r:
        raise not_found("Report")
    v = _version(db, report_id, version_no)
    editors = {r.requested_by}
    for pv in db.execute(select(ReportVersion).where(ReportVersion.report_id == r.id,
                                                     ReportVersion.version_no <= version_no)).scalars():
        if pv.substantive_edit:
            editors.add(pv.last_editor_id)
    require_independent(actor, "report.approve", editors,
                        "The report author and substantive editors cannot approve it (GC).",
                        subject_type="report_version", subject_id=v.id)
    if v.frozen or v.status != "pending":
        audit.record(db, action="gc.decide", actor=actor, outcome="denied", subject_type="report_version",
                     subject_id=v.id, reason=f"version is {v.status}")
        db.commit()
        raise ApiError(409, "frozen" if v.frozen else "invalid_state", f"Report version is {v.status}")
    if body.decision == "reject" and not body.reason:
        raise ApiError(422, "validation_error", "A reason is required when rejecting")
    if v.unsupported_count:
        raise ApiError(409, "unsupported_claims", "GC precondition failed: unsupported claims remain")
    v.status = "approved" if body.decision == "approve" else "rejected"
    v.frozen = True
    rec = review.record_decision(db, checkpoint="GC", subject_type="report_version", subject_id=v.id,
                                 decision=body.decision, actor=actor, reason=body.reason, subject_version=v.version_no,
                                 subject_hash=v.content_hash)
    prev = r.current_approved_version_id
    if body.decision == "approve":
        r.current_approved_version_id = v.id
        s = artifacts.get_session(db, r.session_id)
        s.status = "record_approved"
        db.flush()
        events.publish(db, "report_approved", report=r, version=v)
    audit.record(db, action="gc.decide", actor=actor, subject_type="report_version", subject_id=v.id,
                 detail={"decision": body.decision, "approval_id": rec.id, "superseded": prev,
                         "content_hash": v.content_hash}, reason=body.reason)
    db.commit()
    return report_dict(db, r)


@router.get("/reports/{report_id}/versions/{version_no}/export.pdf")
def export_pdf(report_id: str, version_no: int, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    require(actor, "report.export", subject_type="report", subject_id=report_id)
    r = db.get(Report, report_id)
    if not r:
        raise not_found("Report")
    v = db.execute(select(ReportVersion).where(ReportVersion.report_id == r.id,
                                               ReportVersion.version_no == version_no)).scalar_one_or_none()
    if not v or v.status != "approved":
        raise ApiError(409, "not_approved", "Only GC-approved report versions can be exported")
    s = artifacts.get_session(db, r.session_id)
    a = artifacts.get_artifact(db, s.artifact_id)
    if "researcher" in actor.roles and not ({"lead_conservator", "curator"} & set(actor.roles)) \
            and a.data_classification == "restricted":
        from ..auth.api import log_denial
        log_denial(actor, "report.export", "report", r.id, "Data-rights restriction on the artifact")
        raise ApiError(403, "data_rights", "This artifact's data rights do not permit researcher export")
    pdf = _render_pdf(db, a, s, r, v)
    audit.record(db, action="report.export", actor=actor, subject_type="report_version", subject_id=v.id)
    db.commit()
    return Response(pdf, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="report_{a.accession_number}_v{v.version_no}.pdf"'})


def _render_pdf(db, a, s, r, v) -> bytes:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    from reportlab.lib import colors

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, title=f"Condition report {a.accession_number}")
    st = getSampleStyleSheet()
    els = [Paragraph(f"Condition report — {a.title}", st["Title"]),
           Paragraph(f"Accession {a.accession_number} · session {s.label} (epoch {s.epoch_no}) · version v{v.version_no}"
                     f" · content hash {v.content_hash[:16]}…", st["Normal"]), Spacer(1, 8)]
    groups = [("Verified facts", ("fact",)), ("Measurements (image-plane and twin surface)", ("measurement",)),
              ("Interpretation", ("interpretation", "examination_required")), ("Limitations", ("limitation",))]
    ev = {i["id"]: i for i in v.evidence.get("items", [])}
    for title, kinds in groups:
        cs = [c for c in v.claims if c.get("kind") in kinds]
        if not cs:
            continue
        els.append(Paragraph(title, st["Heading2"]))
        for c in cs:
            cites = ", ".join(f"[{x}]" for x in c.get("citations", []))
            els.append(Paragraph(f"{c['text']} {cites}", st["BodyText"]))
    els.append(Paragraph("Evidence cited", st["Heading2"]))
    rows = [["ID", "Evidence", "Value", "Source"]] + [[i["id"], i["label"], i["value"][:60], i["source"][:50]]
                                                      for i in v.evidence.get("items", [])]
    t = Table(rows, colWidths=[30, 150, 170, 150])
    t.setStyle(TableStyle([("FONTSIZE", (0, 0), (-1, -1), 7), ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
                           ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f1b2d")),
                           ("TEXTCOLOR", (0, 0), (-1, 0), colors.white)]))
    els += [t, Spacer(1, 8), Paragraph("Approval (GC)", st["Heading2"])]
    for d in review.decisions_for(db, v.id):
        u = user_brief(db, d["actor_id"])
        els.append(Paragraph(f"{d['checkpoint']} {d['decision']} by {u['display_name'] if u else d['actor_id']} "
                             f"({', '.join(d['actor_roles'])}) at {d['at']}", st["BodyText"]))
    els += [Spacer(1, 8), Paragraph(api.DISCLAIMER, st["Italic"])]
    doc.build(els)
    return buf.getvalue()


# ---------------------------------------------------------------- knowledge corpus (FR-18)
@router.get("/corpus")
def corpus(actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    require(actor, "records.browse") if not actor.has("corpus.manage") else None
    return [{"id": c.id, "ref_key": c.ref_key, "citation": c.citation, "url": c.url, "licence": c.licence,
             "topic": c.topic, "passage": c.passage, "passage_kind": c.passage_kind, "verified": c.verified,
             "verified_by": c.verified_by, "note": c.note}
            for c in db.execute(select(CorpusSource).order_by(CorpusSource.ref_key)).scalars()]


class VerifyIn(BaseModel):
    verified: bool
    note: str | None = None


@router.post("/corpus/{source_id}/verification")
def verify_source(source_id: str, body: VerifyIn, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    require(actor, "corpus.manage", subject_type="corpus_source", subject_id=source_id)
    c = db.get(CorpusSource, source_id)
    if not c:
        raise not_found("Source")
    c.verified, c.verified_by, c.note = body.verified, actor.id if body.verified else None, body.note or c.note
    audit.record(db, action="corpus.verify", actor=actor, subject_type="corpus_source", subject_id=c.id,
                 detail={"verified": body.verified}, reason=body.note)
    db.commit()
    return {"id": c.id, "verified": c.verified}
