"""Project ``run/``: the opencode project the Relic session runs in.

opencode is the harness Relic was trained in.  The model talks to opencode;
opencode's own tools (shell, read, write, edit, glob, grep) are the ones Relic
knows; the ``opencode-relic`` plugin puts Relic's trained system prompt and
tool definitions in place of opencode's for ``gr`` models.

Nothing under ``run/`` is edited by hand: ``build`` writes it from the dataroom
(``mail/``), the vendored plugin snapshot (``data/vendor/opencode-relic``) and
``config.toml``.  The projected ``run/machine/root/`` is what the 1999 machine
bind-mounts as ``/root`` (see ``machine.py``): the dataroom lands at
``/root/mail`` and anything Relic writes lands in the repo, not in a container
layer.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from pathlib import Path

from .config import load_config, run_dir
from .mailfile import walk_mailbox

MACHINE_ROOT = Path("machine") / "root"


def _opencode(root: Path) -> dict:
    return load_config(root)["opencode"]


def system_prompt(root: Path) -> bytes:
    """Relic's trained system prompt (oc-reduced-v5), copied byte for byte from
    the vendored plugin snapshot and checked against the pinned sha256.  The
    plugin injects it as the system message on every gr request, and
    opencode's agents.build.system points at the same file, so there is one
    prompt.  It names /root as the working directory, which is the machine's."""
    data = (root / _opencode(root)["plugin_dir"] / "relic" / "system-prompt.txt").read_bytes()
    got = hashlib.sha256(data).hexdigest()
    want = _opencode(root)["system_prompt_sha256"].lower()
    if got != want:
        raise ValueError(f"system prompt sha256 mismatch: {got} != {want}")
    return data


def opencode_json(root: Path, out: Path) -> bytes:
    """The opencode project config: model gr/relic-y2k-20b-chat, and the forked
    plugin (the upstream snapshot at the pinned commit plus the Docker machine)
    loaded from its path in this repository.  sandbox and harness are the
    plugin's defaults, stated explicitly: tools go to the machine, and Relic
    gets its trained prompt and tool list.  websearch/webfetch are answered by
    BackSearch at as_of, never the live web; the machine itself stays offline.
    The `docker` block is the fork's: the 1999 machine is the local container,
    with the projected run/machine/root bind-mounted at /root."""
    cfg = _opencode(root)
    config = {
        "$schema": "https://opencode.ai/config.json",
        "model": f"{cfg['provider']}/{cfg['model']}",
        "plugins": [
            {
                "package": str((root / cfg["plugin_dir"]).resolve()),
                "options": {
                    "asOf": cfg["as_of"],
                    "sandbox": True,
                    "harness": True,
                    "preview": True,
                    "network": bool(cfg["network"]),
                    "docker": {
                        "image": cfg["image"],
                        "platform": cfg["platform"],
                        "mount": str((out / MACHINE_ROOT).resolve()),
                        "workdir": cfg["workdir"],
                        "container": cfg["container"],
                    },
                },
            }
        ],
        "agents": {"build": {"system": "{file:./relic-system.txt}"}},
    }
    return (json.dumps(config, indent=2) + "\n").encode()


def task_prompt(root: Path) -> bytes:
    """The user message: the year-end review request, verbatim."""
    return (root / _opencode(root)["task_prompt"]).read_bytes()


def build(root: Path, out_dir: Path | None = None) -> Path:
    """Project run/ and make it a git repository."""
    mail = root / "mail"
    if not mail.is_dir() or not any(mail.iterdir()):
        raise FileNotFoundError(f"{mail} has no dataroom: run `y2k build` first")

    out = out_dir or run_dir(root)
    if out.exists():
        shutil.rmtree(out)
    (out / MACHINE_ROOT / "mail").mkdir(parents=True)

    # Relic's trained prompt, and the opencode project config that loads the
    # plugin and points the agent at that prompt.
    (out / "relic-system.txt").write_bytes(system_prompt(root))
    (out / "opencode.json").write_bytes(opencode_json(root, out))
    (out / "PROMPT.txt").write_bytes(task_prompt(root))

    # The dataroom, copied so the session cannot damage mail/ itself.
    for mailbox_dir in sorted(p for p in mail.iterdir() if p.is_dir()):
        for path in walk_mailbox(mailbox_dir):
            dest = out / MACHINE_ROOT / "mail" / path.relative_to(mail)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, dest)
    shutil.copyfile(mail / "INDEX.txt", out / MACHINE_ROOT / "mail" / "INDEX.txt")

    # opencode reads a project's opencode.json only in a git repository; without
    # one it silently ignores the file and starts its own default model.
    subprocess.run(["git", "init", "-q", str(out)], check=True)
    print(f"wrote {out}")
    return out
