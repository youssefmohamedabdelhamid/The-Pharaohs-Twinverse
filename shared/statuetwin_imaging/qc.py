"""B1 quality control: classical, deterministic checks (no AI).

Verdicts follow the B1 quality-control rules: ``unusable``,
``usable_without_valid_scale`` or ``usable_with_valid_scale``.
The prototype has no ChArUco detector, so a valid scale is never claimed:
an image that passes the other checks is ``usable_without_valid_scale``.
"""
from __future__ import annotations

import io
from dataclasses import dataclass, field, asdict

import numpy as np
from PIL import Image, UnidentifiedImageError

QC_VERSION = "classical-qc@1.0.0"

# Thresholds are configuration, not code paths (Configuration Files tactic).
DEFAULT_THRESHOLDS = {
    "max_bytes": 25 * 1024 * 1024,      # upload limit for the prototype
    "max_side_px": 4096,                # M2 QAS-1 upload limit (4096 x 4096)
    "min_long_side_px": 1200,
    "min_short_side_px": 640,
    "min_sharpness": 25.0,              # variance of the Laplacian on a 1024-px proxy
    "max_clipped_fraction": 0.20,       # share of pixels at 0 or 255
    "min_mean_luma": 35.0,
    "max_mean_luma": 225.0,
}

ALLOWED_FORMATS = {"PNG": "image/png", "JPEG": "image/jpeg", "TIFF": "image/tiff"}


@dataclass
class QCResult:
    verdict: str
    width: int = 0
    height: int = 0
    format: str | None = None
    sharpness: float | None = None
    mean_luma: float | None = None
    clipped_fraction: float | None = None
    scale_status: str = "no_valid_scale"
    reasons: list[str] = field(default_factory=list)
    checker_version: str = QC_VERSION

    def to_dict(self) -> dict:
        return asdict(self)


class InvalidImage(ValueError):
    """Raised for content that is not a decodable image of an allowed type."""


def sniff_format(data: bytes) -> str:
    """Identify the format by decoding the content, not by the file extension."""
    try:
        with Image.open(io.BytesIO(data)) as im:
            fmt = im.format
            im.verify()
    except (UnidentifiedImageError, OSError, SyntaxError) as exc:
        raise InvalidImage("The file is not a readable image.") from exc
    if fmt not in ALLOWED_FORMATS:
        raise InvalidImage(f"Unsupported image format {fmt!r}; use PNG, JPEG or TIFF.")
    return fmt


def laplacian_variance(gray: np.ndarray) -> float:
    g = gray.astype(np.float64)
    lap = (-4 * g[1:-1, 1:-1] + g[:-2, 1:-1] + g[2:, 1:-1] + g[1:-1, :-2] + g[1:-1, 2:])
    return float(lap.var())


def assess(data: bytes, thresholds: dict | None = None) -> QCResult:
    t = {**DEFAULT_THRESHOLDS, **(thresholds or {})}
    if len(data) > t["max_bytes"]:
        return QCResult(verdict="unusable", reasons=[f"File larger than {t['max_bytes'] // (1024 * 1024)} MB."])
    try:
        fmt = sniff_format(data)
    except InvalidImage as exc:
        return QCResult(verdict="unusable", reasons=[str(exc)])
    im = Image.open(io.BytesIO(data))
    w, h = im.size
    res = QCResult(verdict="usable_without_valid_scale", width=w, height=h, format=fmt)
    if max(w, h) > t["max_side_px"]:
        res.reasons.append(f"Image exceeds the {t['max_side_px']} px upload limit.")
    if max(w, h) < t["min_long_side_px"] or min(w, h) < t["min_short_side_px"]:
        res.reasons.append(
            f"Resolution {w}x{h} px is below the minimum "
            f"({t['min_long_side_px']} px long side, {t['min_short_side_px']} px short side); thin cracks would vanish."
        )
    gray = np.asarray(im.convert("L"))
    proxy = Image.fromarray(gray)
    if max(w, h) > 1024:
        proxy.thumbnail((1024, 1024), Image.BILINEAR)
    else:
        # Low-resolution inputs are measured at their native size.
        pass
    pg = np.asarray(proxy)
    res.sharpness = round(laplacian_variance(pg), 2)
    res.mean_luma = round(float(gray.mean()), 2)
    res.clipped_fraction = round(float(((gray <= 2) | (gray >= 253)).mean()), 4)
    if res.sharpness < t["min_sharpness"]:
        res.reasons.append(f"Image is blurred (sharpness {res.sharpness} < {t['min_sharpness']}).")
    if res.mean_luma < t["min_mean_luma"]:
        res.reasons.append("Image is under-exposed.")
    if res.mean_luma > t["max_mean_luma"]:
        res.reasons.append("Image is over-exposed.")
    if res.clipped_fraction > t["max_clipped_fraction"]:
        res.reasons.append("Too many clipped pixels.")
    if res.reasons:
        res.verdict = "unusable"
    else:
        res.reasons.append("No calibration target detected: measurements will stay in pixels (NOT CALIBRATED).")
    return res
