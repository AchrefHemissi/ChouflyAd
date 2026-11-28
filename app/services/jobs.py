"""Background jobs: each generation runs in a thread and writes its status into the ad's state.

A failed job stores only a code for the UI ({"code", "params", "ref"}); what went wrong in
detail goes to the log, under the same ref.
"""
import contextvars
import logging
import time
from concurrent.futures import ThreadPoolExecutor

from ..infrastructure import config
from . import assemble, generators, projects, script_writer
from .errors import AppError, new_ref, status

log = logging.getLogger("choufly.jobs")


class _Pool(ThreadPoolExecutor):
    """Runs each job with the context of the request that started it, so its log lines
    carry the same request id and user."""

    def submit(self, fn, /, *args, **kwargs):
        return super().submit(contextvars.copy_context().run, fn, *args, **kwargs)


pool = _Pool(max_workers=4)


def _run(pid, job, set_status, work):
    t0 = time.monotonic()
    log.info("job started job=%s ad=%s", job, pid)
    set_status("running", "")
    try:
        work()
    except AppError as e:   # expected (missing key, no credit…): the code says it all; provider failures carry a ref
        log.warning("job failed job=%s ad=%s code=%s params=%s ref=%s ms=%d",
                    job, pid, e.code, e.params, e.ref, (time.monotonic() - t0) * 1000)
        _safe_set(set_status, e.as_status(), pid, job)
    except Exception:  # noqa: BLE001  (a bug: keep the traceback, tell the person only that it failed)
        ref = new_ref()
        log.exception("job crashed job=%s ad=%s ref=%s", job, pid, ref)
        _safe_set(set_status, {"code": "unexpected", "params": {}, "ref": ref}, pid, job)
    else:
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

    def work():
        p = projects.load(pid)
        sc = script_writer.write_script(p["brand"], p["info"], _photos(pid))
        projects.set_script(pid, sc)
        projects.add_cost(pid, "script", 0 if config.MOCK_MODE else config.COST["script"])
        st("done", "")

    pool.submit(_run, pid, "script", st, work)


# ---- voice
def voice(pid, i):
    def st(s, e):
        with projects.edit(pid) as p:
            p["script"]["lines"][i]["st"], p["script"]["lines"][i]["err"] = s, e

    def work():
        rel, secs = generators.convert_voice(pid, i, projects.load(pid).get("voice_id", ""))
        with projects.edit(pid) as p:
            p["script"]["lines"][i].update(converted=rel, duration=secs, st="done", err="")
            for sc in p["script"]["scenes"]:  # new voice -> old lip-sync clip no longer matches
                if sc["type"] == "talking" and sc["line"] == i and sc["clip"]:
                    sc.update(clip="", st_clip="idle", err=status("voice_changed"))

    pool.submit(_run, pid, f"voice line={i + 1}", st, work)


# ---- actor
def actor(pid):
    def st(s, e):
        with projects.edit(pid) as p:
            p["actor"]["st"], p["actor"]["err"] = s, e

    def work():
        rel = generators.make_actor(pid)
        with projects.edit(pid) as p:
            p["actor"].update(image=rel, st="done", err="")

    pool.submit(_run, pid, "actor", st, work)


# ---- scene image / clip
def scene_image(pid, j):
    def st(s, e):
        with projects.edit(pid) as p:
            p["script"]["scenes"][j]["st_image"], p["script"]["scenes"][j]["err"] = s, e

    def work():
        rel = generators.make_scene_image(pid, j)
        with projects.edit(pid) as p:
            sc = p["script"]["scenes"][j]
            sc.update(image=rel, st_image="done", err="", clip="", st_clip="idle")

    pool.submit(_run, pid, f"scene image={j + 1}", st, work)


def scene_clip(pid, j):
    def st(s, e):
        with projects.edit(pid) as p:
            p["script"]["scenes"][j]["st_clip"], p["script"]["scenes"][j]["err"] = s, e

    def work():
        rel = generators.make_scene_clip(pid, j)
        with projects.edit(pid) as p:
            p["script"]["scenes"][j].update(clip=rel, st_clip="done", err="")

    pool.submit(_run, pid, f"scene clip={j + 1}", st, work)


# ---- final video
def final(pid):
    def st(s, e):
        with projects.edit(pid) as p:
            p["final"]["st"], p["final"]["err"] = s, e

    def work():
        rel = assemble.build(pid)
        with projects.edit(pid) as p:
            p["final"].update(video=rel, st="done", err="")

    pool.submit(_run, pid, "final video", st, work)


def all_missing_images(pid):
    for j, s in enumerate((projects.load(pid)["script"] or {}).get("scenes", [])):
        if not s["image"] and s["st_image"] != "running":
            scene_image(pid, j)


def all_missing_clips(pid):
    for j, s in enumerate((projects.load(pid)["script"] or {}).get("scenes", [])):
        if s["image"] and not s["clip"] and s["st_clip"] != "running":
            scene_clip(pid, j)
