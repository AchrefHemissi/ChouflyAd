"""An account's brands: a name, a short description and a logo, picked on the Product step of any ad.
The scenario reads the description (what the brand sells, its tone); the end card shows the logo."""
from pathlib import Path

from PIL import Image, ImageOps

from ..infrastructure import config
from ..repositories import brands as repo
from .errors import AppError

FOLDER = config.MEDIA_DIR / "brands"
LOGO_MAX = 1200          # pixels, the longest side: plenty for the end card


def _view(b: dict) -> dict:
    return {"id": b["id"], "name": b["name"], "description": b["description"], "has_logo": bool(b["logo"]),
            "created": b["created_at"]}


def of_user(user_id: int) -> list[dict]:
    return [_view(b) for b in repo.of_owner(user_id)]


def get_for(user_id: int, brand_id: int) -> dict:
    b = repo.get(brand_id)
    if not b or b["owner_id"] != user_id:
        raise AppError("not_found")          # someone else's brand looks exactly like a missing one
    return b


def _save_logo(brand_id: int, src: Path) -> str:
    """The logo as a PNG (transparency kept), upright, at most LOGO_MAX pixels wide or high."""
    FOLDER.mkdir(parents=True, exist_ok=True)
    try:
        img = ImageOps.exif_transpose(Image.open(src)).convert("RGBA")
    except Exception as e:  # noqa: BLE001
        raise AppError("bad_image") from e
    img.thumbnail((LOGO_MAX, LOGO_MAX), Image.LANCZOS)
    name = f"brand_{brand_id}.png"
    img.save(FOLDER / name)
    return name


def create(user_id: int, name: str, description: str, logo: Path | None) -> dict:
    name = (name or "").strip()
    if not name:
        raise AppError("brand_name_needed")
    b = repo.insert(user_id, name, (description or "").strip())
    if logo:
        repo.update(b["id"], logo=_save_logo(b["id"], logo))
    return _view(repo.get(b["id"]))


def update(user_id: int, brand_id: int, name: str | None, description: str | None, logo: Path | None) -> dict:
    get_for(user_id, brand_id)
    fields = {}
    if name is not None and name.strip():
        fields["name"] = name.strip()[:120]
    if description is not None:
        fields["description"] = description.strip()[:1000]
    if logo:
        fields["logo"] = _save_logo(brand_id, logo)
    if fields:
        repo.update(brand_id, **fields)
    return _view(repo.get(brand_id))


def remove(user_id: int, brand_id: int) -> None:
    b = get_for(user_id, brand_id)
    repo.delete(brand_id)
    if b["logo"]:
        (FOLDER / b["logo"]).unlink(missing_ok=True)


def logo_file(user_id: int, brand_id: int) -> Path:
    b = get_for(user_id, brand_id)
    if not b["logo"] or not (FOLDER / b["logo"]).is_file():
        raise AppError("not_found")
    return FOLDER / b["logo"]


def for_ad(p: dict) -> dict | None:
    """The brand picked for an ad (its owner's), with the path of its logo, or None."""
    bid = p.get("brand_id")
    b = repo.get(bid) if bid else None
    if not b or b["owner_id"] != p.get("owner_id"):
        return None
    logo = FOLDER / b["logo"] if b["logo"] and (FOLDER / b["logo"]).is_file() else None
    return {**b, "logo_path": logo}
