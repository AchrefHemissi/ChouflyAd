"""The ad's size follows its quality: HD in 1080p (its clips are made at 1080p), Standard in 720p."""
import json
import subprocess

from app.infrastructure import config
from app.services import credits
from tests.ads import build_ad, recording


def size(video):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                          "-of", "json", str(video)], capture_output=True, text=True, check=True).stdout
    s = json.loads(out)["streams"][0]
    return s["width"], s["height"]


def test_a_standard_ad_is_720p_and_an_hd_ad_is_1080p(client, user, tmp_path):
    rec = [recording(tmp_path / "l.wav", ("tone", 1.5))]
    assert size(build_ad(client, tmp_path, rec)) == (720, 1280)                 # the free trial makes Standard
    credits.give_pack(user["id"], "starter")                                    # HD comes with a pack
    assert size(build_ad(client, tmp_path, rec, quality="hd")) == (1080, 1920)


def test_video_size_can_still_force_one_size(monkeypatch):
    monkeypatch.setattr(config, "_FORCED_SIZE", "720")
    assert config.video_size("hd") == (720, 1280)
    monkeypatch.setattr(config, "_FORCED_SIZE", "")
    assert config.video_size("hd") == (1080, 1920) and config.video_size("standard") == (720, 1280)
