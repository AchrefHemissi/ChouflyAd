"""The places library: a location picture made once (paid once), then reused in any ad for free.
Every scene picture of an ad is made in its place."""
import shutil
from pathlib import Path

from ..infrastructure import config
from ..repositories import places as repo
from . import naming, projects
from .errors import AppError

LIBRARY = config.MEDIA_DIR / "places"


def _path(p: dict) -> Path:
    return LIBRARY / p["file"]


def of_user(user_id: int) -> list[dict]:
    return [{"id": p["id"], "description": p["description"], "created": p["created_at"], "name": p.get("name", ""),
             "tags": naming.tags_list(p.get("tags", ""))} for p in repo.of_owner(user_id) if _path(p).exists()]


def rename(user_id: int, place_id: int, name: str | None, tags) -> None:
    p = repo.get(place_id)
    if not p or p["owner_id"] != user_id:
        raise AppError("not_found")
    fields = {}
    if name is not None:
        fields["name"] = name.strip()[:80]
    if tags is not None:
        fields["tags"] = naming.clean_tags(tags)
    if fields:
        repo.update(place_id, **fields)


def file_for(user_id: int, place_id: int) -> Path:
    p = repo.get(place_id)
    if not p or p["owner_id"] != user_id or not _path(p).exists():
        raise AppError("not_found")
    return _path(p)


def keep(pid: str, rel: str, owner_id: int, description: str) -> dict:
    """A place just made goes into the owner's library."""
    LIBRARY.mkdir(parents=True, exist_ok=True)
    p = repo.insert(owner_id, description)
    name = f"place_{p['id']}{Path(rel).suffix or '.jpg'}"
    shutil.copyfile(projects.pdir(pid) / rel, LIBRARY / name)
    repo.set_file(p["id"], name)
    return {**p, "file": name}


def replace_picture(pid: str, place_id: int, rel: str, owner_id: int, made_at: float | None) -> None:
    """The place kept in the library becomes the picture the person picked: only that very place (see actors)."""
    p = repo.get(place_id)
    if not p or made_at is None or p["created_at"] != made_at or p["owner_id"] != owner_id:
        return
    if _path(p).exists():
        shutil.copyfile(projects.pdir(pid) / rel, _path(p))
        repo.update(place_id, seen="")                   # a new picture: described again when next used


def use(pid: str, user_id: int, place_id: int) -> str:
    """A library place in an ad: free, nothing is generated."""
    src = file_for(user_id, place_id)
    d = projects.pdir(pid)
    n = len(list((d / "images").glob("place_*.jpg")))
    dst = d / "images" / f"place_{n}.jpg"
    shutil.copyfile(src, dst)
    rel = str(dst.relative_to(d))
    p = repo.get(place_id)
    with projects.edit(pid) as st:
        pls = list(projects.ad_places(st))
        if any(x.get("from_place") == place_id for x in pls):
            return rel                                   # already in this ad
        pls.append({"image": rel, "description": p["description"], "from_place": place_id, "name": p.get("name", "")})
        projects.set_places(st, pls)
    return rel


def remove(user_id: int, place_id: int) -> None:
    p = repo.get(place_id)
    if not p or p["owner_id"] != user_id:
        raise AppError("not_found")
    repo.delete(place_id)
    _path(p).unlink(missing_ok=True)


def set_for_scene(pid: str, user_id: int, j: int, place_id: int) -> None:
    """One place per scene, picked from the person's places: the place joins the ad if it is not in it yet,
    scene j moves to it, and places no scene uses any more leave the ad. So the ad's places are always
    exactly the places its scenes are filmed in."""
    use(pid, user_id, place_id)
    with projects.edit(pid) as st:
        pls = list(projects.ad_places(st))
    k = next(i for i, x in enumerate(pls) if x.get("from_place") == place_id)
    projects.scene_place(pid, j, k or None)
    prune(pid)


def prune(pid: str) -> None:
    """Takes out of the ad the places no scene is filmed in (a scene without a place uses the first one)."""
    with projects.edit(pid) as st:
        scenes = (st.get("script") or {}).get("scenes", [])
        n = len(projects.ad_places(st))
        used = {sc["place"] if isinstance(sc.get("place"), int) else 0 for sc in scenes}
    for k in sorted(set(range(n)) - used, reverse=True):
        if scenes:                                     # with no scenes yet there is nothing to prune against
            projects.remove_place(pid, k)
