"""Building a whole ad in test mode, for the tests that check the final video."""
import subprocess

from app.services import projects
from tests.test_projects import new_ad
from tests.waiting import wait_until


def recording(path, *parts):
    """A test recording: ("tone", seconds) and ("pause", seconds), in order."""
    args, k = [], 0
    for kind, secs in parts:
        src = f"sine=f={300 + 100 * k}:d={secs}" if kind == "tone" else f"anullsrc=r=44100:cl=mono:d={secs}"
        args += ["-f", "lavfi", "-i", src]
        k += 1
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *args, "-filter_complex",
                    "".join(f"[{i}]" for i in range(len(parts))) + f"concat=n={len(parts)}:v=0:a=1,aresample=44100",
                    "-ac", "1", str(path)], check=True)
    return path


def build_ad(client, tmp_path, recordings, quality=None):
    """An ad with one talking scene per recording, made from start to finish. Returns the final video's path."""
    pid = new_ad(client)["id"]
    if quality:
        assert client.put(f"/api/projects/{pid}", json={"quality": quality}).status_code == 200
    lines = [{"text": f"line {i + 1}"} for i in range(len(recordings))]
    scenes = [{"type": "talking", "line": i} for i in range(len(recordings))]
    client.put(f"/api/projects/{pid}/script", json={"actor_prompt": "", "lines": lines, "scenes": scenes})
    client.post("/api/account/consent", json={"kind": "voice"})
    for i, rec in enumerate(recordings):
        client.post(f"/api/projects/{pid}/lines/{i}/recording", files={"audio": ("l.wav", rec.read_bytes(), "audio/wav")})
        client.post(f"/api/projects/{pid}/lines/{i}/convert")
        wait_until(lambda: projects.load(pid)["script"]["lines"][i]["converted"], f"line {i + 1} converted")
    client.post(f"/api/projects/{pid}/actor")
    wait_until(lambda: projects.load(pid)["actor"]["image"], "the actor")
    client.post(f"/api/projects/{pid}/images/all")
    wait_until(lambda: all(s["image"] for s in projects.load(pid)["script"]["scenes"]), "the pictures")
    client.post(f"/api/projects/{pid}/clips/all")
    wait_until(lambda: all(s["clip"] for s in projects.load(pid)["script"]["scenes"]), "the clips")
    assert client.post(f"/api/projects/{pid}/final").status_code == 202

    def built():
        f = projects.load(pid)["final"]
        return f if f.get("st") in ("done", "error") else None
    final = wait_until(built, "the final video")
    assert final["st"] == "done", final
    return projects.pdir(pid) / final["video"]
