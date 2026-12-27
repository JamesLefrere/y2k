"""Per-message bespoke 1999 diffs.

Each selected corpus message has its own unified diff under ``diffs/`` (mirroring
the mailbox path, with ``.diff`` appended).  The diff is the complete and
explicit projection for that one file: Date header and Message-ID clock rebased
two years, corpus export X-* headers dropped, date-like tokens in subject/body
shifted, weekday names recomputed.  A selection step applies the diff for every
file it adds, so there is no generic whole-archive date-shifting pass.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

DIFF_DIR = Path(__file__).resolve().parents[2] / "diffs"

_HUNK_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
_NO_EOL = "\\ No newline at end of file"


@dataclass(frozen=True)
class Hunk:
    old_start: int
    old_len: int
    new_start: int
    new_len: int
    lines: tuple[tuple[str, str], ...]


def parse_diff(text: str) -> tuple[str, list[Hunk]]:
    """Parse one single-file unified diff into ``(source_path, hunks)``."""
    lines = text.splitlines(keepends=True)
    if not lines or not lines[0].startswith("--- a/") or len(lines) < 2 or not lines[1].startswith("+++ b/"):
        raise ValueError("diff: missing --- a/ +++ b/ header")
    old_path = lines[0][6:].rstrip("\r\n")
    new_path = lines[1][6:].rstrip("\r\n")
    if old_path != new_path:
        raise ValueError(f"diff: path mismatch {old_path!r} -> {new_path!r}")

    i = 2
    hunks: list[Hunk] = []

    def at(pos: int) -> str:
        return lines[pos] if pos < len(lines) else ""

    while i < len(lines):
        hm = _HUNK_RE.match(lines[i])
        if hm is None:
            raise ValueError(f"diff for {old_path}: unexpected line {lines[i]!r}")
        old_start = int(hm.group(1))
        old_len = int(hm.group(2) or 1)
        new_start = int(hm.group(3))
        new_len = int(hm.group(4) or 1)
        i += 1
        old_rem, new_rem = old_len, new_len
        body: list[tuple[str, str]] = []
        while old_rem > 0 or new_rem > 0:
            if i >= len(lines):
                raise ValueError(f"diff for {old_path}: truncated hunk")
            raw = lines[i]
            op = raw[:1]
            if op not in (" ", "-", "+"):
                raise ValueError(f"diff for {old_path}: bad hunk line {raw!r}")
            content = raw[1:]
            i += 1
            if at(i).startswith(_NO_EOL):
                if not content.endswith("\n"):
                    raise ValueError(f"diff for {old_path}: misplaced no-newline marker")
                content = content[:-1]
                i += 1
            if op == " ":
                old_rem -= 1
                new_rem -= 1
            elif op == "-":
                old_rem -= 1
            else:
                new_rem -= 1
            if old_rem < 0 or new_rem < 0:
                raise ValueError(f"diff for {old_path}: hunk longer than header")
            body.append((op, content))
        hunks.append(Hunk(old_start, old_len, new_start, new_len, tuple(body)))
    if not hunks:
        raise ValueError(f"diff for {old_path}: no hunks")
    return old_path, hunks


def apply_hunks(text: str, hunks: list[Hunk]) -> str:
    """Apply one file's hunks, requiring every context/deleted line to match."""
    old_lines = text.splitlines(keepends=True)
    out: list[str] = []
    idx = 0
    for h in hunks:
        start = h.old_start - 1 if h.old_len else h.old_start
        want_new = h.new_start - 1 if h.new_len else h.new_start
        if start < idx or start > len(old_lines):
            raise ValueError(f"diff: hunk out of range at old line {h.old_start}")
        out.extend(old_lines[idx:start])
        idx = start
        if len(out) != want_new:
            raise ValueError(f"diff: new line offset mismatch at hunk {h.new_start}")
        for op, content in h.lines:
            if op in (" ", "-"):
                if idx >= len(old_lines) or old_lines[idx] != content:
                    raise ValueError(f"diff: context mismatch at old line {idx + 1}")
                idx += 1
                if op == " ":
                    out.append(content)
            else:
                out.append(content)
    out.extend(old_lines[idx:])
    return "".join(out)


@lru_cache(maxsize=1)
def _diffs() -> dict[str, list[Hunk]]:
    out: dict[str, list[Hunk]] = {}
    for path in sorted(DIFF_DIR.rglob("*.diff")):
        source_path, hunks = parse_diff(path.read_bytes().decode("latin-1"))
        if source_path in out:
            raise ValueError(f"duplicate diff for {source_path}")
        out[source_path] = hunks
    return out


def diff_paths() -> set[str]:
    return set(_diffs())


def apply_diff(path: str, raw: bytes) -> bytes:
    """Return the projected bytes for one selected source message."""
    hunks = _diffs().get(path)
    if hunks is None:
        raise KeyError(f"no bespoke diff for {path}")
    return apply_hunks(raw.decode("latin-1"), hunks).encode("latin-1")
