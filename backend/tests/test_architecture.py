"""Keeps the layers clean: each layer lives in its own folder and only uses the layers below it.

    app/main.py, app/cli.py        entry points: wire everything together
    app/presentation/              routers, request schemas, permissions, CLI   -> services
    app/services/                  business rules                               -> repositories
    app/repositories/              data access (database, media folder, files)  -> infrastructure
    app/infrastructure/            settings, database connection, tables, password hashing

If this test fails, move the code to the right layer instead of loosening the rule.
"""
import ast
from pathlib import Path

APP = Path(__file__).resolve().parent.parent / "app"
ENTRY_POINTS = {"__init__.py", "main.py", "cli.py"}
LAYERS = {"presentation", "services", "repositories", "infrastructure"}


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
            out |= {f"{mod}.{a.name}" for a in node.names}   # "from ..infrastructure import db" -> app.infrastructure.db
    return out


def layer(name: str) -> list[Path]:
    return sorted((APP / name).rglob("*.py"))


def violations(paths: list[Path], forbidden: tuple[str, ...]) -> list[str]:
    bad = []
    for p in paths:
        for m in imports_of(p):
            if any(m == f or m.startswith(f + ".") for f in forbidden):
                bad.append(f"{p.relative_to(APP.parent)} imports {m}")
    return sorted(set(bad))


STORAGE = ("app.infrastructure.db", "app.infrastructure.models", "sqlalchemy", "sqlite3")
HTTP = ("fastapi", "starlette")


def test_app_root_only_holds_entry_points_and_layer_folders():
    files = {p.name for p in APP.glob("*.py")}
    folders = {p.name for p in APP.iterdir() if p.is_dir() and not p.name.startswith("__")}
    assert files <= ENTRY_POINTS, f"move {sorted(files - ENTRY_POINTS)} into a layer folder"
    assert folders == LAYERS


def test_presentation_only_uses_services():
    assert violations(layer("presentation"), ("app.repositories",) + STORAGE) == []


def test_services_never_touch_storage_or_http():
    assert violations(layer("services"), ("app.presentation",) + STORAGE + HTTP) == []


def test_repositories_never_use_services_presentation_or_http():
    assert violations(layer("repositories"), ("app.services", "app.presentation") + HTTP) == []


def test_infrastructure_never_uses_the_layers_above():
    assert violations(layer("infrastructure"), ("app.services", "app.repositories", "app.presentation") + HTTP) == []


def test_nothing_is_awaited_while_an_ad_is_being_edited():
    """`with projects.edit(pid)` holds the ad's lock: waiting for a provider inside it would block every other
    change to that ad for minutes. Every provider call is awaited, so: no `await` inside such a block."""
    found = []
    for path in (APP / "services").rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not isinstance(node, (ast.With, ast.AsyncWith)):
                continue
            if not any("edit" in ast.unparse(item.context_expr) for item in node.items):
                continue
            for inner in node.body:
                for sub in ast.walk(inner):
                    if isinstance(sub, (ast.Await, ast.AsyncFor, ast.AsyncWith)):
                        found.append(f"{path.relative_to(APP)}:{sub.lineno}")
    assert not found, f"awaited inside `with ...edit(...)`: {found}"
