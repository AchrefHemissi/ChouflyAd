"""The actor library: a face is made once (and paid once), then any ad can use it for free.

- The default actor (the face made from our default description) is made the first time anyone needs
  it and shared with every account: after that, nobody pays for it again.
- Every other actor someone makes is saved to their own library, private to their account.
- An admin can share any of their actors: the ready-made actors every account can pick for free.
"""
import shutil
from pathlib import Path

from ..infrastructure import config
from ..repositories import actors as repo
from . import naming, prompts, projects
from .errors import AppError

LIBRARY = config.MEDIA_DIR / "actors"


def _path(a: dict) -> Path:
    return LIBRARY / a["file"]


def visible_to(user_id: int) -> list[dict]:
    return [{"id": a["id"], "shared": a["shared"], "mine": a["owner_id"] == user_id, "prompt": a["prompt"],
             "created": a["created_at"], "name": a.get("name", ""), "tags": naming.tags_list(a.get("tags", "")),
             "gender": a.get("gender", "")} for a in repo.visible_to(user_id) if _path(a).exists()]


def rename(user_id: int, actor_id: int, name: str | None, tags, gender: str | None) -> None:
    """The person's own words for one of their actors."""
    a = repo.get(actor_id)
    if not a or a["owner_id"] != user_id:
        raise AppError("not_found")
    fields = {}
    if name is not None:
        fields["name"] = name.strip()[:80]
    if tags is not None:
        fields["tags"] = naming.clean_tags(tags)
    if gender in ("man", "woman", ""):
        fields["gender"] = gender
    if fields:
        repo.update(actor_id, **fields)


def file_for(user_id: int, actor_id: int) -> Path:
    a = repo.get(actor_id)
    if not a or not (a["shared"] or a["owner_id"] == user_id) or not _path(a).exists():
        raise AppError("not_found")          # someone else's actor looks exactly like a missing one
    return _path(a)


PHOTO_LABEL = "Real person from a photo (consent confirmed)"


def describe(cast_actor: dict) -> str:
    """How a library actor looks, for the prompts' "Character" line: the sentence written when it was named, else
    the description it was made from, else its gender and tags (an actor made from a photo has no description)."""
    a = repo.get(cast_actor.get("from_actor")) if cast_actor.get("from_actor") else None
    if not a:
        return ""
    if (a.get("description") or "").strip():
        return a["description"].strip()
    if (a.get("prompt") or "").strip() and a["prompt"].strip() != PHOTO_LABEL:
        return a["prompt"].strip()
    return ", ".join(x for x in [a.get("gender") or "person", *naming.tags_list(a.get("tags", ""))] if x)


def is_default_prompt(prompt: str) -> bool:
    return prompt.strip() == prompts.ACTOR.strip()


def default() -> dict | None:
    a = repo.shared_default()
    return a if a and _path(a).exists() else None


def keep(pid: str, rel: str, owner_id: int, prompt: str) -> dict:
    """A face just made in an ad goes into the library. Made from the default description while no
    default exists yet, it becomes the shared default; otherwise it is the account's own."""
    LIBRARY.mkdir(parents=True, exist_ok=True)
    shared = is_default_prompt(prompt) and default() is None
    a = repo.insert(file="pending", prompt=prompt, owner_id=None if shared else owner_id, shared=shared)
    name = f"actor_{a['id']}{Path(rel).suffix or '.jpg'}"
    shutil.copyfile(projects.pdir(pid) / rel, LIBRARY / name)
    repo.set_file(a["id"], name)
    return {**a, "file": name}


def replace_picture(pid: str, actor_id: int, rel: str, owner_id: int, made_at: float | None) -> None:
    """The face kept in the library from a set of choices becomes the one the person picked. Only that very
    actor: the ad keeps its number and when it was made, and a number can be given again once it is deleted."""
    a = repo.get(actor_id)
    if not a or made_at is None or a["created_at"] != made_at or a["owner_id"] not in (owner_id, None):
        return
    if _path(a).exists():
        shutil.copyfile(projects.pdir(pid) / rel, _path(a))


def use(pid: str, user_id: int, actor_id: int) -> str:
    """Puts a library actor into the ad: free, nothing is generated."""
    src = file_for(user_id, actor_id)
    d = projects.pdir(pid)
    n = len(list((d / "images").glob("actor_*.jpg")))
    dst = d / "images" / f"actor_{n}.jpg"
    shutil.copyfile(src, dst)
    rel = str(dst.relative_to(d))
    a = repo.get(actor_id)
    with projects.edit(pid) as p:
        p["actor"].update(image=rel, st="done", err="", from_actor=actor_id, options=[], made=None)
        if p.get("script"):
            p["script"]["actor_prompt"] = "" if a["shared"] else a["prompt"]
    return rel


def use_for_scene(pid: str, user_id: int, j: int, actor_id: int, every: bool = False) -> None:
    """One of the person's actors plays scene j (free). The ad's own actor needs no copy of its own; an ad with
    no actor yet takes this one as its actor. every=True: this actor plays every scene."""
    file_for(user_id, actor_id)                       # checks the person may use it
    p = projects.load(pid)
    if every or not p["actor"].get("image"):
        use(pid, user_id, actor_id)
        p = projects.load(pid)
    scenes = (p.get("script") or {}).get("scenes", [])
    targets = range(len(scenes)) if every else [j]
    if p["actor"].get("from_actor") == actor_id:
        for k in targets:
            projects.scene_actor(pid, k, None)
        return
    src = file_for(user_id, actor_id)
    d = projects.pdir(pid)
    n = len(list((d / "images").glob(f"cast{j}_*.jpg")))
    dst = d / "images" / f"cast{j}_{n}.jpg"
    shutil.copyfile(src, dst)
    projects.scene_actor(pid, j, {"image": str(dst.relative_to(d)), "from_actor": actor_id})


def share(user_id: int, actor_id: int, shared: bool) -> None:
    """An admin puts one of their actors in (or out of) the ready-made gallery every account sees."""
    a = repo.get(actor_id)
    if not a or a["owner_id"] != user_id:
        raise AppError("not_found")
    repo.set_shared(actor_id, shared)


def remove(user_id: int, actor_id: int) -> None:
    a = repo.get(actor_id)
    if not a or a["owner_id"] != user_id:          # shared actors are not anyone's to delete
        raise AppError("not_found")
    repo.delete(actor_id)
    _path(a).unlink(missing_ok=True)
