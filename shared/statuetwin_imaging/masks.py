"""Mask utilities and the B8 restoration safety check."""
from __future__ import annotations

import hashlib
import io

import numpy as np
from PIL import Image


def load_mask(data: bytes, size: tuple[int, int] | None = None) -> np.ndarray:
    im = Image.open(io.BytesIO(data)).convert("L")
    if size is not None and im.size != size:
        raise ValueError(f"Mask size {im.size} does not match image size {size}.")
    return (np.asarray(im) > 127).astype(np.uint8)


def mask_to_png(mask: np.ndarray) -> bytes:
    buf = io.BytesIO()
    Image.fromarray((np.asarray(mask) > 0).astype(np.uint8) * 255, "L").save(buf, "PNG", optimize=True)
    return buf.getvalue()


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def outside_mask_changes(original: np.ndarray, candidate: np.ndarray, mask: np.ndarray) -> int:
    """Number of pixels outside ``mask`` whose value differs between the images.

    The restoration rule (S17, GR precondition) requires this to be exactly 0.
    """
    o = np.asarray(original)
    c = np.asarray(candidate)
    if o.shape != c.shape:
        raise ValueError("Candidate and original differ in size.")
    m = np.asarray(mask) > 0
    diff = np.any(o != c, axis=-1) if o.ndim == 3 else (o != c)
    return int((diff & ~m).sum())


def composite_inside_mask(original: np.ndarray, filled: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """Keep the original outside the mask and the filled pixels inside it."""
    m = (np.asarray(mask) > 0)
    out = np.array(original, copy=True)
    out[m] = np.asarray(filled)[m]
    return out
