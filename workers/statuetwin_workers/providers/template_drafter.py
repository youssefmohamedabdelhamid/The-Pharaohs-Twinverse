"""Deterministic report drafter (no language model). It turns the evidence bundle into typed
claims and abstains ("examination required") wherever no verified source supports an
interpretation. The core re-verifies every claim (cite-or-abstain), so this provider is
replaceable by a retrieval-augmented LLM drafter without changing the GC rules."""
from __future__ import annotations


class TemplateReportDrafter:
    name, version = "template-report-drafter", "1.0.0"

    def draft(self, evidence: dict, language: str = "en") -> list[dict]:
        claims: list[dict] = []

        def add(kind, text, cites):
            claims.append({"id": f"C{len(claims) + 1}", "kind": kind, "text": text, "citations": cites})

        for i in evidence.get("items", []):
            if i["kind"] == "catalog":
                add("fact", f"{i['label']}: {i['value']}.", [i["id"]])
            elif i["kind"] == "provenance":
                add("fact", f"{i['label']} recorded with {i['value']}.", [i["id"]])
            elif i["kind"] == "measurement":
                basis = "twin surface" if i["label"].startswith("Twin-surface") else "image-plane"
                add("measurement", f"{i['label']}: {i['value']} ({basis}).", [i["id"]])
            elif i["kind"] == "validation":
                add("fact", f"{i['label']}: {i['value']}.", [i["id"]])
            elif i["kind"] == "mapping":
                add("fact", f"3D crack mapping outcome on the documentation twin: {i['value']} (prototype fixture).",
                    [i["id"]])
            elif i["kind"] == "assessment":
                add("fact", f"Condition severity: {i['value']}.", [i["id"]])
        terms = [c for c in evidence.get("corpus", []) if c.get("verified") and c.get("topic") == "terminology"]
        if terms:
            add("interpretation", "The recorded features are described as cracks following the cited stone "
                "deterioration terminology; this describes appearance only, not cause.", [terms[0]["id"]])
        add("examination_required", "Cause, depth and activity of the recorded cracks cannot be established from "
            "photographs; examination by a professional conservator is required.", [])
        add("limitation", "Image-plane measurements are pixel values, NOT CALIBRATED; no valid metric scale was "
            "available.", [])
        if any(i["kind"] == "measurement" and i["label"].startswith("Twin-surface") for i in evidence.get("items", [])):
            add("limitation", "Twin-surface values in mm are SIMULATED from a fixture scale (catalog height and "
                "photograph) on a relief proxy; they are not scientific measurements.", [])
        add("limitation", "AI outputs in this prototype are prepared fixtures, not results of a trained model. "
            "Restoration candidates are excluded from this record.", [])
        return claims
