"""The media folder: one sub-folder per ad with its photos, recordings, images, clips and videos."""
import shutil
from pathlib import Path

from ..infrastructure.config import MEDIA_DIR

SUBDIRS = ("uploads", "audio", "images", "clips", "out", "tmp")


def path(pid: str) -> Path:
    p = (MEDIA_DIR / pid).resolve()
    if MEDIA_DIR.resolve() not in p.parents:
        raise ValueError("bad project id")
    return p


def ensure_dirs(pid: str) -> Path:
    d = path(pid)
    for sub in SUBDIRS:
        (d / sub).mkdir(parents=True, exist_ok=True)
    return d


def new_file(pid: str, folder: str, filename: str) -> tuple[Path, str]:
    """Where to write a new file: (absolute path, path relative to the ad folder)."""
    if folder not in SUBDIRS or "/" in filename or "\\" in filename or filename.startswith("."):
        raise ValueError("bad media path")
    d = ensure_dirs(pid)
    return d / folder / filename, f"{folder}/{filename}"


def delete_dir(pid: str) -> None:
    shutil.rmtree(path(pid), ignore_errors=True)


def resolve_file(pid: str, rel: str) -> Path | None:
    """The file `rel` inside the ad's folder, or None if it doesn't exist or points outside."""
    d = path(pid)
    f = (d / rel).resolve()
    return f if d in f.parents and f.is_file() else None


def delete_file(pid: str, rel: str) -> None:
    f = resolve_file(pid, rel)
    if f:
        f.unlink(missing_ok=True)


def list_files(pid: str, skip_dirs: set[str] = frozenset(), skip_names: set[str] = frozenset()) -> list[tuple[Path, str]]:
    """(absolute path, path relative to the ad folder) for every file, sorted."""
    d = path(pid)
    out = []
    for f in sorted(d.rglob("*")):
        rel = f.relative_to(d)
        if f.is_file() and rel.parts[0] not in skip_dirs and f.name not in skip_names:
            out.append((f, rel.as_posix()))
    return out
