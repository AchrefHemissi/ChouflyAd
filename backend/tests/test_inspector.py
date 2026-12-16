"""The inspector (#90): each made picture is compared with the product's photos before its video is paid. The seller is
warned, no video starts by itself from a wrong picture, and the next picture is told what to correct."""
import json

import pytest

from app.infrastructure import config
from app.services import background, crew, generators, jobs, llm, media, projects
from tests.test_projects import new_ad

WRONG = {"fix": "The piping starts at mid-thigh.", "fr": "La ligne monte trop haut.", "en": "The line goes too high.", "ar": "الخط طالع برشا."}


def answer(*severities, **more) -> str:
    return json.dumps({"details": [], "differences": [{"what": f"d{k}", "severity": s} for k, s in enumerate(severities)],
                       **{k: "" for k in WRONG}, **more})


@pytest.fixture
def ad(client, user):
    """An ad of a talking scene and the product shot that follows it, with their pictures."""
    pid = new_ad(client)["id"]
    client.put(f"/api/projects/{pid}/script", json={"actor_prompt": "", "lines": [{"text": "a"}, {"text": "b"}],
                                                    "scenes": [{"type": "talking", "line": 0}, {"type": "broll", "line": 1}]})
    for f in ("p", "a", "s1", "s2"):
        media.placeholder_image(projects.pdir(pid) / "images" / f"{f}.jpg", f, (9, 9, 9))
    with projects.edit(pid) as p:
        p["photos"], p["actor"]["image"] = ["images/p.jpg"], "images/a.jpg"
        for s, f in zip(p["script"]["scenes"], ("s1", "s2")):
            s.update(image=f"images/{f}.jpg", st_image="done")
        for line in p["script"]["lines"]:
            line.update(converted="audio/x.mp3", duration=3.0, st="done")
    return pid


def warn(pid: str, picture: str) -> None:
    with projects.edit(pid) as p:
        p["checks"] = {picture: dict(WRONG)}


def test_only_a_serious_difference_is_told_to_the_seller(ad, monkeypatch):
    monkeypatch.setattr(config, "MOCK_MODE", False)
    monkeypatch.setattr(config, "OPENROUTER_API_KEY", "k")
    asked = []

    async def ai(system, text, images=None, max_tokens=0, model=None, schema=None, reasoning=None, **kw):
        asked.append((system, [f.name for f in images], model))
        if isinstance(ai.says, Exception):
            raise ai.says
        return ai.says, {}, "r"
    monkeypatch.setattr(llm, "achat", ai)
    look = lambda: background.run(crew.inspect(ad, ["images/p.jpg"], "images/s1.jpg"))  # noqa: E731
    ai.says = answer("small", "serious", **WRONG)
    assert look() == WRONG and asked[0] == (crew.INSPECTOR_ASK, ["p.jpg", "s1.jpg"], config.INSPECTOR_MODEL)   # the scene last
    ai.says = answer("serious", en="Only this.")
    assert look() == {"fix": "d0", "en": "Only this.", "fr": "Only this.", "ar": "Only this."}                   # never an empty warning
    for nothing in (answer(), answer("small", "small", **WRONG), "{cut", RuntimeError("no network")):
        ai.says = nothing
        assert look() is None                                                       # fine, or not checked: never held back
    n = len(asked)
    monkeypatch.setattr(config, "INSPECTOR_MODEL", "")
    assert look() is None and len(asked) == n                                        # turned off


def test_the_warning_is_shown_in_each_language_until_the_seller_keeps_the_picture(client, ad):
    seen = lambda: client.get(f"/api/projects/{ad}").json()  # noqa: E731
    assert [s["check"] for s in seen()["script"]["scenes"]] == [None, None]
    warn(ad, "images/s2.jpg")
    one, two = (s["check"] for s in seen()["script"]["scenes"])
    assert one is None and two == {k: WRONG[k] for k in ("fr", "en", "ar")}          # not the instruction for the AI
    assert "checks" not in seen()
    kept = client.post(f"/api/projects/{ad}/scenes/1/keep")
    assert kept.status_code == 200 and kept.json()["script"]["scenes"][1]["check"] is None
    with projects.edit(ad) as p:
        p["script"]["scenes"][1]["image"] = "images/s1.jpg"
    assert seen()["script"]["scenes"][1]["check"] is None                            # another picture: its own verdict


def test_the_verdict_comes_with_the_picture_and_the_next_one_is_told_what_to_correct(client, ad, monkeypatch):
    from app.repositories import usage
    from tests.waiting import wait_until
    sid = projects.sid_at(projects.load(ad), 0)

    async def found(pid, photos, picture):
        found.asked.append((photos, picture))
        return dict(WRONG)
    found.asked = []
    monkeypatch.setattr(crew, "inspect", found)
    with projects.edit(ad) as p:
        p["script"]["scenes"][0]["image"] = ""
    jobs.scene_image(ad, 0)
    wait_until(lambda: projects.load(ad)["script"]["scenes"][0]["image"], "the picture")
    first = projects.load(ad)["script"]["scenes"][0]["image"]
    assert found.asked == [(["images/p.jpg"], first)] and first.startswith(f"images/{sid}_")
    assert client.get(f"/api/projects/{ad}").json()["script"]["scenes"][0]["check"]["en"] == WRONG["en"]
    wait_until(lambda: not jobs.is_running(ad, f"scene image={sid}"), "the end of the job")
    jobs.scene_image(ad, 0)
    wait_until(lambda: projects.load(ad)["script"]["scenes"][0]["image"] != first, "the new picture")
    sent = [r["detail"]["prompt"] for r in usage.for_ad(ad) if r["step"] == "scene 1 image"]
    assert WRONG["fix"] not in sent[0] and WRONG["fix"] in sent[1]


@pytest.mark.parametrize("wrong", [True, False])
def test_no_video_starts_by_itself_from_a_wrong_picture(ad, monkeypatch, wrong):
    """"Make all the videos": the product shot's picture is made from the talking video, and its own video follows with
    nobody looking in between."""
    started = []
    with projects.edit(ad) as p:
        p["script"]["scenes"][1]["image"] = ""

    def picture(pid, j, then=None):
        with projects.edit(pid) as p:
            p["script"]["scenes"][j]["image"] = "images/s2.jpg"
        if wrong:
            warn(pid, "images/s2.jpg")
        then()
    monkeypatch.setattr(jobs, "scene_image", picture)
    monkeypatch.setattr(jobs, "scene_clip", lambda pid, j, **k: started.append(j))
    jobs._after_clip(ad, projects.sid_at(projects.load(ad), 0), and_next_clip=True)
    assert started == ([] if wrong else [1])
