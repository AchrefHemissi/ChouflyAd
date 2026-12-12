"""The built video is up to date while nothing it's made from has changed: Download then gives the same file
without building it again (decision 010)."""
from tests.ads import build_ad, recording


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
