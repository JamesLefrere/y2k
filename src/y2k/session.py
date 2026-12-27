"""Start the Relic session live: opencode in run/, with the key from .env.

The interactive TUI: Relic's thinking and its tool calls appear as they happen.
The 1999 machine starts on Relic's first tool call and is torn down when
opencode exits; anything Relic wrote under /root stays in run/machine/root.
The plugin's own log goes to logs/gr.jsonl.
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path

from .config import load_config, run_dir


def dotenv(root: Path) -> dict[str, str]:
    path = root / ".env"
    out: dict[str, str] = {}
    if path.is_file():
        for line in path.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            out[key.strip()] = value.strip().strip("'\"")
    return out


def opencode_bin(root: Path) -> str:
    name = load_config(root)["opencode"]["cli"]
    found = shutil.which(name)
    if found:
        return found
    local = Path.home() / ".opencode" / "bin" / "opencode"
    if local.exists():
        return str(local)
    raise FileNotFoundError(f"opencode CLI not found: looked for {name!r} on PATH and {local}")


def run(root: Path, args: list[str]) -> None:
    """exec opencode in the projected run/ directory, with the task prompt.

    With no arguments it opens the TUI with run/PROMPT.txt as the prompt (the
    session starts running it, live); any arguments are passed to opencode
    instead, e.g. `y2k session run --thinking` or `y2k session --continue`.
    """
    cfg = load_config(root)["opencode"]
    project = run_dir(root)
    if not project.is_dir():
        raise FileNotFoundError(f"{project} is missing: run `y2k opencode` first")
    if not args:
        args = ["--prompt", (project / "PROMPT.txt").read_text()]
    env = dict(os.environ)
    env.update({k: v for k, v in dotenv(root).items() if k not in env})
    log = root / cfg["log_dir"] / "gr.jsonl"
    log.parent.mkdir(parents=True, exist_ok=True)
    env["GR_LOG"] = str(log)
    cli = opencode_bin(root)
    print(f"opencode in {project}, machine {cfg['container']}, log {log}")
    os.chdir(project)
    os.execvpe(cli, [cli, *args], env)
