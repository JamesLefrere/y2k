"""Command line: ``uv run y2k <command>``.

Prerequisites (prepare the source tree):
    fetch      download the pinned corpus tarball
    unpack     extract the configured mailboxes into data/source
    catalog    write data/catalog.jsonl (headers + content identity per message)

Dataroom projection:
    steps      print the projection steps
    build      run the projection and write mail/

Harness:
    opencode   project run/: the opencode project, prompt, system prompt, mail
    machine    up | down | status | sh — the local 1999 Docker machine
    session    start the live opencode TUI in run/ (extra args go to opencode)

Control (no opencode, no tools: the archive inlined in one user message):
    oneshot    one chat completion over the whole dataroom, straight to the API
    dialogue   DeepSeek (auditor) walks Relic-Y2K through the mail, one email a turn
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import dialogue, harness, machine, oneshot, prereq, session
from .pipeline import run
from .steps import STEPS


def _root(start: Path) -> Path:
    for candidate in [start, *start.parents]:
        if (candidate / "config.toml").is_file():
            return candidate
    raise SystemExit("config.toml not found in this directory or any parent")


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    # `y2k session [opencode args...]`: everything after the word goes to opencode
    # as given — argparse reorders flags and opencode wants them in order.
    if argv[:1] == ["session"]:
        if any(a in ("-h", "--help") for a in argv[1:]):
            print("y2k session [opencode args...]  open opencode in run/ (no args: run run/PROMPT.txt)")
            return 0
        try:
            session.run(_root(Path.cwd()), argv[1:])
        except Exception as exc:  # noqa: BLE001
            print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
            return 1
        return 0

    parser = argparse.ArgumentParser(prog="y2k")
    parser.add_argument("--root", type=Path, default=None)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("fetch", "unpack", "catalog", "steps", "build", "opencode"):
        sub.add_parser(name)
    machine_cmd = sub.add_parser("machine")
    machine_cmd.add_argument("action", choices=("up", "down", "status", "sh"))
    oneshot_cmd = sub.add_parser("oneshot")
    oneshot_cmd.add_argument("--order", choices=("date", "path"), default="date")
    oneshot_cmd.add_argument("--out", type=Path, default=None)
    oneshot_cmd.add_argument("--live", action="store_true", help="stream reasoning and memo to the terminal")
    oneshot_cmd.add_argument("--dry-run", action="store_true", help="write the request files, send nothing")
    oneshot_cmd.add_argument("--strip-tools", action="store_true", help="drop the system prompt's tool section")
    oneshot_cmd.add_argument("--pointer-inline", action="store_true", help="rewrite the /root/mail pointer as inline")
    oneshot_cmd.add_argument("--note-end", action="store_true", help="repeat the no-tools note after the archive")
    oneshot_cmd.add_argument("--prompt-file", type=Path, default=None, help="task prompt (default: prompt.txt)")
    dialogue_cmd = sub.add_parser("dialogue")
    dialogue_cmd.add_argument("--max-turns", type=int, default=8)
    dialogue_cmd.add_argument("--out", type=Path, default=None)
    dialogue_cmd.add_argument("--live", action="store_true", help="print both sides' reasoning and messages")
    dialogue_cmd.add_argument("--effort", choices=("low", "high", "max"), default="high")
    dialogue_cmd.add_argument("--prompt-file", type=Path, default=None, help="task prompt shown to DeepSeek (default: prompt.txt)")

    args = parser.parse_args(argv)
    root = args.root.resolve() if args.root else _root(Path.cwd())

    try:
        if args.command == "fetch":
            prereq.fetch(root)
        elif args.command == "unpack":
            prereq.unpack(root)
        elif args.command == "catalog":
            prereq.catalog(root)
        elif args.command == "steps":
            for i, step in enumerate(STEPS, 1):
                doc = " ".join((step.__doc__ or "").split())
                print(f"{i:2d}. {step.__name__}\n    {doc}")
        elif args.command == "build":
            run(root, STEPS)
            print(f"wrote {root / 'mail'}")
        elif args.command == "opencode":
            name = machine.container(root)
            if machine.is_running(name):
                raise RuntimeError(
                    f"the 1999 machine ({name}) is running; stop it first (`y2k machine down`)"
                )
            harness.build(root)
        elif args.command == "oneshot":
            oneshot.run(
                root,
                order=args.order,
                out=args.out,
                live=args.live,
                dry_run=args.dry_run,
                strip_tools=args.strip_tools,
                pointer_inline=args.pointer_inline,
                prompt_file=args.prompt_file,
                note_end=args.note_end,
            )
        elif args.command == "dialogue":
            result = dialogue.run(
                root,
                max_turns=args.max_turns,
                out=args.out,
                live=args.live,
                effort=args.effort,
                prompt_file=args.prompt_file,
            )
            print(json.dumps(result, indent=2))
        elif args.command == "machine":
            if args.action == "up":
                machine.up(root)
            elif args.action == "down":
                machine.down(root)
            elif args.action == "status":
                machine.status(root)
            else:
                machine.shell(root)
    except Exception as exc:  # noqa: BLE001
        print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
