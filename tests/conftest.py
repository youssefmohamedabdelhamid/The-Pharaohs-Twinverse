import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "backend", ROOT / "shared", ROOT / "workers", ROOT / "exhibit"):
    sys.path.insert(0, str(p))
os.environ.setdefault("DEMO_ASSETS_DIR", str(ROOT / "demo_assets"))
os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://u:p@localhost:1/none")  # unit tests never connect
