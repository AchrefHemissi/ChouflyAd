"""The built video is up to date while nothing it's made from has changed: Download then gives the same file
without building it again (decision 010)."""
from app.services import projects
from tests.ads import build_ad, recording
from tests.test_projects import new_ad


def test_the_built_video_is_fresh_until_the_ad_changes(client, user, tmp_path):
    video = build_ad(client, tmp_path, [recording(tmp_path / "l0.wav", ("tone", 1.0))])
    pid = video.parent.parent.name
    final = client.get(f"/api/projects/{pid}").json()["final"]
    assert final["fresh"] is True and "of" not in final            # the fingerprint itself stays on the server

    client.put(f"/api/projects/{pid}", json={"end_card": False})    # an option the video is made with
    assert client.get(f"/api/projects/{pid}").json()["final"]["fresh"] is False

    client.put(f"/api/projects/{pid}", json={"end_card": True})     # back as it was: the same file is fine again
    assert client.get(f"/api/projects/{pid}").json()["final"]["fresh"] is True


def test_an_ad_never_built_is_not_fresh(client, user):
    from tests.test_projects import new_ad
    ad = client.get(f"/api/projects/{new_ad(client)['id']}").json()
    assert ad["final"]["fresh"] is False


def test_the_build_fingerprint_never_reaches_the_browser_even_without_a_video(client, user):
    """Review #10: the server's build fingerprint stays on the server when the ad has no video."""
    pid = new_ad(client)["id"]
    with projects.edit(pid) as p:
        p["final"] = {"video": "", "st": "error", "err": "", "of": "abc123"}
    fin = client.get(f"/api/projects/{pid}").json()["final"]
    assert "of" not in fin and fin["fresh"] is False
