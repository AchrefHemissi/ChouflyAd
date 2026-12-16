"""The ad as a timeline (decision 009): scenes with ids, each with its own layers and what was made for it.

This is how an ad is stored from now on (`"shape": 2`). Everything here is pure: dicts in, dicts out, no I/O.

- upgrade(p): an ad saved before (shape 1: `script.lines` and `script.scenes`, matched by position) -> the
  timeline. Old ads are upgraded when they are read; the old record is kept under `v1` until the editor ships.
- classic(t): the timeline -> today's shape, for today's screens and the code not moved yet. Each scene keeps its
  `id`, so a scene and its jobs and files are found by id, never by position.
- from_classic(t, c): a classic view `c` that was changed (by a request or a job) -> back into the timeline `t`.
  Only what the classic shape can say is written; the rest of the timeline (other text labels, sound effects,
  the story…) is kept as it was.
- The changes the editor makes (add, move, delete, split a scene; set a layer in some scenes) work on the
  timeline directly.

Only what a seller sees and can change is stored, as typed: no prompts, no English copy, no planner notes. The
prompt is written from the layers when a picture or video is made (#49).
"""
import copy
import re

SHAPE = 2

# The layers that make the picture (changing one makes the scene out of date) and the ones added at the end.
PICTURE_LAYERS = ("actor", "place", "product", "action")
END_LAYERS = ("speech", "text", "sfx", "sound", "music")
LAYERS = PICTURE_LAYERS + END_LAYERS
LIST_LAYERS = ("text", "sfx")            # a scene can have several, each at a moment `at`

# Top-level keys of the timeline that the classic view writes itself; anything else passes through unchanged.
_T_KEYS = {"shape", "ad", "cast", "settings", "scenes", "transitions", "plan", "take", "last_id", "v1"}
_C_KEYS = {"brand", "brand_id", "info", "photos", "format", "offer", "story", "voice_id", "quality", "length", "captions",
           "end_card", "ambience", "place_skip", "actor", "place", "places", "script", "script_st", "script_err",
           "take", "take_new", "take_secs", "music"}
_AD = ("photos", "brand", "brand_id", "info", "offer", "format", "story")
_SETTINGS = ("voice_id", "quality", "length", "speech_lang", "captions", "end_card", "ambience", "place_skip")

# The fields of a classic scene and line that map to the timeline; others pass through on the scene.
_C_SCENE = {"id", "type", "line", "image_prompt", "motion_prompt", "overlay", "cue", "duration", "emotion", "shot",
            "camera", "setting", "place", "subtitles", "cast", "image", "clip", "options", "st_image", "st_clip",
            "err", "made_from", "meaning", "picture_hash", "video_hash", "note"}
_C_LINE = {"text", "recording", "converted", "duration", "st", "err"}


# ---------------------------------------------------------------- shape 1 -> 2
def upgrade(p: dict) -> dict:
    """An ad in any shape -> the timeline (a new dict; `p` is not changed)."""
    if p.get("shape") == SHAPE:
        return copy.deepcopy(p)
    old = copy.deepcopy(p)
    t = {k: v for k, v in old.items() if k not in _C_KEYS}
    t.update(shape=SHAPE, scenes=[], transitions=[], last_id=0, cast={"actors": [], "places": []},
             v1={k: old[k] for k in ("script", "actor", "place", "places", "music", "ambience", "place_skip")
                 if k in old})
    t["ad"] = {k: old.get(k, "") for k in _AD if k != "brand_id"}
    t["ad"]["format"] = old.get("format", "auto")
    t["ad"]["photos"] = old.get("photos") or []
    if "brand_id" in old:
        t["ad"]["brand_id"] = old["brand_id"]
    t["settings"] = {k: old[k] for k in _SETTINGS if k in old}
    t["plan"] = {"st": old.get("script_st", "idle"), "err": old.get("script_err", ""), "written": old.get("script") is not None}
    t["take"] = {"file": old.get("take", ""), "new": bool(old.get("take_new")), "secs": old.get("take_secs", 0)}
    # one empty timeline, then the classic view of the old ad written into it: one mapping, both ways
    return from_classic(t, _classic_of_v1(old))


def _slot_by_id(slot: str) -> str:
    m = re.fullmatch(r"scene(\d+)_(image|clip)", slot)
    return f"s{int(m.group(1)) + 1}:{'picture' if m.group(2) == 'image' else 'video'}" if m else slot


def _classic_of_v1(old: dict) -> dict:
    """An old record, as a classic view (the same shape; only the sheet's light and the notes are not kept)."""
    c = copy.deepcopy(old)
    if "pending" in c:            # jobs waiting at fal were found by position ("scene3_clip"); now by id ("s4:video")
        c["pending"] = {_slot_by_id(k): v for k, v in (c["pending"] or {}).items()}
    if c.get("places") is None:                     # older ads had a single place
        one = c.get("place") or {}
        c["places"] = [{"image": one["image"], "description": one.get("description", ""),
                        "from_place": one.get("from_place")}] if one.get("image") else []
    return c


# ---------------------------------------------------------------- the timeline -> today's shape
def classic(t: dict) -> dict:
    """The timeline as today's screens and code read it (`script.lines` / `script.scenes`, `actor`, `places`…)."""
    t = copy.deepcopy(t)
    c = {k: v for k, v in t.items() if k not in _T_KEYS}
    ad, st, cast = t.get("ad") or {}, t.get("settings") or {}, t.get("cast") or {}
    c.update({k: ad[k] for k in _AD if k in ad})
    c.update({k: st[k] for k in _SETTINGS if k in st})
    actors = cast.get("actors") or []
    main = next((a for a in actors if a["id"] == "a1"), None) or {"image": "", "st": "idle", "err": ""}
    c["actor"] = {k: v for k, v in main.items() if k not in ("id", "description")}
    places = cast.get("places") or []
    c["places"] = [{k: v for k, v in pl.items() if k != "id"} for pl in places]
    c["place"] = copy.deepcopy(cast.get("new_place")) or {"image": "", "options": [], "st": "idle", "err": "", "description": ""}
    plan = t.get("plan") or {}
    c["script_st"], c["script_err"] = plan.get("st", "idle"), plan.get("err", "")
    take = t.get("take") or {}
    c["take"], c["take_new"], c["take_secs"] = take.get("file", ""), take.get("new", False), take.get("secs", 0)

    scenes = t.get("scenes") or []
    place_ix = {pl["id"]: k for k, pl in enumerate(places)}
    lines, cscenes = [], []
    for s in scenes:
        L = s.get("layers") or {}
        made = s.get("made") or {}
        pic, vid = made.get("picture") or {}, made.get("video") or {}
        act, prod, place = L.get("action") or {}, L.get("product") or {}, L.get("place") or {}
        texts = L.get("text") or []
        talking = s.get("kind") == "talking"
        line_ix = None
        if "speech" in L:
            sp, vo = L["speech"], made.get("voice") or {}
            line = {"text": sp.get("text", ""), "recording": sp.get("recording", ""), "converted": vo.get("file", ""),
                    "duration": vo.get("secs", 0.0), "st": vo.get("st", "idle"), "err": vo.get("err", "")}
            line.update({k: v for k, v in vo.items() if k not in ("file", "secs", "st", "err")})   # rec_secs, gain…
            line_ix = len(lines)
            lines.append(line)
        aid = (L.get("actor") or {}).get("actor") or "a1"
        who = next((a for a in actors if a["id"] == aid), None)
        cs = {
            "id": s["id"], "type": s.get("kind", "broll"), "line": line_ix,
            "image_prompt": act.get("pose", "") if talking else prod.get("detail", ""),
            "motion_prompt": act.get("text", ""), "emotion": act.get("mood", ""), "meaning": "", "note": act.get("note", ""),
            "overlay": texts[0].get("text", "") if texts else "", "cue": texts[0].get("on_word", "") if texts else "",
            "duration": s.get("secs", 3), "shot": (s.get("shot") or {}).get("framing", ""),
            "camera": (s.get("shot") or {}).get("camera", ""), "setting": place.get("spot", ""),
            "place": place_ix.get(place.get("place")) or None, "subtitles": s.get("subtitles", True),
            "cast": {"image": who.get("image", ""), "from_actor": who.get("from_actor")} if who and aid != "a1" else None,
            "image": pic.get("file", ""), "options": pic.get("options") or [], "st_image": pic.get("st", "idle"),
            "clip": vid.get("file", ""), "st_clip": vid.get("st", "idle"),
            "err": pic.get("err") or vid.get("err") or "",
        }
        if pic.get("made_from") is not None:
            cs["made_from"] = pic["made_from"]
        for part, d in (("picture", pic), ("video", vid)):      # what it was made from (prompts.fingerprint)
            if d.get("hash"):
                cs[f"{part}_hash"] = d["hash"]
        cs.update(s.get("more") or {})                          # face… (what the classic code adds to a scene)
        cscenes.append(cs)

    # the ad-wide parts of the old sheet: one value when every scene has the same, else per scene
    def common(get):
        vals = {get(s) for s in scenes}
        return vals.pop() if len(vals) == 1 else ""
    spot = common(lambda s: ((s.get("layers") or {}).get("place") or {}).get("spot", ""))
    if spot:
        for cs in cscenes:
            cs["setting"] = ""
    sheet = {"wardrobe": common(lambda s: ((s.get("layers") or {}).get("actor") or {}).get("wearing", "")),
             "place": spot, "light": "",
             "ambience": common(lambda s: ((s.get("layers") or {}).get("sound") or {}).get("ambience", ""))}
    c["music"] = t.get("music") or next((((s.get("layers") or {}).get("music") or {}).get("file", "")
                                         for s in scenes if (s.get("layers") or {}).get("music")), "")
    c["script"] = {"actor_prompt": main.get("description", ""), "sheet": sheet, "lines": lines, "scenes": cscenes} \
        if plan.get("written") or scenes else None
    return c


# ---------------------------------------------------------------- today's shape -> the timeline
def from_classic(t: dict, c: dict) -> dict:
    """The classic view `c` (maybe changed) written back into the timeline `t`. Returns the new timeline."""
    t = copy.deepcopy(t)
    c = copy.deepcopy(c)
    before = classic(t) if t.get("scenes") or (t.get("plan") or {}).get("written") else {}
    out = {k: v for k, v in c.items() if k not in _C_KEYS}
    out.update({k: t[k] for k in ("shape", "transitions", "last_id", "v1") if k in t})
    out["shape"] = SHAPE
    out.setdefault("transitions", [])
    out["ad"] = {**(t.get("ad") or {}), **{k: c[k] for k in _AD if k in c}}
    out["settings"] = {**{k: v for k, v in (t.get("settings") or {}).items() if k not in _SETTINGS},   # a setting taken
                       **{k: c[k] for k in _SETTINGS if k in c}}                                       # off stays off
    out["plan"] = {**(t.get("plan") or {}), "st": c.get("script_st", "idle"), "err": c.get("script_err", ""),
                   "written": c.get("script") is not None}
    out["take"] = {"file": c.get("take", ""), "new": bool(c.get("take_new")), "secs": c.get("take_secs", 0)}

    # the cast: the ad's actor is a1; the places keep their ids while they stay in the ad
    old_cast = t.get("cast") or {"actors": [], "places": []}
    sc = c.get("script") or {}
    a1 = {"id": "a1", **(c.get("actor") or {"image": "", "st": "idle", "err": ""}), "description": sc.get("actor_prompt", "")}
    actors = [a1]
    places, old_places = [], list(old_cast.get("places") or [])
    for pl in c.get("places") or []:
        same = next((o for o in old_places if o.get("from_place") == pl.get("from_place") and o.get("image") == pl.get("image")), None)
        if same:
            old_places.remove(same)
        places.append({"id": same["id"] if same else _next(places + old_places + (old_cast.get("places") or []), "p"),
                       **{k: v for k, v in pl.items() if k != "id"}})
    out["cast"] = {"actors": actors, "places": places}
    if c.get("place"):
        out["cast"]["new_place"] = c["place"]

    # the scenes, in the classic order; a scene keeps its id (and what the classic view can't say)
    olds = {s["id"]: s for s in t.get("scenes") or []}
    lines = sc.get("lines") or []
    sheet = sc.get("sheet") or {}
    bsheet = ((before.get("script") or {}).get("sheet")) or {}
    last = t.get("last_id", 0)
    used_lines = set()
    scenes = []
    cscenes = list(sc.get("scenes") or [])
    for i in range(len(lines)):                               # words not in any scene yet: a scene of their own
        if not any(s.get("line") == i for s in cscenes):
            cscenes.append({"type": "talking", "line": i})
    for cs in cscenes:
        sid = cs.get("id")
        base = copy.deepcopy(olds.get(sid)) if sid in olds else None
        fresh = base is None
        if fresh:
            last = max(last, _max_id(t)) + 1
            sid = f"s{last}"
            base = {"id": sid, "kind": "broll", "secs": 3, "shot": {"framing": "", "camera": ""}, "subtitles": True,
                    "layers": {}, "made": {}}
        b_cs = next((x for x in (before.get("script") or {}).get("scenes", []) if x.get("id") == sid), {})
        s = _scene_from_classic(base, cs, lines, sheet, {} if fresh else bsheet, c, {} if fresh else before, b_cs,
                                actors, old_cast, places)
        if cs.get("line") is not None:
            used_lines.add(cs["line"])
        scenes.append(s)
    out["scenes"] = scenes
    out["last_id"] = max(last, _max_id({"scenes": scenes}))
    if not scenes and c.get("music"):
        out["music"] = c["music"]                              # no scene to carry it yet
    return out


def _scene_from_classic(s, cs, lines, sheet, bsheet, c, before, b_cs, actors, old_cast, places) -> dict:
    kind = cs.get("type") if cs.get("type") in ("talking", "broll") else "broll"
    s["kind"] = kind
    s["secs"] = float(cs.get("duration") or s.get("secs") or 3)
    s["shot"] = {"framing": cs.get("shot", "") or "", "camera": cs.get("camera", "") or ""}
    s["subtitles"] = cs.get("subtitles", True) is not False
    L = s.setdefault("layers", {})
    made = s.setdefault("made", {})
    more = {k: v for k, v in cs.items() if k not in _C_SCENE}
    if more:
        s["more"] = more
    else:
        s.pop("more", None)

    # Actor: the ad's (a1), or a library actor for this scene only
    cast = cs.get("cast") or None
    aid = "a1"
    if cast and cast.get("image"):
        found = next((a for a in actors if a["id"] != "a1" and a.get("from_actor") == cast.get("from_actor")
                      and a.get("image") == cast.get("image")), None)
        if not found:
            olda = next((a for a in old_cast.get("actors") or [] if a["id"] != "a1" and a.get("from_actor") == cast.get("from_actor")
                         and a.get("image") == cast.get("image")), None)
            found = {"id": olda["id"] if olda and not any(a["id"] == olda["id"] for a in actors) else _next(actors + (old_cast.get("actors") or []), "a"),
                     "from_actor": cast.get("from_actor"), "image": cast.get("image", "")}
            actors.append(found)
        aid = found["id"]
    wearing = (L.get("actor") or {}).get("wearing", "")
    if not before or sheet.get("wardrobe", "") != bsheet.get("wardrobe", ""):   # a new scene, or the ad's clothes changed
        wearing = sheet.get("wardrobe", "")
    L["actor"] = {**(L.get("actor") or {}), "actor": aid, "wearing": wearing}

    # Place: which of the ad's places, and the spot in it
    k = cs.get("place") if isinstance(cs.get("place"), int) else 0
    spot = (cs.get("setting") or "") or sheet.get("place", "")
    pl = {**(L.get("place") or {}), "place": places[k]["id"] if 0 <= k < len(places) else (places[0]["id"] if places else ""),
          "spot": spot}
    if pl["place"] or pl["spot"]:
        L["place"] = pl
    else:
        L.pop("place", None)

    # Product (product shots) and Action: the planner's choices, as the cards show them
    talking = kind == "talking"
    act = dict(L.get("action") or {})
    if talking:
        act["pose"] = cs.get("image_prompt", "") or ""
    elif b_cs.get("type") == "talking":
        act["pose"] = ""                                         # the pose moved to the product's detail
    act["text"], act["mood"] = cs.get("motion_prompt", "") or "", cs.get("emotion", "") or ""
    note = (cs.get("note") or "").strip()
    if note:
        act["note"] = note
    else:
        act.pop("note", None)
    act.setdefault("chips", [])
    if any(act.get(f) for f in ("pose", "text", "mood", "chips", "note")):
        L["action"] = act
    else:
        L.pop("action", None)
    if not talking:
        L["product"] = {"photos": [], **(L.get("product") or {}), "detail": cs.get("image_prompt", "") or ""}
    elif b_cs.get("type") == "broll" and L.get("product"):
        L["product"]["detail"] = ""

    # Speech and its voice
    li = cs.get("line")
    if li is not None and 0 <= li < len(lines):
        ln = lines[li] if isinstance(lines[li], dict) else {"text": str(lines[li])}
        L["speech"] = {**(L.get("speech") or {}), "text": ln.get("text", ""), "recording": ln.get("recording", "") or ""}
        vo = {k: v for k, v in ln.items() if k not in _C_LINE}           # rec_secs, gain…
        vo.update(file=ln.get("converted", "") or "", secs=ln.get("duration", 0.0) or 0.0, st=ln.get("st", "idle") or "idle",
                  err=ln.get("err", "") or "")
        made["voice"] = vo
    else:
        L.pop("speech", None)
        made.pop("voice", None)

    # Text on screen: the classic label is the first one; the others stay
    texts = list(L.get("text") or [])
    if (cs.get("overlay") or "").strip():
        first = texts[0] if texts else {"at": 0}
        texts[:1] = [{**first, "text": cs["overlay"], "on_word": cs.get("cue", "") or ""}]
    elif texts:
        texts = texts[1:]
    if texts:
        L["text"] = texts
    else:
        L.pop("text", None)

    # Sound of the place and music: ad-wide in the classic view, so written only when changed there
    amb = sheet.get("ambience", "")
    if not before or amb != bsheet.get("ambience", ""):
        if amb:
            L["sound"] = {**(L.get("sound") or {}), "ambience": amb}
        else:
            L.pop("sound", None)
    music = c.get("music", "") or ""
    if not before or music != (before.get("music") or ""):
        if music:
            L["music"] = {"file": music}
        else:
            L.pop("music", None)

    # What was made: the picture and the video
    pic = {k: v for k, v in (made.get("picture") or {}).items() if k not in ("file", "options", "st", "err", "made_from", "hash")}
    pic.update(file=cs.get("image", "") or "", options=cs.get("options") or [], st=cs.get("st_image", "idle") or "idle")
    vid = {k: v for k, v in (made.get("video") or {}).items() if k not in ("file", "st", "err", "hash")}
    vid.update(file=cs.get("clip", "") or "", st=cs.get("st_clip", "idle") or "idle")
    err = cs.get("err", "") or ""
    pic["err"], vid["err"] = (err, "") if pic["st"] == "error" or (pic["st"] == "running" and vid["st"] != "error") else ("", err)
    if cs.get("made_from") is not None:
        pic["made_from"] = cs["made_from"]
    if cs.get("picture_hash"):
        pic["hash"] = cs["picture_hash"]
    if cs.get("video_hash"):
        vid["hash"] = cs["video_hash"]
    made["picture"], made["video"] = pic, vid
    return s


def _max_id(t: dict) -> int:
    n = 0
    for s in t.get("scenes") or []:
        try:
            n = max(n, int(str(s.get("id", "s0"))[1:]))
        except ValueError:
            pass
    return n


def _next(items: list[dict], prefix: str) -> str:
    n = 0
    for x in items:
        i = str(x.get("id", ""))
        if i.startswith(prefix) and i[1:].isdigit():
            n = max(n, int(i[1:]))
    return f"{prefix}{n + 1}"


# ---------------------------------------------------------------- the editor's changes (on the timeline)
def scene(t: dict, sid: str) -> dict:
    for s in t["scenes"]:
        if s["id"] == sid:
            return s
    raise KeyError(sid)


def index(t: dict, sid: str) -> int:
    return next(k for k, s in enumerate(t["scenes"]) if s["id"] == sid)


def new_id(t: dict) -> str:
    """A scene id never used before in this ad."""
    t["last_id"] = max(t.get("last_id", 0), _max_id(t)) + 1
    return f"s{t['last_id']}"


def add_scene(t: dict, at: int | None = None, kind: str = "broll", secs: float = 3) -> str:
    """A new scene with no layers (the AI decides), at position `at` (the end by default)."""
    sid = new_id(t)
    s = {"id": sid, "kind": kind, "secs": secs, "shot": {"framing": "", "camera": ""}, "subtitles": True,
         "layers": {}, "made": {}}
    t["scenes"].insert(len(t["scenes"]) if at is None else max(0, min(at, len(t["scenes"]))), s)
    return sid


def move_scene(t: dict, sid: str, to: int) -> None:
    """The scene moves with its layers and what was made."""
    s = t["scenes"].pop(index(t, sid))
    t["scenes"].insert(max(0, min(to, len(t["scenes"]))), s)


def delete_scene(t: dict, sid: str) -> None:
    """The scene goes with its layers. Its files stay until the ad is deleted."""
    t["scenes"].pop(index(t, sid))


def set_layer(t: dict, sids: list[str], kind: str, value) -> None:
    """Adds, fills or deletes (value None) one layer in each of the scenes. "Every scene" gives every id; each
    scene gets its own copy."""
    if kind not in LAYERS:
        raise ValueError(kind)
    for sid in sids:
        L = scene(t, sid).setdefault("layers", {})
        if value is None or (kind in LIST_LAYERS and not value):
            L.pop(kind, None)
        else:
            L[kind] = copy.deepcopy(value)


def split_scene(t: dict, sid: str, at: float) -> str:
    """Splits a scene at `at` seconds: a new scene after it with a copy of the layers that make the picture.
    The speech is cut at the word nearest the moment (by its share of the words); text and sounds go to the half
    they fall in, `at` shifted. Both halves keep the picture; the voice and the video are cut at the moment, so
    the halves point to the same files with where they start (`from`) and how long they last."""
    k = index(t, sid)
    a = t["scenes"][k]
    total = _length(a)
    if not 0 < at < total:
        raise ValueError("split outside the scene")
    b = {"id": new_id(t), "kind": a["kind"], "shot": copy.deepcopy(a.get("shot") or {}), "subtitles": a.get("subtitles", True),
         "layers": {}, "made": {}}
    La, Lb = a.setdefault("layers", {}), b["layers"]
    for kind in PICTURE_LAYERS + ("sound", "music"):
        if kind in La:
            Lb[kind] = copy.deepcopy(La[kind])
    if "speech" in La:
        words = (La["speech"].get("text") or "").split()
        cut = max(1, min(len(words) - 1, round(len(words) * at / total))) if len(words) > 1 else len(words)
        Lb["speech"] = {**La["speech"], "text": " ".join(words[cut:])}
        La["speech"] = {**La["speech"], "text": " ".join(words[:cut])}
    for kind in LIST_LAYERS:
        items = La.get(kind) or []
        first = [x for x in items if x.get("at", 0) < at]
        second = [{**x, "at": round(x.get("at", 0) - at, 3)} for x in items if x.get("at", 0) >= at]
        for L, part in ((La, first), (Lb, second)):
            if part:
                L[kind] = part
            else:
                L.pop(kind, None)
    ma = a.setdefault("made", {})
    for part in ("picture",):
        if part in ma:
            b["made"][part] = copy.deepcopy(ma[part])
    for part in ("voice", "video"):
        if part in ma:
            start = ma[part].get("from", 0)
            b["made"][part] = {**copy.deepcopy(ma[part]), "from": round(start + at, 3)}
            if ma[part].get("secs") is not None:
                b["made"][part]["secs"] = round(max(0.0, ma[part]["secs"] - at), 3)
                ma[part]["secs"] = round(at, 3)
    a["secs"], b["secs"] = round(at, 3), round(total - at, 3)
    t["scenes"].insert(k + 1, b)
    return b["id"]


def _length(s: dict) -> float:
    """How long a scene lasts: its voice when it has one, else its own length."""
    vo = (s.get("made") or {}).get("voice") or {}
    return float(vo.get("secs") or s.get("secs") or 3)


def for_browser(t: dict) -> dict:
    """What the browser may see of a timeline: no fingerprints, no usage rows, no working data (#41)."""
    t = copy.deepcopy(t)
    for k in ("fal_urls", "pending", "_version", "v1"):
        t.pop(k, None)
    for s in t.get("scenes") or []:
        for part in (s.get("made") or {}).values():
            if isinstance(part, dict):
                part.pop("hash", None)
                part.pop("usage_id", None)
    return t
