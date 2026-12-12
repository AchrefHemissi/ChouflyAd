"""The text AI through OpenRouter: what is sent, what comes back, how failures are reported."""
import json

import httpx
import pytest

from app.infrastructure import config
from app.services import background, llm, scenario
from app.services.errors import AppError


def _post(status, body, seen, monkeypatch):
    """OpenRouter answers `body` with `status`; what was sent goes into `seen`."""
    def answer(request: httpx.Request) -> httpx.Response:
        seen.update(url=str(request.url), body=json.loads(request.content), headers=request.headers)
        return httpx.Response(status, json=body)
    fake = httpx.AsyncClient(transport=httpx.MockTransport(answer))
    monkeypatch.setattr(background, "http", lambda: fake)


def test_a_call_sends_the_model_text_and_photos_and_reads_the_answer(monkeypatch, tmp_path):
    from PIL import Image
    photo = tmp_path / "p.jpg"
    Image.new("RGB", (10, 10)).save(photo)
    seen = {}
    monkeypatch.setattr(config, "OPENROUTER_API_KEY", "k")
    _post(200, {"id": "gen-1", "choices": [{"message": {"content": "hi"}}],
                "usage": {"prompt_tokens": 5, "completion_tokens": 1, "cost": 0.001}}, seen, monkeypatch)
    text, usage, rid = llm.chat("sys", "hello", [photo])
    assert (text, rid, usage["cost"]) == ("hi", "gen-1", 0.001)
    assert seen["body"]["model"] == config.LLM_MODEL and seen["headers"]["Authorization"] == "Bearer k"
    parts = seen["body"]["messages"][1]["content"]
    assert parts[0]["image_url"]["url"].startswith("data:image/jpeg;base64,") and parts[1]["text"] == "hello"


def test_no_key_says_which_key(monkeypatch):
    monkeypatch.setattr(config, "OPENROUTER_API_KEY", "")
    with pytest.raises(AppError) as e:
        llm.chat("sys", "hello")
    assert e.value.code == "missing_key" and e.value.params["key"] == "OPENROUTER_API_KEY"


def test_no_credit_left_on_openrouter_is_an_alert(monkeypatch):
    monkeypatch.setattr(config, "OPENROUTER_API_KEY", "k")
    _post(402, {"error": {"code": 402, "message": "Insufficient credits"}}, {}, monkeypatch)
    with pytest.raises(AppError) as e:
        llm.chat("sys", "hello")
    assert e.value.code == "provider_quota"


def test_the_plan_uses_the_answer_of_the_model(monkeypatch):
    ws = scenario.words("Asma3 hedhy w 9oli chrayek. Baggy b 49 DT.")
    answer = json.dumps({"blocks": [{"first": 0, "last": 4, "type": "talking", "scenario": "he smiles"},
                                    {"first": 5, "last": len(ws) - 1, "type": "talking", "scenario": "he shows the price"}]})
    monkeypatch.setattr(config, "MOCK_MODE", False)
    monkeypatch.setattr(llm, "chat", lambda *a, **k: (answer, {"prompt_tokens": 1, "completion_tokens": 1, "cost": 0.0}, "gen"))
    monkeypatch.setattr(scenario.costs, "llm_call", lambda *a, **k: None)
    sc = scenario.plan(" ".join(ws))
    assert len(sc["scenes"]) == 1                                              # two talking blocks -> one clip
    assert sc["scenes"][0]["motion_prompt"] == "he smiles, then he shows the price" and sc["scenes"][0]["overlay"] == ""


def test_a_form_is_sent_and_a_model_that_cant_fill_one_answers_the_plain_way(monkeypatch):
    monkeypatch.setattr(config, "OPENROUTER_API_KEY", "k")
    sent = []

    def answer(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        sent.append(body)
        if "response_format" in body:
            return httpx.Response(404, json={"error": {"code": 404, "message": "No endpoints support response_format"}})
        return httpx.Response(200, json={"id": "g", "choices": [{"message": {"content": '{"reply": "hi"}'}}]})
    fake = httpx.AsyncClient(transport=httpx.MockTransport(answer))
    monkeypatch.setattr(background, "http", lambda: fake)
    form = {"type": "object", "properties": {"reply": {"type": "string"}}, "required": ["reply"], "additionalProperties": False}
    text, _, _ = llm.chat("sys", "hello", schema=form)
    assert text == '{"reply": "hi"}' and len(sent) == 2
    assert sent[0]["response_format"]["json_schema"] == {"name": "answer", "strict": True, "schema": form}
    assert sent[0]["provider"] == {"require_parameters": True} and "response_format" not in sent[1]


def test_without_a_form_nothing_changes(monkeypatch):
    monkeypatch.setattr(config, "OPENROUTER_API_KEY", "k")
    seen = {}
    _post(200, {"choices": [{"message": {"content": "hi"}}]}, seen, monkeypatch)
    llm.chat("sys", "hello")
    assert "response_format" not in seen["body"] and "provider" not in seen["body"]
