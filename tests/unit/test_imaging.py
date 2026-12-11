import io

import numpy as np
import pytest
from PIL import Image, ImageFilter

from statuetwin_imaging import masks, measure, qc


def png(arr) -> bytes:
    b = io.BytesIO()
    Image.fromarray(arr).save(b, "PNG")
    return b.getvalue()


def textured(h=1200, w=1600):
    rng = np.random.default_rng(1)
    return rng.integers(30, 230, (h, w, 3), dtype=np.uint8)


def test_qc_accepts_sharp_image_without_scale():
    r = qc.assess(png(textured()))
    assert r.verdict == "usable_without_valid_scale"
    assert r.scale_status == "no_valid_scale"


def test_qc_rejects_small_blurred_image():
    im = Image.fromarray(textured(314, 520)).filter(ImageFilter.GaussianBlur(4))
    b = io.BytesIO(); im.save(b, "PNG")
    r = qc.assess(b.getvalue())
    assert r.verdict == "unusable" and r.reasons


def test_qc_sniffs_content_not_extension():
    r = qc.assess(b"%PDF-1.7 definitely not an image")
    assert r.verdict == "unusable"


def test_measure_straight_line_in_pixels_not_calibrated():
    m = np.zeros((200, 300), np.uint8)
    m[100, 50:250] = 1
    v = measure.measure_mask(m)
    assert v["calibration_status"] == "NOT CALIBRATED"
    assert v["length"]["unit"] == "px"
    assert 190 <= v["length"]["value"] <= 205
    assert v["crack_instances"] == 1
    assert v["severity"] == "Not Assessed"


def test_measure_empty_mask():
    v = measure.measure_mask(np.zeros((50, 50), np.uint8))
    assert v["length"]["value"] == 0 and v["crack_instances"] == 0


def test_outside_mask_changes_counts_only_outside():
    o = textured(60, 80)
    mask = np.zeros((60, 80), np.uint8); mask[10:20, 10:20] = 1
    c = o.copy(); c[12, 12] = 0
    assert masks.outside_mask_changes(o, c, mask) == 0
    c[40, 40] = 0
    assert masks.outside_mask_changes(o, c, mask) == 1


def test_composite_inside_mask_never_touches_outside():
    o = textured(60, 80); filled = np.zeros_like(o)
    mask = np.zeros((60, 80), np.uint8); mask[5:9, :] = 1
    out = masks.composite_inside_mask(o, filled, mask)
    assert masks.outside_mask_changes(o, out, mask) == 0


def test_load_mask_rejects_wrong_size():
    with pytest.raises(ValueError):
        masks.load_mask(masks.mask_to_png(np.ones((10, 10))), size=(20, 10))


def _two_cracks():
    m = np.zeros((200, 300), np.uint8)
    m[40, 50:150] = 1      # 100 px horizontal crack in the upper half
    m[150:153, 200:260] = 1  # 60 px long, 3 px wide crack in the lower half
    return m


def test_twin_surface_measure_converts_to_mm_with_uncertainty():
    r = measure.measure_twin_surface(_two_cracks(), mm_per_px=0.5, scale_rel_uncertainty=0.05, mapping_error_px=0.4)
    assert r["basis"] == "twin_surface" and r["unit"] == "mm" and r["simulated"] is True
    assert r["mapped_regions"] == 2 and r["unmapped_regions"] == 0
    first = r["regions"][0]
    assert first["length_mm"] == pytest.approx(99 * 0.5, abs=0.6)
    assert first["length_uncertainty_mm"] > 0.05 * first["length_mm"]  # scale term plus end-point terms
    assert r["regions"][1]["mean_width_mm"] == pytest.approx(1.5, abs=0.6)
    again = measure.measure_twin_surface(_two_cracks(), 0.5, 0.05, 0.4)
    assert again == r  # deterministic


def test_twin_surface_partial_measures_only_the_mapped_part():
    r = measure.measure_twin_surface(_two_cracks(), 0.5, 0.05, 0.4, mapped_rows=100)
    assert r["mapped_regions"] == 1 and r["unmapped_regions"] == 1
    assert all(reg["bbox_px"][3] < 100 for reg in r["regions"])


def test_twin_surface_empty_layer_gives_zero_not_missing():
    r = measure.measure_twin_surface(np.zeros((50, 50), np.uint8), 0.5, 0.05, 0.4)
    assert r["mapped_regions"] == 0 and r["length_mm"] == 0.0 and r["length_uncertainty_mm"] == 0.0
