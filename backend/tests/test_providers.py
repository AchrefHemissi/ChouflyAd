"""Models run on providers chosen by a setting; a provider that fails hands the task to the next one."""
import datetime as dt
import json

import httpx
import pytest

from app.infrastructure import config
from app.services import background, costs, generators, projects, providers
from app.services.errors import AppError
from app.services.providers import byteplus
from tests.test_projects import new_ad


class Fake(providers.Provider):
    def __init__(self, name, *, ok=True, refuse=False, fail=False, slow=False, keys=True, price=(0.1, "second")):
        self.name, self.label = name, name
        self.ok, self.refuse, self.fail, self.slow, self.keys, self._price = ok, refuse, fail, slow, keys, price
        self.sent = []

    def available(self):
        return self.keys

    async def submit(self, model, args):
        if self.refuse:
            raise AppError("provider_error", service=self.name)
        self.sent.append((model, args))
        return f"t{len(self.sent)}"

    async def status(self, model, task):
        return "failed" if self.fail else "running" if self.slow else "done"

    async def result(self, model, task):
        return {"video": {"url": f"https://{self.name}/v.mp4"}}

    def price(self, model):
        return self._price


@pytest.fixture
def fakes(monkeypatch):
    providers.get("fal")                                   # load the real ones first
    made = {}

    def add(name, **kw):
        made[name] = Fake(name, **kw)
        monkeypatch.setitem(providers.REGISTRY, name, made[name])
        return made[name]
    return add


def test_a_model_without_a_route_runs_on_fal(monkeypatch):
    monkeypatch.setattr(config, "FAL_KEY", "x")
    assert [(r.provider.name, r.model) for r in providers.routes("fal-ai/some/model")] == [("fal", "fal-ai/some/model")]


def test_providers_without_keys_are_skipped(fakes, monkeypatch):
    fakes("aa", keys=False)
    fakes("bb")
    monkeypatch.setitem(config.AI_ROUTES, "m", ["aa:m-a", "bb:m-b"])
    assert [(r.provider.name, r.model) for r in providers.routes("m")] == [("bb", "m-b")]


def test_a_refused_or_failed_task_goes_to_the_next_provider_and_is_billed_there(client, user, fakes, monkeypatch):
    a, b = fakes("aa", refuse=True), fakes("bb", price=(0.05, "second"))
    monkeypatch.setitem(config.AI_ROUTES, "m", ["aa:m-a", "bb:m-b"])
    ad = new_ad(client)
    res, rid = background.run(generators._fal("m", {"image_url": "i", "audio_url": "a"}, ad["id"], "scene0_clip"))
    assert res == {"video": {"url": "https://bb/v.mp4"}} and rid == "bb:t1" and b.sent[0][0] == "m-b"
    generators._cost_once(ad["id"], "scene0_clip", "scene 1 lip sync", "m", rid, seconds=4.0)
    line = [c for c in costs.repo.for_ad(ad["id"]) if c["step"] == "scene 1 lip sync"][-1]
    assert line["provider"] == "bb" and line["model"] == "m-b" and abs(line["cost_usd"] - 0.2) < 1e-9

    a.refuse, a.fail = False, True                     # accepted, then failed: the next one takes it
    res, rid = background.run(generators._fal("m", {"image_url": "i2", "audio_url": "a"}, ad["id"], "scene1_clip"))
    assert rid == "bb:t2"


def test_a_slow_task_stays_where_it_is(client, user, fakes, monkeypatch):
    fakes("aa", slow=True)
    b = fakes("bb")
    monkeypatch.setitem(config.AI_ROUTES, "m", ["aa:m-a", "bb:m-b"])
    monkeypatch.setattr(config, "FAL_WAIT", 0)
    ad = new_ad(client)
    with pytest.raises(AppError) as e:
        background.run(generators._fal("m", {"x": 1}, ad["id"], "scene0_clip"))
    assert e.value.code == "provider_slow" and b.sent == []          # never sent twice: it would bill twice
    assert projects.load(ad["id"])["pending"]["scene0_clip"]["rid"] == "aa:t1"   # the next click collects it


def test_byteplus_signs_its_requests_and_reads_its_answers(monkeypatch):
    when = dt.datetime(2026, 11, 30, 8, 0, 0, tzinfo=dt.timezone.utc)
    q = {"Action": "CVSync2AsyncSubmitTask", "Version": "2024-06-06"}
    h1 = byteplus.sign("POST", q, b'{"a":1}', "AK", "SK", when)
    h2 = byteplus.sign("POST", q, b'{"a":1}', "AK", "SK", when)
    assert h1 == h2 and h1["X-Date"] == "20261130T080000Z"
    assert h1["Authorization"].startswith("HMAC-SHA256 Credential=AK/20261130/ap-singapore-1/cv/request, "
                                          "SignedHeaders=content-type;host;x-content-sha256;x-date, Signature=")
    assert byteplus.sign("POST", q, b'{"a":2}', "AK", "SK", when)["Authorization"] != h1["Authorization"]
    assert byteplus.to_body("realman_avatar_picture_omni15_cv", {"image_url": "i", "audio_url": "a", "prompt": "smile",
                                                                "resolution": "1080p"}) == \
        {"req_key": "realman_avatar_picture_omni15_cv", "image_url": "i", "audio_url": "a", "prompt": "smile"}

    calls = []

    def answer(request: httpx.Request) -> httpx.Response:
        action = request.url.params["Action"]
        calls.append(action)
        assert request.headers["Authorization"].startswith("HMAC-SHA256 Credential=AK/")
        data = {"task_id": "777"} if action == "CVSync2AsyncSubmitTask" else {"status": "done", "video_url": "https://bp/v.mp4"}
        return httpx.Response(200, json={"code": 10000, "data": data})
    fake = httpx.AsyncClient(transport=httpx.MockTransport(answer))
    monkeypatch.setattr(background, "http", lambda: fake)
    monkeypatch.setenv("BYTEPLUS_ACCESS_KEY", "AK")
    monkeypatch.setenv("BYTEPLUS_SECRET_KEY", "SK")
    bp = providers.get("byteplus")
    assert bp.available()
    task = background.run(bp.submit("realman_avatar_picture_omni15_cv", {"image_url": "i", "audio_url": "a"}))
    assert task == "777" and background.run(bp.status("m", task)) == "done"
    assert background.run(bp.result("m", task)) == {"video": {"url": "https://bp/v.mp4"}}
    assert calls == ["CVSync2AsyncSubmitTask", "CVSync2AsyncGetResult", "CVSync2AsyncGetResult"]
    assert bp.price("realman_avatar_picture_omni15_cv") == (0.12, "second")


def test_omnihuman_15_goes_to_byteplus_first_when_its_keys_are_set(monkeypatch):
    monkeypatch.setattr(config, "FAL_KEY", "x")
    monkeypatch.delenv("BYTEPLUS_ACCESS_KEY", raising=False)
    assert [r.provider.name for r in providers.routes("fal-ai/bytedance/omnihuman/v1.5")] == ["fal"]
    monkeypatch.setenv("BYTEPLUS_ACCESS_KEY", "AK")
    monkeypatch.setenv("BYTEPLUS_SECRET_KEY", "SK")
    assert [r.provider.name for r in providers.routes("fal-ai/bytedance/omnihuman/v1.5")] == ["byteplus", "fal"]


def test_omnihuman_v2_goes_to_byteplus_when_its_keys_are_set_else_to_fal(monkeypatch):
    """The same model, about a third cheaper at BytePlus; without BytePlus keys nothing changes."""
    from app.services.providers import byteplus
    monkeypatch.setattr(config, "FAL_KEY", "x")      # fal must count as available: this must not depend on .env
    monkeypatch.delenv("BYTEPLUS_ACCESS_KEY", raising=False)
    monkeypatch.delenv("BYTEPLUS_SECRET_KEY", raising=False)
    assert [(r.provider.name, r.model) for r in providers.routes("bytedance/omnihuman/v2")] == \
        [("fal", "bytedance/omnihuman/v2")]
    monkeypatch.setenv("BYTEPLUS_ACCESS_KEY", "ak")
    monkeypatch.setenv("BYTEPLUS_SECRET_KEY", "sk")
    assert [(r.provider.name, r.model) for r in providers.routes("bytedance/omnihuman/v2")][0] == \
        ("byteplus", "realman_avatar_picture_omni20_cv")
    assert byteplus.PRICES["realman_avatar_picture_omni20_cv"] == (0.07, "second")
