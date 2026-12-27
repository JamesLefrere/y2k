import hashlib
import json
from pathlib import Path

import pytest

from y2k import harness
from y2k.config import load_config

ROOT = Path(__file__).resolve().parent.parent
HAVE_MAIL = (ROOT / "mail").is_dir()
HAVE_PLUGIN = (ROOT / "harness" / "opencode-relic").is_dir()

needs_mail = pytest.mark.skipif(not HAVE_MAIL, reason="run `y2k build` first")
needs_plugin = pytest.mark.skipif(not HAVE_PLUGIN, reason="plugin snapshot not vendored")


@needs_plugin
def test_system_prompt_is_the_pinned_one():
    data = harness.system_prompt(ROOT)
    pin = load_config(ROOT)["opencode"]["system_prompt_sha256"]
    assert hashlib.sha256(data).hexdigest() == pin
    assert b"Today's date: Fri Dec 31 1999" in data
    assert b"Working directory: /root" in data


@needs_plugin
def test_opencode_config_points_at_the_forked_plugin(tmp_path):
    cfg = json.loads(harness.opencode_json(ROOT, tmp_path))
    assert cfg["model"] == "gr/relic-y2k-20b-chat"
    assert cfg["agents"]["build"]["system"] == "{file:./relic-system.txt}"
    plugin = cfg["plugins"][0]
    assert plugin["package"].endswith("harness/opencode-relic")
    assert plugin["options"]["asOf"] == "1999-12-31"
    assert plugin["options"]["sandbox"] and plugin["options"]["harness"]
    assert plugin["options"]["network"] is False
    docker = plugin["options"]["docker"]
    assert docker["image"] == "generalreasoning/retro-1999-free"
    assert docker["platform"] == "linux/386"
    assert docker["workdir"] == "/root"
    assert docker["mount"] == str((tmp_path / "machine" / "root").resolve())


def test_task_prompt_is_projected_verbatim():
    assert harness.task_prompt(ROOT) == (ROOT / "prompt.txt").read_bytes()


@needs_mail
@needs_plugin
def test_build_projects_the_dataroom_into_the_machines_root(tmp_path):
    out = harness.build(ROOT, tmp_path / "run")
    src = ROOT / "mail"
    want = sorted(p.relative_to(src) for p in src.rglob("*") if p.is_file())
    got = sorted(p.relative_to(out / harness.MACHINE_ROOT / "mail") for p in (out / harness.MACHINE_ROOT / "mail").rglob("*") if p.is_file())
    assert got == want
    for rel in want:
        assert (out / harness.MACHINE_ROOT / "mail" / rel).read_bytes() == (src / rel).read_bytes()
    assert (out / "relic-system.txt").read_bytes() == harness.system_prompt(ROOT)
    assert (out / "PROMPT.txt").read_bytes() == (ROOT / "prompt.txt").read_bytes()
    assert (out / ".git").is_dir()  # opencode ignores opencode.json without one


@needs_mail
@needs_plugin
def test_rebuild_removes_files_left_by_the_last_run(tmp_path):
    out = harness.build(ROOT, tmp_path / "run")
    (out / "stale.txt").write_text("left over from an earlier projection")
    harness.build(ROOT, tmp_path / "run")
    assert not (out / "stale.txt").exists()
