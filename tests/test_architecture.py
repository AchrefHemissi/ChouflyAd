"""Keeps the layers clean: each layer may only use the layer below it.

    presentation  (routers/, deps.py, cli.py)   -> services only
    services      (services/)                   -> repositories, never the database or HTTP directly
    repositories  (repositories/)               -> database, files; never services or HTTP

If this test fails, move the code to the right layer instead of loosening the rule.
"""
import ast
from pathlib import Path

APP = Path(__file__).resolve().parent.parent / "app"


def imports_of(path: Path) -> set[str]:
    """Absolute module names imported by a file (relative imports resolved inside the app package)."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    pkg = ["app", *path.relative_to(APP).parent.parts]
    out = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            out |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = pkg[: len(pkg) - (node.level - 1)]
                mod = ".".join(base + ([node.module] if node.module else []))
            else:
                mod = node.module or ""
            out.add(mod)
            out |= {f"{mod}.{a.name}" for a in node.names}   # "from .. import db" -> app.db
    return out


def files(*parts: str) -> list[Path]:
    target = APP.joinpath(*parts)
    return sorted(target.glob("*.py")) if target.is_dir() else [target]


def violations(paths: list[Path], forbidden: tuple[str, ...]) -> list[str]:
    bad = []
    for p in paths:
        for m in imports_of(p):
            if any(m == f or m.startswith(f + ".") for f in forbidden):
                bad.append(f"{p.relative_to(APP.parent)} imports {m}")
    return sorted(set(bad))


DATA = ("app.repositories", "app.models", "app.db", "sqlalchemy", "sqlite3")
HTTP = ("fastapi", "starlette", "app.routers", "app.deps")


def test_routers_and_deps_only_use_services():
    assert violations(files("routers") + files("deps.py"), DATA) == []


def test_cli_only_uses_services():
    # the CLI may run the database migrations at start-up (app.db.migrate), nothing else from the data layer
    bad = [v for v in violations(files("cli.py"), DATA) if not v.endswith(("imports app.db", "imports app.db.migrate"))]
    assert bad == []


def test_services_never_touch_the_database_or_http():
    assert violations(files("services"), ("app.models", "app.db", "sqlalchemy", "sqlite3") + HTTP) == []


def test_repositories_never_use_services_or_http():
    assert violations(files("repositories"), ("app.services",) + HTTP) == []
