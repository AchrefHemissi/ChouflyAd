"""Background jobs: each generation runs on the job loop and writes its status into the ad's state.

A job is a task on the job loop (services/background.py): it keeps the context of the request that started it,
so its log lines carry the same request id and user. A job's `work` is either async (it waits for the providers
with `await`) or a plain function, which then runs on a helper thread.

A failed job stores only a code for the UI ({"code", "params", "ref"}); what went wrong in
detail goes to the log, under the same ref.
"""
import asyncio
import contextvars
import inspect
import logging
import threading
import time

from ..infrastructure import config
from ..repositories import PASSING_ERRORS
from . import (actors, assemble, background, brands, credits, generators, naming, places, projects, prompts, scenario,
               script_writer)
from .errors import ALERTS, AppError, new_ref, raise_alert, status

log = logging.getLogger("choufly.jobs")


# What is generating right now, per ad: a second click on the same thing is refused (and never paid)
# until the first one is done. The one-take voice and a single line's voice can't run together.
_running: set[tuple[str, str]] = set()
_lock = threading.Lock()


def _clashes(pid: str, job: str) -> bool:
    mine = [j for p, j in _running if p == pid]
    if job in mine:
        return True
    if job == "voice take":
        return any(j.startswith("voice line") for j in mine)
    return job.startswith("voice line") and "voice take" in mine


def is_running(pid: str, job: str) -> bool:
    with _lock:
        return _clashes(pid, job)


def _start(pid, job, set_status, work, hold=None):
    """Runs a job in the background, once: refused while the same job runs, credits set aside
    only once it is accepted. `hold` is a function that sets the credits aside (or None: free)."""
    with _lock:
        if _clashes(pid, job):
            raise AppError("already_running")
        _running.add((pid, job))
    held = None
    try:
        held = hold() if hold else None
        set_status("running", "")      # at once, so the next page refresh already shows it running
        background.start(_run(pid, job, set_status, work, held))
    except Exception:
        credits.release(held)
        with _lock:
            _running.discard((pid, job))
        raise


async def _run(pid, job, set_status, work, hold=None):
    """A failed step gives its credits back; a successful one keeps them."""
    t0 = time.monotonic()
    log.info("job started job=%s ad=%s", job, pid)
    try:
        await _work(pid, job, set_status, work, hold, t0)
    finally:
        with _lock:
            _running.discard((pid, job))


async def _do(work) -> None:
    """Awaits an async `work`; runs a plain one on a helper thread."""
    if inspect.iscoroutinefunction(work):
        await work()
    else:
        await background.to_thread(work)


# The credits of the job running in this task.
# A paid step calls _deliver() as soon as the provider returns: the credits are taken at that moment, so a
# failure in the step's own code can never quietly give paid work back. If the result then can't be saved
# (our side: a bug, the disk, the database), _work gives the credits back itself, up to a daily limit.
_hold_now: contextvars.ContextVar = contextvars.ContextVar("hold_now", default=None)

# Saving is tried again after these pauses (seconds) when it fails for a passing reason (disk, database).
_RETRY_WAITS = (1, 3)


class _PaidNotSaved(Exception):
    """The provider delivered (and we paid), but the result could not be saved."""


async def _paid() -> None:
    await background.to_thread(credits.capture, _hold_now.get())


async def _deliver(save, *result) -> None:
    """Takes the credits for what the provider just delivered, then saves it, trying again on passing errors."""
    await _paid()
    for wait in (*_RETRY_WAITS, None):
        try:
            await background.to_thread(save, *result)
            return
        except PASSING_ERRORS as e:
            if wait is None:
                raise _PaidNotSaved() from e
            log.warning("saving failed, trying again in %ss: %r", wait, e)
            await asyncio.sleep(wait)
        except Exception as e:  # noqa: BLE001  (a bug, or the ad changed under the job: trying again won't help)
            raise _PaidNotSaved() from e


async def _work(pid, job, set_status, work, hold, t0):
    _hold_now.set(hold)
    try:
        await _do(work)
    except _PaidNotSaved as e:   # we paid the provider; the person got nothing: our fault, give it back
        ref = new_ref()
        log.error("paid step not saved job=%s ad=%s ref=%s", job, pid, ref, exc_info=e.__cause__)
        raise_alert(AppError("paid_not_saved", ref=ref, service="Saving"))
        given = await background.to_thread(credits.refund_unsaved, hold)
        err = {"code": "refunded" if given else "refund_review", "params": {}, "ref": ref}
        await background.to_thread(_safe_set, set_status, err, pid, job)
    except AppError as e:   # expected (missing key, no credit…): the code says it all; provider failures carry a ref
        if e.code in ALERTS and e.code not in ("provider_quota", "provider_auth"):   # those alert in provider_error()
            e.ref = e.ref or new_ref()
            raise_alert(e)
        log.log(logging.ERROR if e.code in ALERTS else logging.WARNING,
                "job failed job=%s ad=%s code=%s params=%s ref=%s ms=%d", job, pid, e.code, e.params, e.ref, (time.monotonic() - t0) * 1000)
        await background.to_thread(credits.release, hold)
        await background.to_thread(_safe_set, set_status, e.as_status(), pid, job)
    except Exception:  # noqa: BLE001  (a bug: keep the traceback, tell the person only that it failed)
        ref = new_ref()
        log.exception("job crashed job=%s ad=%s ref=%s", job, pid, ref)
        await background.to_thread(credits.release, hold)
        await background.to_thread(_safe_set, set_status, {"code": "unexpected", "params": {}, "ref": ref}, pid, job)
    else:
        await background.to_thread(credits.capture, hold)
        log.info("job done job=%s ad=%s ms=%d", job, pid, (time.monotonic() - t0) * 1000)


def _safe_set(set_status, err, pid, job):
    try:
        set_status("error", err)
    except Exception:  # noqa: BLE001  (e.g. the ad was deleted meanwhile)
        log.exception("could not save the failure job=%s ad=%s", job, pid)


def _photos(pid):
    p = projects.load(pid)
    return [projects.pdir(pid) / ph for ph in p["photos"]]


# ---- script
def script(pid):
    def st(s, e):
        with projects.edit(pid) as p:
            p["script_st"], p["script_err"] = s, e

    def save(sc):
        projects.set_script(pid, sc)
        st("done", "")

    async def work():
        p = await background.to_thread(projects.load, pid)
        photos = await background.to_thread(_photos, pid)
        sc = await script_writer.write_script(p["brand"], p["info"], photos, pid)
        await _deliver(save, sc)

    _start(pid, "script", st, work, lambda: credits.hold(pid, "script", credits.PRICE["script"]))


# ---- scenario (the person's text planned into blocks): quick, so it runs in the request itself
def plan(pid: str, text: str, lang: str = "fr") -> dict:
    """Once at a time per ad (a second click waits for the first), paid only if it works."""
    with _lock:
        if _clashes(pid, "plan"):
            raise AppError("already_running")
        _running.add((pid, "plan"))
    try:
        held = credits.hold(pid, "plan", credits.PRICE["plan"])
        try:
            p = projects.load(pid)
            kit = brands.for_ad(p)
            brand = f"{kit['name']}. About the brand: {kit['description']}" if kit and kit["description"] else p.get("brand", "")
            out = scenario.plan(text, brand, p.get("info", ""), _photos(pid), pid, p.get("format", "auto"), lang)
        except Exception:
            credits.release(held)
            raise
        credits.capture(held)
        return out
    finally:
        with _lock:
            _running.discard((pid, "plan"))


# ---- voice
def voice(pid, i):
    """Line i's voice. Found by its scene's id while it is made, so a scene that moves meanwhile keeps it."""
    p0 = projects.load(pid)
    sid = projects.sid_of_line(p0, i)

    def st(s, e):
        with projects.edit(pid) as p:
            line = projects.line_of(p, sid)
            line["st"], line["err"] = s, e

    def save(rel, secs):
        with projects.edit(pid) as p:
            projects.line_of(p, sid).update(converted=rel, duration=secs, st="done", err="")
            sc = projects.scene_of(p, sid)    # new voice -> old lip-sync clip no longer matches
            if sc["type"] == "talking" and sc["clip"]:
                sc.update(clip="", st_clip="idle", err=status("voice_changed"))

    async def work():
        voice_id = (await background.to_thread(projects.load, pid)).get("voice_id", "")
        out = await generators.convert_voice(pid, sid, voice_id)
        await _deliver(save, *out)

    secs = projects.line_of(p0, sid).get("rec_secs") or 0
    if secs > credits.MAX_LINE_SECS:
        raise AppError("recording_too_long", max=credits.MAX_LINE_SECS)
    _start(pid, f"voice line={sid}", st, work, lambda: credits.hold(pid, f"voice line {i + 1}", credits.voice_price(secs)))


# ---- the whole script in one take
def take(pid):
    secs = projects.load(pid).get("take_secs") or 0
    if secs > credits.MAX_TAKE_SECS:
        raise AppError("recording_too_long", max=credits.MAX_TAKE_SECS)

    def st(s, e):
        with projects.edit(pid) as p:
            for l in p["script"]["lines"]:
                l["st"], l["err"] = s, e

    def save(pieces):
        with projects.edit(pid) as p:
            p["take_new"] = False
            for sid, rec, rel, secs in pieces:            # each piece goes to the scene that says it
                projects.line_of(p, sid).update(recording=rec, rec_secs=round(secs, 2), converted=rel,
                                                duration=secs, st="done", err="")
            for sc in p["script"]["scenes"]:   # new voice -> old lip-sync clips no longer match
                if sc["type"] == "talking" and sc["clip"]:
                    sc.update(clip="", st_clip="idle", err=status("voice_changed"))

    async def work():
        voice_id = (await background.to_thread(projects.load, pid)).get("voice_id", "")
        out = await generators.convert_take(pid, voice_id)
        await _deliver(save, out)

    _start(pid, "voice take", st, work, lambda: credits.hold(pid, "voice (one take)", credits.voice_price(secs)))


# ---- actor
def actor(pid, description: str | None = None):
    """The ad's actor. With the default description and a default actor in the library: that one,
    free and at once. Otherwise a new face is made (paid once) and kept in the library for next time."""
    p = projects.load(pid)
    if description is not None:                      # a description typed for a new actor
        with projects.edit(pid) as q:
            q["script"]["actor_prompt"] = description.strip()
        p = projects.load(pid)
    prompt = prompts.actor(p["script"])
    if description is None and actors.is_default_prompt(prompt) and actors.default():
        actors.use(pid, p["owner_id"], actors.default()["id"])
        return

    def st(s, e):
        with projects.edit(pid) as q:
            q["actor"]["st"], q["actor"]["err"] = s, e

    def save(rels):
        try:     # the first face goes into the library; picking another one replaces it there
            a = actors.keep(pid, rels[0], p["owner_id"], prompt)
            kept, kept_at = a["id"], a["created_at"]
        except Exception:  # noqa: BLE001  (the ad has its actor; the library copy is a bonus)
            log.exception("actor not kept in the library ad=%s", pid)
            kept = kept_at = None
        with projects.edit(pid) as q:
            q["actor"].update(image=rels[0], st="done", err="", from_actor=kept, made=kept, made_at=kept_at,
                              options=rels if len(rels) > 1 else [])
        _name_later("actor", pid, kept, rels[0])

    async def work():
        out = await generators.make_actor(pid)
        await _deliver(save, out)

    _start(pid, "actor", st, work,
           lambda: credits.hold(pid, "actor image", credits.PRICE["image"] * config.ACTOR_IMAGE_OPTIONS))


def pick_actor(pid: str, k: int) -> None:
    """The person picks one of the faces just made (free)."""
    if is_running(pid, "actor"):
        raise AppError("already_running")
    with projects.edit(pid) as p:
        opts = p["actor"].get("options") or []
        if not 0 <= k < len(opts):
            raise AppError("not_found")
        p["actor"]["image"] = opts[k]
        made, made_at, owner = p["actor"].get("made"), p["actor"].get("made_at"), p["owner_id"]
    if made:
        try:
            actors.replace_picture(pid, made, opts[k], owner, made_at)
        except Exception:  # noqa: BLE001
            log.exception("library face not replaced ad=%s", pid)


def _name_later(kind: str, pid: str, item_id, rel: str) -> None:
    """Names a just-kept actor or place in the background: the person never waits for it."""
    if not item_id:
        return
    picture = projects.pdir(pid) / rel

    async def work():
        try:
            await (naming.name_actor if kind == "actor" else naming.name_place)(pid, item_id, picture)
        except Exception:  # noqa: BLE001
            log.warning("could not name %s %s", kind, item_id, exc_info=True)
    try:     # called once the picture is saved: never fails the step
        background.start(work())
    except Exception:  # noqa: BLE001
        log.warning("could not start naming %s %s", kind, item_id, exc_info=True)


# ---- the place
def place(pid: str, description: str | None = None) -> None:
    """The place of the ad, as pictures to choose from (paid once). Every scene picture is then made in it."""
    with projects.edit(pid) as q:
        q.setdefault("place", {"image": "", "options": [], "st": "idle", "err": "", "description": ""})
        if description is not None:
            q["place"]["description"] = description.strip()

    def st(s, e):
        with projects.edit(pid) as q:
            q["place"]["st"], q["place"]["err"] = s, e

    def save(rels):
        q0 = projects.load(pid)
        desc = prompts.place_text(q0.get("script") or {}, q0["place"].get("description", ""))
        try:     # the first one goes into the library; picking another one replaces it there
            pl = places.keep(pid, rels[0], q0["owner_id"], desc)
            kept, kept_at = pl["id"], pl["created_at"]
        except Exception:  # noqa: BLE001
            log.exception("place not kept in the library ad=%s", pid)
            kept = kept_at = None
        with projects.edit(pid) as q:
            q["place"].update(image=rels[0], options=rels if len(rels) > 1 else [], st="done", err="",
                              made=kept, made_at=kept_at, from_place=kept)
        _name_later("place", pid, kept, rels[0])

    async def work():
        out = await generators.make_place(pid)
        await _deliver(save, out)

    _start(pid, "place", st, work,
           lambda: credits.hold(pid, "place image", credits.PRICE["image"] * config.PLACE_IMAGE_OPTIONS))


def pick_place(pid: str, k: int) -> None:
    if is_running(pid, "place"):
        raise AppError("already_running")
    with projects.edit(pid) as p:
        opts = (p.get("place") or {}).get("options") or []
        if not 0 <= k < len(opts):
            raise AppError("not_found")
        p["place"]["image"] = opts[k]
        made, made_at, owner = p["place"].get("made"), p["place"].get("made_at"), p["owner_id"]
    if made:
        try:
            places.replace_picture(pid, made, opts[k], owner, made_at)
        except Exception:  # noqa: BLE001
            log.exception("library place not replaced ad=%s", pid)


def actor_from_photo(pid: str, user_id: int, src_rel: str, improve: bool) -> None:
    """The actor from a real person's photo (the person confirmed that person agreed). As it is: free and at once.
    Improved: the AI makes a clean portrait of the same person (one picture). Either way it joins the account's
    library, private to it."""
    p = projects.load(pid)
    consent = {"at": time.time(), "user": user_id}
    log.info("actor from a real person's photo ad=%s user=%s improve=%s (consent confirmed)", pid, user_id, improve)
    label = actors.PHOTO_LABEL

    def done(rel):
        try:
            kept = actors.keep(pid, rel, p["owner_id"], label)["id"]
        except Exception:  # noqa: BLE001
            log.exception("actor not kept in the library ad=%s", pid)
            kept = None
        with projects.edit(pid) as q:
            q["actor"].update(image=rel, st="done", err="", from_actor=kept, consent=consent)
            if q.get("script"):
                q["script"]["actor_prompt"] = label
        _name_later("actor", pid, kept, rel)

    if not improve:
        done(generators.actor_photo(pid, projects.pdir(pid) / src_rel))
        return

    def st(s, e):
        with projects.edit(pid) as q:
            q["actor"]["st"], q["actor"]["err"] = s, e

    async def work():
        base = await background.to_thread(generators.actor_photo, pid, projects.pdir(pid) / src_rel)  # upright and 9:16 first
        out = await generators.make_actor_from_photo(pid, base)
        await _deliver(done, out)

    _start(pid, "actor", st, work, lambda: credits.hold(pid, "actor image", config.CREDITS_PER_SCENE_IMAGE))


# ---- scene image / clip
def made_from(p: dict, j: int) -> dict:
    """Who and where a scene's picture shows, as it is now: kept with the picture, so the timeline can tell
    when the scene's actor or place changed after the picture was made."""
    sc = p["script"]["scenes"][j]
    pls = projects.ad_places(p)
    k = credits.place_of(sc)
    here = pls[k] if k < len(pls) else (pls[0] if pls else {})
    return {"actor": credits.actor_of(sc) or (p.get("actor") or {}).get("from_actor"),
            "place": here.get("from_place") or here.get("image") or None}


def _follow_anchor(scenes: list[dict], j: int) -> None:
    """A new picture on the anchor scene: the talking scenes that share it follow."""
    if j != credits.anchor(scenes):
        return
    rel = scenes[j]["image"]
    for k, sc in enumerate(scenes):
        if credits.shares_anchor(scenes, k) and sc.get("image") and sc["image"] != rel:
            sc.update(image=rel, clip="", st_clip="idle", err=status("image_changed"), made_from=scenes[j].get("made_from"),
                      picture_hash=None)              # it follows the anchor: the anchor's own status covers it


def pick_image(pid: str, j: int, k: int) -> None:
    """The person picks one of the scene's starting pictures (free). Its video, if any, no longer matches."""
    sid = projects.sid_at(projects.load(pid), j)
    if is_running(pid, f"scene image={sid}") or is_running(pid, f"scene clip={sid}"):
        raise AppError("already_running")
    with projects.edit(pid) as p:
        j = projects.at(p, sid)
        scenes = p["script"]["scenes"]
        opts = scenes[j].get("options") or []
        if not 0 <= k < len(opts):
            raise AppError("not_found")
        if scenes[j]["image"] != opts[k]:
            scenes[j].update(image=opts[k], clip="", st_clip="idle", err="")
            _follow_anchor(scenes, j)


def need_cast(p: dict, js) -> None:
    """#50: a scene's picture shows the product and the actor: both are chosen first (refused before any credit)."""
    if not p.get("photos"):
        raise AppError("product_first")
    scenes = p["script"]["scenes"]
    if not all((scenes[j].get("cast") or {}).get("image") or (p.get("actor") or {}).get("image") for j in js):
        raise AppError("actor_first")


def scene_image(pid, j, then=None):
    """Scene j's starting pictures. The scene is found by its id while they are made."""
    p0 = projects.load(pid)
    script = p0["script"]
    sid = projects.sid_at(p0, j)
    need_cast(p0, [j])
    a = credits.anchor(script["scenes"])
    if j != a and not script["scenes"][a].get("image"):
        raise AppError("anchor_first", n=a + 1)        # refused before anything is set aside
    price = credits.image_price(script, j)
    fp = prompts.fingerprint(projects.load_timeline(pid), sid, "picture")     # what it is made from, at the start

    def st(s, e):
        with projects.edit(pid) as p:
            sc = projects.scene_of(p, sid)
            sc["st_image"], sc["err"] = s, e

    def save(rels):
        with projects.edit(pid) as p:
            scenes, k = p["script"]["scenes"], projects.at(p, sid)
            scenes[k].update(image=rels[0], options=rels if len(rels) > 1 else [], st_image="done", err="",
                             clip="", st_clip="idle", made_from=made_from(p, k), picture_hash=fp, video_hash=None)
            _follow_anchor(scenes, k)
        if then:
            try:
                then()          # e.g. start the other scenes: its failure must not undo this image
            except Exception:  # noqa: BLE001
                log.exception("follow-up after scene image failed ad=%s", pid)

    async def work():
        out = await generators.make_scene_image(pid, sid)
        await _deliver(save, out)

    _start(pid, f"scene image={sid}", st, work,
           (lambda: credits.hold(pid, f"scene {j + 1} image", price)) if price else None)


def scene_clip(pid, j, and_next_clip: bool = False):
    """One scene's video. A product shot right after it that waits for it gets its picture then
    (from this clip's last frame), and its video too when all the videos were asked for."""
    q = projects.load(pid)
    sid = projects.sid_at(q, j)
    fp = prompts.fingerprint(projects.load_timeline(pid), sid, "video", credits.quality_of(q))

    def st(s, e):
        with projects.edit(pid) as p:
            sc = projects.scene_of(p, sid)
            sc["st_clip"], sc["err"] = s, e

    def save(rel):
        with projects.edit(pid) as p:
            projects.scene_of(p, sid).update(clip=rel, st_clip="done", err="", video_hash=fp)
        try:
            _after_clip(pid, sid, and_next_clip)   # the clip is saved: a failure here must not undo (or refund) it
        except Exception:  # noqa: BLE001
            log.exception("follow-up after scene clip failed ad=%s", pid)

    async def work():
        out = await generators.make_scene_clip(pid, sid)
        await _deliver(save, out)

    price = credits.clip_price(q["script"], j, credits.quality_of(q))
    _start(pid, f"scene clip={sid}", st, work, lambda: credits.hold(pid, f"scene {j + 1} clip", price))


def _after_clip(pid: str, sid: str, and_next_clip: bool) -> None:
    p = projects.load(pid)
    scenes = p["script"]["scenes"]
    k = projects.at(p, sid) + 1
    if not (credits.follows_talking(scenes, k) and not scenes[k].get("image")
            and not is_running(pid, f"scene image={scenes[k]['id']}")):
        return
    then = (lambda: scene_clip(pid, k)) if and_next_clip else None
    try:
        scene_image(pid, k, then=then)
    except Exception:  # noqa: BLE001  (e.g. no credit left: the scene shows its button, nothing is lost)
        log.warning("product shot after scene %s not started ad=%s", sid, pid, exc_info=True)


# ---- final video
def final(pid):
    def st(s, e):
        with projects.edit(pid) as p:
            p["final"]["st"], p["final"]["err"] = s, e

    made_of = {}

    def save(amb):
        rel = assemble.build(pid, amb)
        with projects.edit(pid) as p:
            p["final"].update(video=rel, st="done", err="", of=made_of.get("of", ""))

    async def work():
        p = await background.to_thread(projects.load, pid)
        made_of["of"] = projects.final_inputs(p)      # what it is built from, read when the build starts
        amb = None
        if p.get("ambience", True):
            amb = await generators.ambience(pid, ((p.get("script") or {}).get("sheet") or {}).get("ambience", ""))
        await background.to_thread(save, amb)

    _start(pid, "final video", st, work)        # putting the video together is free


def all_missing_images(pid):
    """The anchor scene first (it sets the place and the clothes), then all the others from it."""
    p = projects.load(pid)
    script = p["script"] or {}
    scenes = script.get("scenes", [])
    todo = [j for j, s in enumerate(scenes)
            if not s["image"] and s["st_image"] != "running" and not is_running(pid, f"scene image={s['id']}")
            and not credits.waits_for_clip(scenes, j)]     # made from the end of the video before it, later
    need_cast(p, todo)
    credits.ensure(pid, sum(credits.image_price(script, j) for j in todo))   # all or nothing
    a = credits.anchor(scenes)
    if not scenes[a].get("image"):
        if a in todo:
            scene_image(pid, a, then=lambda: all_missing_images(pid))
        return                      # the anchor is on its way: the others start when it is done
    for j in todo:
        if not is_running(pid, f"scene image={scenes[j]['id']}"):   # a second "make all" while the first one runs
            scene_image(pid, j)


def all_missing_clips(pid):
    script = projects.load(pid)["script"] or {}
    scenes = script.get("scenes", [])
    todo = [j for j, s in enumerate(scenes)
            if s["image"] and not s["clip"] and s["st_clip"] != "running" and not is_running(pid, f"scene clip={s['id']}")]
    later = [k for k in range(len(scenes)) if credits.waits_for_clip(scenes, k)]   # picture + video once their turn comes
    quality = credits.quality_of(projects.load(pid))
    credits.ensure(pid, sum(credits.clip_price(script, j, quality) for j in todo)
                   + sum(credits.image_price(script, k) + credits.clip_price(script, k, quality) for k in later))
    for j in todo:
        if not is_running(pid, f"scene clip={scenes[j]['id']}"):
            scene_clip(pid, j, and_next_clip=True)
