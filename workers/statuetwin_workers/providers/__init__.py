"""Provider interfaces (pluggable AI/3D/knowledge providers) and the provider registry.

Handlers depend only on these interfaces. The prototype registers fixture providers that
return prepared outputs for recognized demonstration cases; a production provider (for
example the crack-segmentation model selected by the pre-registered evaluation) would be
added as another class implementing the same interface and selected through PROVIDER_*.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Protocol


class ProviderError(Exception):
    retryable = True


class UnsupportedInput(ProviderError):
    """The provider has no output for this input. Never retried."""
    retryable = False


@dataclass
class Artefact:
    name: str
    data: bytes
    content_type: str


class ICrackSegmenter(Protocol):
    name: str
    version: str
    def segment(self, case_id: str, image_sha256: str) -> dict: ...   # mask, overlay, confidence, mean


class IRestorer(Protocol):
    name: str
    version: str
    def restore(self, case_id: str, image_sha256: str, mask_png: bytes) -> dict: ...  # GF-validated mask


class ITwinProvider(Protocol):
    name: str
    version: str
    def import_twin(self, case_id: str) -> dict: ...


class ICrackMapper(Protocol):
    name: str
    version: str
    def map_cracks(self, case_id: str, twin_geometry_sha256: str) -> dict: ...


class IReportDrafter(Protocol):
    name: str
    version: str
    def draft(self, evidence: dict, language: str) -> list[dict]: ...


class INarrationProvider(Protocol):
    name: str
    version: str
    def narration(self, case_id: str) -> list[Artefact]: ...


def get(kind: str):
    """Registry lookup. PROVIDER_<KIND>=fixture is the only option registered in the prototype."""
    from . import fixture, template_drafter

    choice = os.environ.get(f"PROVIDER_{kind.upper()}", "fixture")
    table = {
        ("segmenter", "fixture"): fixture.FixtureCrackSegmenter,
        ("restorer", "fixture"): fixture.FixtureRestorer,
        ("twin", "fixture"): fixture.FixtureTwinProvider,
        ("mapper", "fixture"): fixture.FixtureCrackMapper,
        ("drafter", "fixture"): template_drafter.TemplateReportDrafter,
        ("narration", "fixture"): fixture.FixtureNarration,
    }
    cls = table.get((kind, choice))
    if not cls:
        raise ProviderError(f"No registered provider '{choice}' for {kind}")
    return cls()
