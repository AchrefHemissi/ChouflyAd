import json
import threading

from app import cli
from app.infrastructure import config, security
from app.presentation import cli as cli_commands
from app.repositories import users as users_repo
from app.services import accounts
from app.services import projects as store


def test_parallel_edits_are_not_lost(user):
    """Background jobs update the same ad at the same time; every update must survive."""
    p = store.new_project("Parallel", "", "", owner_id=user["id"])
    start_version = store.load(p["id"])["_version"]

    def work(k):
        for n in range(10):
            with store.edit(p["id"]) as s:
                s.setdefault("counters", {}).setdefault(str(k), 0)
                s["counters"][str(k)] += 1

    threads = [threading.Thread(target=work, args=(k,)) for k in range(4)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    final = store.load(p["id"])
    assert final["counters"] == {str(k): 10 for k in range(4)}
    assert final["_version"] == start_version + 40


def test_interrupted_steps_are_marked_after_restart(user):
    p = store.new_project("Stuck", "", "", owner_id=user["id"])
    with store.edit(p["id"]) as s:
        s["actor"]["st"] = "running"
        s["final"]["st"] = "done"
    assert store.recover_interrupted() >= 1
    s = store.load(p["id"])
    assert s["actor"]["st"] == "error" and s["actor"]["err"] == {"code": "interrupted", "params": {}}
    assert s["final"]["st"] == "done"


def test_import_legacy_puts_old_ads_under_the_email(monkeypatch, tmp_path):
    # an ad folder from the old version: project.json on disk, nothing in the database
    pid = "20250101-000000-old1"
    (config.MEDIA_DIR / pid).mkdir(parents=True)
    old = store.empty_state(pid, owner_id=999, name="Old Hares ad", brand="Hares", info="")
    (config.MEDIA_DIR / pid / "project.json").write_text(json.dumps(old), encoding="utf-8")
    monkeypatch.setattr(cli_commands.getpass, "getpass", lambda prompt="": "newpass123")

    assert cli.run(["import-legacy", "--email", "Legacy@Example.com"]) == 0
    owner = accounts.get_by_email("legacy@example.com")
    assert store.owner_of(pid) == owner["id"]
    assert [a["name"] for a in store.summaries_for(owner["id"])] == ["Old Hares ad"]
    _, pw_hash = users_repo.get_password_hash("legacy@example.com")
    assert security.verify_password("newpass123", pw_hash)

    assert cli.run(["import-legacy", "--email", "legacy@example.com"]) == 0   # running it again changes nothing
    assert len(store.summaries_for(owner["id"])) == 1


def test_healthz(client):
    r = client.get("/healthz")
    assert r.status_code == 200 and r.json()["database"] is True


def test_old_data_folders_are_used_until_moved(tmp_path):
    # copies from before the backend/ folder kept data/ and projects/ at the repository root
    from app.infrastructure.config import _local_dir
    new, old = tmp_path / "backend" / "projects", tmp_path / "projects"
    new.mkdir(parents=True)
    (new / ".keep").touch()
    assert _local_dir("projects", new, old) == new              # nothing in the old place
    old.mkdir()
    (old / "ad1").mkdir()
    assert _local_dir("projects", new, old) == old              # old ads, none in backend/ yet
    (new / "ad2").mkdir()
    assert _local_dir("projects", new, old) == new              # backend/ has data: it wins
