"""Architecture conformance (erosion prevention). These rules encode the Milestone 2 views:

R1  Domain modules depend on ports, never on adapters or infrastructure clients.
R2  A module uses another module only through its public `api` (or its models for reads),
    never through its `router` (HTTP layer).
R3  The kernel depends on no module; ports depend on nothing in the app.
R4  Workers are a separate deployable: no import of the core package, no database access.
R5  The exhibit runtime is isolated: no core, worker or network-client imports.
R6  The shared imaging library depends on neither the core nor the workers.
R7  Only the composition root (wiring.py) imports adapters.
R8  The web client calls only the public /api/v1 surface, never /internal.
"""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CORE = ROOT / "backend" / "statuetwin"
INFRA = {"boto3", "botocore", "redis", "psycopg"}


def imports(path: Path) -> list[tuple[str, int]]:
    """Absolute module names imported by a file (relative imports resolved)."""
    tree = ast.parse(path.read_text(encoding="utf-8"), str(path))
    src_root = ROOT / path.relative_to(ROOT).parts[0]          # backend/, workers/, shared/ or exhibit/
    pkg = list(path.relative_to(src_root).with_suffix("").parts)
    if pkg[-1] == "__init__":
        pkg = pkg[:-1] + ["__init__"]
    out = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            out += [(a.name, n.lineno) for a in n.names]
        elif isinstance(n, ast.ImportFrom):
            if n.level:
                base = pkg[: len(pkg) - n.level]
                mod = ".".join(base + ([n.module] if n.module else []))
                if not n.module:
                    out += [(f"{mod}.{a.name}", n.lineno) for a in n.names]
                    continue
            else:
                mod = n.module
            out.append((mod, n.lineno))
            out += [(f"{mod}.{a.name}", n.lineno) for a in n.names]
    return out


def core_files(sub=""):
    return [p for p in (CORE / sub).rglob("*.py")]


def rel(p):  # module path like statuetwin.modules.twin.api
    return ".".join(p.relative_to(ROOT / "backend").with_suffix("").parts)


def violations(files, bad):
    out = []
    for f in files:
        for mod, line in imports(f):
            why = bad(rel(f) if CORE in f.parents else str(f.relative_to(ROOT)), mod)
            if why:
                out.append(f"{f.relative_to(ROOT)}:{line} imports {mod} ({why})")
    return out


def test_r1_modules_use_ports_not_adapters_or_infrastructure():
    def bad(me, mod):
        top = mod.split(".")[0]
        if mod.startswith("statuetwin.adapters"):
            return "adapter"
        if top in INFRA:
            return "infrastructure client"
    assert violations(core_files("modules"), bad) == []


def test_r2_modules_never_import_another_modules_router():
    def bad(me, mod):
        if mod.startswith("statuetwin.modules.") and mod.split(".")[3:4] == ["router"]:
            if me.split(".")[2] != mod.split(".")[2]:
                return "cross-module router dependency"
    assert violations(core_files("modules"), bad) == []


def test_r3_kernel_and_ports_are_independent():
    def bad(me, mod):
        if mod.startswith("statuetwin.modules") or mod.startswith("statuetwin.adapters"):
            return "kernel/ports must not depend on modules or adapters"
    assert violations(core_files("kernel") + core_files("ports"), bad) == []


def test_r4_workers_are_separately_deployable():
    files = list((ROOT / "workers" / "statuetwin_workers").rglob("*.py"))
    assert files

    def bad(me, mod):
        if mod.split(".")[0] in {"statuetwin", "sqlalchemy", "psycopg", "fastapi"}:
            return "workers talk to the core only through the internal job API"
    assert violations(files, bad) == []


def test_r5_exhibit_runtime_is_isolated():
    def bad(me, mod):
        if mod.split(".")[0] in {"statuetwin", "statuetwin_workers", "httpx", "requests", "redis", "boto3", "urllib3"}:
            return "the exhibit must work offline with no route to the core"
    assert violations([ROOT / "exhibit" / "server.py"], bad) == []


def test_r6_shared_library_depends_on_nothing_of_ours():
    def bad(me, mod):
        if mod.split(".")[0] in {"statuetwin", "statuetwin_workers"}:
            return "shared library must stay a leaf"
    assert violations(list((ROOT / "shared").rglob("*.py")), bad) == []


def test_r7_only_composition_root_imports_adapters():
    files = [p for p in core_files() if "adapters" not in p.parts and p.name != "wiring.py"]

    def bad(me, mod):
        if mod.startswith("statuetwin.adapters"):
            return "only wiring.py may bind adapters"
    assert violations(files, bad) == []


def test_r8_web_client_uses_public_api_only():
    offenders = [str(p.relative_to(ROOT)) for p in (ROOT / "frontend" / "src").rglob("*.ts*")
                 if "/internal" in p.read_text(encoding="utf-8")]
    assert offenders == []


def test_every_module_has_the_expected_shape():
    for m in (CORE / "modules").iterdir():
        if m.is_dir() and not m.name.startswith("__"):
            assert (m / "router.py").exists() or (m / "api.py").exists(), m.name


def test_checker_detects_a_planted_violation(tmp_path, monkeypatch):
    """Guard against a vacuous checker: a planted bad import must be reported."""
    bad_dir = CORE / "modules" / "_planted_test_module"
    bad_dir.mkdir()
    f = bad_dir / "api.py"
    try:
        f.write_text("from ...adapters.s3_store import S3ObjectStore\nimport boto3\n")

        def bad(me, mod):
            if mod.startswith("statuetwin.adapters") or mod.split(".")[0] in INFRA:
                return "x"
        assert len(violations([f], bad)) >= 2
    finally:
        f.unlink()
        bad_dir.rmdir()
