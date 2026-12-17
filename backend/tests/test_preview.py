"""The live preview looks and sounds like the final video (decision 010): the same font file, the face and the
voice loudness measured once and used by both, the place's sound ready to play."""
from app.infrastructure import config
from app.services import assemble, projects
from tests.ads import build_ad, recording
from tests.test_projects import new_ad


def test_the_preview_and_the_video_use_the_same_font_file(client, user):
    assert config.FONT_CANDIDATES[1] == str(config.AD_FONT) and config.AD_FONT.is_file()
    r = client.get("/api/preview/font")
    assert r.status_code == 200 and r.content == config.AD_FONT.read_bytes()


def test_prepare_measures_faces_and_voices_once_and_makes_the_place_sound(client, user, tmp_path):
    video = build_ad(client, tmp_path, [recording(tmp_path / f"l{i}.wav", ("tone", 1.0)) for i in range(2)])
    pid = video.parent.parent.name
    before = client.get(f"/api/projects/{pid}").json()
    assert before["preview"]["ambience"] in ("", "/api/preview/ambience/street")

    ad = client.post(f"/api/projects/{pid}/preview").json()
    for s in ad["script"]["scenes"]:
        assert s["face"]["of"] == s["clip"]                    # measured on the clip the video is made from
    for line in ad["script"]["lines"]:
        assert line["gain"]["of"] == line["converted"] and isinstance(line["gain"]["db"], float)
    info = ad["preview"]
    assert info["ambience"] == "/api/preview/ambience/street" and info["ambience_volume"] == config.AMBIENCE_VOLUME
    assert client.get(info["ambience"]).status_code == 200
    assert info["watermark"] is bool(projects.load(pid).get("watermark"))


def test_the_video_puts_the_text_where_the_preview_does(client, user):
    """assemble uses the face band saved for the preview when it is for the same clip, else measures again."""
    d = projects.pdir(new_ad(client)["id"])
    scene = {"clip": "clips/a.mp4", "face": {"of": "clips/a.mp4", "band": [0.3, 0.6]}}
    assert assemble.face_of(d, scene) == (0.3, 0.6)
    scene["face"]["band"] = None
    assert assemble.face_of(d, scene) is None                  # no face found: none in both


def test_the_place_sound_needs_a_login(client):
    assert client.get("/api/preview/ambience/street").status_code in (401, 403)
