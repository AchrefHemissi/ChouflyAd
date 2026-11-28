"""Background jobs: each generation runs in a thread and writes its status into project.json."""
import traceback
from concurrent.futures import ThreadPoolExecutor

from ..infrastructure import config
from . import assemble, generators, projects, script_writer

pool = ThreadPoolExecutor(max_workers=4)


def _run(pid, set_status, work):
    set_status("running", "")
    try:
        work()
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        set_status("error", str(e)[:500])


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

    pool.submit(_run, pid, st, work)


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
                    sc.update(clip="", st_clip="idle", err="Voice changed: make this clip again.")

    pool.submit(_run, pid, st, work)


# ---- actor
def actor(pid):
    def st(s, e):
        with projects.edit(pid) as p:
            p["actor"]["st"], p["actor"]["err"] = s, e

    def work():
        rel = generators.make_actor(pid)
        with projects.edit(pid) as p:
            p["actor"].update(image=rel, st="done", err="")

    pool.submit(_run, pid, st, work)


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

    pool.submit(_run, pid, st, work)


def scene_clip(pid, j):
    def st(s, e):
        with projects.edit(pid) as p:
            p["script"]["scenes"][j]["st_clip"], p["script"]["scenes"][j]["err"] = s, e

    def work():
        rel = generators.make_scene_clip(pid, j)
        with projects.edit(pid) as p:
            p["script"]["scenes"][j].update(clip=rel, st_clip="done", err="")

    pool.submit(_run, pid, st, work)


# ---- final video
def final(pid):
    def st(s, e):
        with projects.edit(pid) as p:
            p["final"]["st"], p["final"]["err"] = s, e

    def work():
        rel = assemble.build(pid)
        with projects.edit(pid) as p:
            p["final"].update(video=rel, st="done", err="")

    pool.submit(_run, pid, st, work)


def all_missing_images(pid):
    for j, s in enumerate((projects.load(pid)["script"] or {}).get("scenes", [])):
        if not s["image"] and s["st_image"] != "running":
            scene_image(pid, j)


def all_missing_clips(pid):
    for j, s in enumerate((projects.load(pid)["script"] or {}).get("scenes", [])):
        if s["image"] and not s["clip"] and s["st_clip"] != "running":
            scene_clip(pid, j)
