"""Offline exhibit runtime (B10). Runs on an isolated network with no route to the core.

It reads signed packages from a one-way transfer volume, verifies the Ed25519 signature and
every file hash, keeps the last verified package, and serves a hologram *screen simulation*.
No hologram hardware is integrated. Fallback levels:
  L0 full experience (3D twin + crack layer + narration + Q&A)
  L1 3D unavailable -> 2D story, narration and Q&A
  L2 audio unavailable -> text only
  L3 no verified package -> "exhibit temporarily unavailable" screen
"""
from __future__ import annotations

import base64
import hashlib
import json
import logging
import os
import shutil
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.serialization import load_pem_public_key

TRANSFER = Path(os.environ.get("EXHIBIT_TRANSFER_DIR", "/exhibit_transfer"))
STATE = Path(os.environ.get("EXHIBIT_STATE_DIR", "/exhibit_state"))
STATIC = Path(os.environ.get("EXHIBIT_STATIC_DIR", Path(__file__).parent / "static"))
log = logging.getLogger("exhibit")


def trusted_key():
    """Trust on first use: the publisher key is pinned in the exhibit's own volume, so a key
    swapped later on the transfer volume is not accepted (re-pinning is a manual step)."""
    pinned = STATE / "trusted_publisher_key.pem"
    if not pinned.exists():
        src = TRANSFER / "publisher_public_key.pem"
        if not src.exists():
            return None
        STATE.mkdir(parents=True, exist_ok=True)
        shutil.copy(src, pinned)
    return load_pem_public_key(pinned.read_bytes())


def verify(pkg_dir: Path) -> tuple[bool, str, dict | None]:
    try:
        raw = (pkg_dir / "manifest.json").read_bytes()
        sig = base64.b64decode((pkg_dir / "manifest.sig").read_text(encoding="utf-8"))
    except FileNotFoundError as e:
        return False, f"missing {e.filename}", None
    key = trusted_key()
    if key is None:
        return False, "no publisher key", None
    try:
        key.verify(sig, raw)
    except InvalidSignature:
        return False, "signature invalid", None
    manifest = json.loads(raw)
    for f in manifest["files"]:
        p = pkg_dir / f["name"]
        if not p.exists() or hashlib.sha256(p.read_bytes()).hexdigest() != f["sha256"]:
            return False, f"hash mismatch: {f['name']}", None
    return True, "verified", manifest


def refresh() -> dict:
    """Adopt the package named in CURRENT if it verifies; otherwise keep the last good one."""
    status = {"checked_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    cur = TRANSFER / "CURRENT"
    good = STATE / "verified"
    if cur.exists():
        pid = cur.read_text(encoding="utf-8").strip()
        ok, why, manifest = verify(TRANSFER / "packages" / pid)
        status.update(candidate=pid, candidate_status=why)
        if ok and (not (good / "manifest.json").exists() or json.loads((good / "manifest.json").read_text(encoding="utf-8"))
                   .get("package_id") != pid):
            tmp = STATE / "verified.tmp"
            shutil.rmtree(tmp, ignore_errors=True)
            shutil.copytree(TRANSFER / "packages" / pid, tmp)
            shutil.rmtree(good, ignore_errors=True)
            os.replace(tmp, good)
    if (good / "manifest.json").exists():
        ok, why, manifest = verify(good)
        if ok:
            names = {f["name"] for f in manifest["files"]}
            level = "L0" if "twin_with_crack_layer.glb" in names or "twin.glb" in names else "L1"
            if level == "L1" and not any(n.endswith(".wav") for n in names):
                level = "L2"
            status.update(level=level, package_id=manifest["package_id"], files=sorted(names), verified=True)
            return status
    status.update(level="L3", verified=False)
    return status


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(STATIC), **kw)

    def log_message(self, fmt, *args):
        log.info(fmt, *args)

    def _json(self, obj, code=200):
        data = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path.startswith("/health"):
            return self._json({"status": "ok", **refresh()})
        if self.path.startswith("/api/status"):
            return self._json(refresh())
        if self.path.startswith("/pkg/"):
            name = Path(self.path[5:].split("?")[0]).name
            p = STATE / "verified" / name
            if not p.exists():
                return self._json({"title": "not found"}, 404)
            data = p.read_bytes()
            ctype = {".json": "application/json", ".glb": "model/gltf-binary", ".wav": "audio/wav",
                     ".png": "image/png"}.get(p.suffix, "application/octet-stream")
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        if self.path in ("/", "") or not (STATIC / self.path.lstrip("/").split("?")[0]).exists():
            self.path = "/exhibit.html"
        return super().do_GET()


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    STATE.mkdir(parents=True, exist_ok=True)
    log.info("exhibit runtime starting: %s", refresh())
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "8080"))), Handler).serve_forever()


if __name__ == "__main__":
    main()
