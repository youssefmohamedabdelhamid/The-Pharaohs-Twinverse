"""Deterministic classical image-processing utilities shared by the Core API,
the workers and the fixture preparation tool.

Nothing in this package is an AI model. It contains:
  * quality control (B1): file/format checks, Laplacian sharpness, exposure,
    resolution (``qc``),
  * crack measurement (B4) from a binary mask (``measure``),
  * mask utilities and the restoration outside-mask pixel check (B8) (``masks``).
"""

__version__ = "1.0.0"
