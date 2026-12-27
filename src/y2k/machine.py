"""The 1999 machine: ``generalreasoning/retro-1999-free`` under Docker.

Red Hat Linux 6.1 (i386) with kernel 2.2.12-20 and a clock starting
``Fri Dec 31 00:00:00 UTC 1999``, both faked by an LD_PRELOAD shim
(/usr/lib/retro1999/retro1999.so, listed in /etc/ld.so.preload), so ``docker
exec`` into a running container sees 1999 as well.  Offline, as a 1999 PC was.

The machine's /root is the harness's projected ``run/machine/root``: the dataroom
copy sits at /root/mail and anything Relic writes lands in the repo, not in a
disposable container layer.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from .config import load_config, run_dir

# 1999 `sleep` has no "infinity"; this is only the container's idle command.
_IDLE = "sleep 2147483647"


def _opencode(root: Path) -> dict:
    return load_config(root)["opencode"]


def container(root: Path) -> str:
    return _opencode(root)["container"]


def is_running(name: str) -> bool:
    out = subprocess.run(
        ["docker", "ps", "--filter", f"name=^/{name}$", "--format", "{{.Names}}"],
        capture_output=True,
        text=True,
    )
    return out.returncode == 0 and name in out.stdout.split()


def machine_root(root: Path) -> Path:
    """The host directory bind-mounted as /root inside the machine."""
    return run_dir(root) / "machine" / "root"


def up(root: Path) -> None:
    """Start the 1999 machine with the projected dataroom at /root/mail."""
    cfg = _opencode(root)
    name = cfg["container"]
    if is_running(name):
        print(f"{name} already running")
        return
    mount = machine_root(root)
    if not (mount / "mail").is_dir():
        raise FileNotFoundError(f"{mount}/mail is missing: run `y2k opencode` first")
    subprocess.run(["docker", "rm", "-f", name], capture_output=True)
    cmd = [
        "docker", "run", "-d",
        "--name", name,
        "--platform", cfg["platform"],
        "--hostname", "localhost",
        "--workdir", cfg["workdir"],
        "-v", f"{mount.resolve()}:{cfg['workdir']}",
        cfg["image"],
        *_IDLE.split(),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)
    print(f"{name} up: {cfg['image']} ({cfg['platform']}), {mount} -> {cfg['workdir']}")


def down(root: Path) -> None:
    """Stop and remove the 1999 machine (nothing inside it is kept)."""
    name = _opencode(root)["container"]
    subprocess.run(["docker", "rm", "-f", name], capture_output=True)
    print(f"{name} down")


def status(root: Path) -> bool:
    """Say whether the machine is up, and ask it for the date and kernel."""
    name = _opencode(root)["container"]
    if not is_running(name):
        print(f"{name}: not running")
        return False
    probe = subprocess.run(
        ["docker", "exec", name, "/bin/sh", "-c", "date; uname -a; ls /root/mail | wc -l"],
        capture_output=True,
        text=True,
    )
    print(f"{name}: running")
    print(probe.stdout.strip() or probe.stderr.strip())
    return True


def shell(root: Path) -> None:
    """Open an interactive 1999 shell on the machine (user-side only)."""
    name = _opencode(root)["container"]
    subprocess.run(["docker", "exec", "-it", name, "/bin/bash"], check=True)
