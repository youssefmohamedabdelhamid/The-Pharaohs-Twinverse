"""B4 image-plane crack measurement from a binary mask (classical, deterministic).

Values are in pixels unless a valid ground sampling distance (mm/px) is given.
Without a valid scale every value carries ``calibrated = False`` and the unit
``px`` / ``px^2``; the UI shows NOT CALIBRATED. No severity grade is computed.
"""
from __future__ import annotations

import math

import numpy as np
from scipy import ndimage as ndi
from skimage.morphology import skeletonize

MEASUREMENT_VERSION = "classical-measure@1.0.0"


def _skeleton_length(skel: np.ndarray) -> float:
    """Length of an 8-connected skeleton: orthogonal steps count 1, diagonal sqrt(2)."""
    s = skel.astype(bool)
    if not s.any():
        return 0.0
    orth = (s[:, :-1] & s[:, 1:]).sum() + (s[:-1, :] & s[1:, :]).sum()
    diag = (s[:-1, :-1] & s[1:, 1:]).sum() + (s[:-1, 1:] & s[1:, :-1]).sum()
    return float(orth + math.sqrt(2) * diag)


def measure_mask(mask: np.ndarray, gsd_mm_per_px: float | None = None,
                 assessed_region_px: int | None = None) -> dict:
    m = np.asarray(mask) > 0
    total = int(m.size if assessed_region_px is None else assessed_region_px)
    area_px = int(m.sum())
    labels, n = ndi.label(m, structure=np.ones((3, 3)))
    skel = skeletonize(m) if area_px else np.zeros_like(m)
    length_px = _skeleton_length(skel)
    if area_px:
        dist = ndi.distance_transform_edt(m)
        widths = 2.0 * dist[skel] if skel.any() else np.array([0.0])
        mean_w = float(widths.mean())
        max_w = float(widths.max())
    else:
        mean_w = max_w = 0.0
    calibrated = gsd_mm_per_px is not None and gsd_mm_per_px > 0
    k = gsd_mm_per_px if calibrated else 1.0
    unit, unit2 = ("mm", "mm²") if calibrated else ("px", "px²")
    return {
        "method": MEASUREMENT_VERSION,
        "calibrated": bool(calibrated),
        "calibration_status": "CALIBRATED" if calibrated else "NOT CALIBRATED",
        "basis": "image-plane",
        "crack_instances": int(n),
        "length": {"value": round(length_px * k, 2), "unit": unit},
        "mean_width": {"value": round(mean_w * k, 2), "unit": unit},
        "max_width": {"value": round(max_w * k, 2), "unit": unit},
        "area": {"value": round(area_px * k * k, 2), "unit": unit2},
        "affected_percent_of_image": round(100.0 * area_px / max(total, 1), 4),
        "affected_percent_note": "Denominator is the whole image (prototype demonstration), not the statue surface.",
        "severity": "Not Assessed",
    }


SURFACE_VERSION = "fixture-twin-surface-measure@1.0.0"
SIMULATED_LABEL = ("SIMULATED - fixture-based twin-surface values: the scale comes from the catalog height and the "
                   "photograph, not from a calibrated scan. Not a scientific measurement.")


def _u(*terms: float) -> float:
    return round(math.sqrt(sum(t * t for t in terms)), 2)


def measure_twin_surface(mask: np.ndarray, mm_per_px: float, scale_rel_uncertainty: float,
                         mapping_error_px: float, mapped_rows: int | None = None) -> dict:
    """Deterministic twin-surface crack measurement from a crack layer (prototype fixture).

    ``mask`` is the union of the GF-validated masks that the crack layer was built from.
    ``mapped_rows`` limits the measurement to image rows ``< mapped_rows`` (Partial mapping);
    regions outside the mapped part are counted, never measured. Lengths and widths are in mm,
    using the fixture scale; the standard uncertainty (k = 1) combines the relative scale
    uncertainty, the mapping error at both crack ends (length) or edges (width) and half a pixel.
    """
    full = np.asarray(mask) > 0
    m = full.copy()
    if mapped_rows is not None:
        m[int(mapped_rows):, :] = False
    s, rel, e = float(mm_per_px), float(scale_rel_uncertainty), float(mapping_error_px)
    labels, n = ndi.label(m, structure=np.ones((3, 3)))
    full_labels, n_full = ndi.label(full, structure=np.ones((3, 3)))
    unmapped = sum(1 for i in range(1, n_full + 1) if not m[full_labels == i].any())
    regions = []
    for i in range(1, n + 1):
        r = labels == i
        skel = skeletonize(r)
        lpx = _skeleton_length(skel)
        if lpx == 0:
            lpx = 1.0
        dist = ndi.distance_transform_edt(r)
        w = 2.0 * dist[skel] if skel.any() else np.array([1.0])
        mw, xw = float(w.mean()), float(w.max())
        ys, xs = np.nonzero(r)
        regions.append({
            "region": i, "bbox_px": [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())],
            "length_mm": round(lpx * s, 2), "length_uncertainty_mm": _u(lpx * s * rel, 2 * e * s, 0.5 * s),
            "mean_width_mm": round(mw * s, 2), "max_width_mm": round(xw * s, 2),
            "width_uncertainty_mm": _u(mw * s * rel, e * s, 0.5 * s),
        })
    total = sum(r["length_mm"] for r in regions)
    return {
        "method": SURFACE_VERSION, "basis": "twin_surface", "simulated": True, "label": SIMULATED_LABEL,
        "calibration_status": "SIMULATED SCALE", "unit": "mm", "coverage_factor_k": 1,
        "mapped_regions": len(regions), "unmapped_regions": int(unmapped),
        "length_mm": round(total, 2),
        # The scale error is common to all regions (added linearly); end-point errors are independent.
        "length_uncertainty_mm": _u(total * rel, *[t for _ in regions for t in (2 * e * s, 0.5 * s)]) if regions else 0.0,
        "max_width_mm": max((r["max_width_mm"] for r in regions), default=0.0),
        "mean_width_mm": round(sum(r["mean_width_mm"] for r in regions) / len(regions), 2) if regions else 0.0,
        "width_uncertainty_mm": max((r["width_uncertainty_mm"] for r in regions), default=0.0),
        "regions": regions,
        "scale": {"mm_per_px": s, "relative_uncertainty": rel, "mapping_error_px": e, "mapped_rows": mapped_rows},
    }
