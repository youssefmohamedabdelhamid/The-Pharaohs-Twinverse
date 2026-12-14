"""Idempotent demo seed: fictional demo accounts (one per role, plus second reviewers so that
separation of duties can be demonstrated), the six demonstration artifacts from the fixture
manifest with one open inspection session each, and the M1 reference list as the admitted
conservation corpus (passages UNVERIFIED until an administrator verifies them)."""
from __future__ import annotations

import logging

from sqlalchemy import select, text

from . import wiring
from .config import settings
from .db import session_scope
from .kernel.security import hash_password
from .modules.artifacts.models import Artifact, InspectionSession
from .modules.audit import api as audit
from .modules.auth.models import User
from .modules.reports.models import CorpusSource

log = logging.getLogger("statuetwin.seed")

# Fictional demo personas. They are NOT the project team members.
DEMO_USERS = [
    ("ft.demo", "Demo Field Technician", ["field_technician"], "Field Technician", {}),
    ("co.demo", "Demo Conservator A", ["conservator"], "Conservator", {"trained_reviewer": True}),
    ("co2.demo", "Demo Conservator B", ["conservator"], "Conservator", {"trained_reviewer": True}),
    ("lc.demo", "Demo Lead Conservator A", ["lead_conservator"], "Lead Conservator",
     {"trained_reviewer": True, "professional_conservator": True}),
    ("lc2.demo", "Demo Lead Conservator B", ["lead_conservator"], "Lead Conservator",
     {"trained_reviewer": True, "professional_conservator": True}),
    ("mc.demo", "Demo Curator A", ["curator"], "Museum Curator", {}),
    ("mc2.demo", "Demo Curator B", ["curator"], "Museum Curator", {}),
    ("re.demo", "Demo Researcher", ["researcher"], "Researcher", {}),
    ("ml.demo", "Demo ML Engineer", ["ml_engineer"], "ML Engineer / Annotator", {}),
    ("admin.demo", "Demo Administrator", ["admin"], "Administrator", {}),
]

# Milestone 1 reference list (IEEE). Passages are short team paraphrases, marked unverified:
# an administrator must check each one against the source before reports may cite it.
CORPUS = [
    ("ICOMOS-ISCS-2008", "V. Verges-Belmin, Ed., Illustrated Glossary on Stone Deterioration Patterns. ICOMOS, 2008.",
     "https://openarchive.icomos.org/434/", "terminology",
     "Team paraphrase: the glossary defines crack and fissure terminology for stone and recommends describing "
     "patterns consistently before any interpretation of cause."),
    ("NPS-MH-CH8", "U.S. National Park Service, Museum Handbook, Part I, Chapter 8: Conservation Treatment, 2012.",
     "https://home.nps.gov/subjects/museums/upload/MHI_Ch8_ConservationTreatment.pdf", "treatment ethics",
     "Team paraphrase: treatment decisions are made by qualified conservators and must be documented; "
     "examination precedes treatment."),
    ("NPS-MH-APPP", "U.S. National Park Service, Museum Handbook, Part I, Appendix P: Curatorial Care of Ceramic, "
     "Glass, and Stone Objects, 2000.", "https://www.nps.gov/subjects/museums/upload/MHI_AppP_CeramicGlassStoneObjects.pdf",
     "stone care", "Team paraphrase: stone objects can be damaged by handling, vibration and environment; "
     "condition changes should be recorded over time."),
    ("CCI-PCG", "Canadian Conservation Institute, Preventive Conservation Guidelines for Collections.",
     "https://www.canada.ca/en/conservation-institute/services/preventive-conservation/guidelines-collections.html",
     "preventive conservation", "Team paraphrase: preventive measures and monitoring reduce risk to collections."),
    ("CCI-NOTES", "Canadian Conservation Institute, Canadian Conservation Institute Notes.",
     "https://www.canada.ca/en/conservation-institute/services/conservation-preservation-publications/"
     "canadian-conservation-institute-notes.html", "care notes",
     "Team paraphrase: practical care notes for collection materials, including stone."),
    ("WAM-CCC-2017", "Western Australian Museum, Conservation and Care of Collections, rev. ed., 2017.",
     "https://manual.museum.wa.gov.au/conservation-and-care-collections-2017/index.html", "care of collections",
     "Team paraphrase: condition reporting records observed damage factually with location and extent."),
    ("JO-2020", "Y. H. Jo et al., Noncontact restoration of missing parts of stone Buddha statue based on "
     "three-dimensional virtual modeling and assembly simulation, Heritage Science, 8, 103, 2020, "
     "doi:10.1186/s40494-020-00450-8.", "https://www.nature.com/articles/s40494-020-00450-8", "virtual restoration",
     "Team paraphrase: virtual restoration proposals are hypotheses that support, but do not replace, "
     "conservator judgement."),
]


def seed() -> dict:
    stats = {"users": 0, "artifacts": 0, "sessions": 0, "corpus": 0}
    with session_scope() as db:
        db.execute(text("SELECT pg_advisory_xact_lock(424243)"))  # several API processes may start together
        for username, name, roles, position, quals in DEMO_USERS:
            if db.execute(select(User).where(User.username == username)).scalar_one_or_none():
                continue
            db.add(User(username=username, display_name=name, password_hash=hash_password(settings.demo_password),
                        roles=roles, position=position, qualifications=quals))
            stats["users"] += 1
        for ref, cit, url, topic, passage in CORPUS:
            if db.execute(select(CorpusSource).where(CorpusSource.ref_key == ref)).scalar_one_or_none():
                continue
            db.add(CorpusSource(ref_key=ref, citation=cit, url=url, topic=topic, passage=passage,
                                licence="Cited reference (no text reproduced)", passage_kind="team paraphrase",
                                verified=False, note="Unverified until an administrator checks it against the source."))
            stats["corpus"] += 1
        db.flush()
        curator = db.execute(select(User).where(User.username == "mc.demo")).scalar_one()
        for case in wiring.recognizer().cases():
            a_in = case["artifact"]
            a = db.execute(select(Artifact).where(Artifact.accession_number == a_in["accession_number"])) \
                .scalar_one_or_none()
            if not a:
                a = Artifact(accession_number=a_in["accession_number"], title=a_in["title"], title_ar=a_in.get("title_ar"),
                             object_type="Statue", catalog_material=a_in.get("medium"),
                             collection=f"{case['source']['provider']} - {a_in.get('department', '')}",
                             object_date=a_in.get("object_date"),
                             description=(f"Demonstration artifact (case {case['case_id']}). Catalog data from "
                                          f"{case['source']['object_url']}."),
                             data_classification="restricted" if case["case_id"] == "4" else "public",
                             licence=case["source"]["license"],
                             usage_permissions=("Demo setting: treated as institution-restricted to demonstrate the "
                                                "data-rights rules." if case["case_id"] == "4"
                                                else "Public-domain image (CC0); prototype demonstration only."),
                             source_url=case["source"]["object_url"], created_by=curator.id)
                db.add(a)
                db.flush()
                stats["artifacts"] += 1
                audit.record(db, action="artifact.create", actor=None, subject_type="artifact", subject_id=a.id,
                             detail={"seed": True, "case_id": case["case_id"]})
            if not db.execute(select(InspectionSession).where(InspectionSession.artifact_id == a.id)).first():
                db.add(InspectionSession(artifact_id=a.id, label="Epoch 1 - demo inspection", epoch_no=1,
                                         created_by=curator.id))
                stats["sessions"] += 1
    log.info("seed: %s", stats)
    return stats
