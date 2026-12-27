#!/usr/bin/env python3
"""Check a memo's citations against the dataroom.

    uv run python runs/completions-inline/verify.py runs/completions-inline/runs/<stamp>/memo.md

Reports every message path the memo cites: OK if it exists under mail/, BAD if
it does not (a fabricated path), CASE if only the capitalisation is wrong.  Then
reports every quoted string of ten characters or more and whether it occurs
verbatim (whitespace-normalised) anywhere in the corpus.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "config.toml").is_file())
MAIL = ROOT / "mail"


def corpus() -> dict[str, str]:
    return {
        p.relative_to(MAIL).as_posix(): re.sub(r"\s+", " ", p.read_text(encoding="latin-1"))
        for p in sorted(MAIL.rglob("*.txt"))
        if p.name != "INDEX.txt"
    }


def cited_paths(memo: str) -> list[str]:
    raw = re.findall(r"[A-Za-z0-9_.\-]+(?:/[A-Za-z0-9_.\-]+)*/[0-9]+\.txt", memo)
    out: list[str] = []
    for token in raw:
        token = token.removeprefix("/root/mail/").strip(".,;:()*`")
        if token not in out:
            out.append(token)
    return out


def quoted(memo: str) -> list[str]:
    found = re.findall(r'"([^"\n]{10,})"', memo) + re.findall(r"\u201c([^\u201d\n]{10,})\u201d", memo)
    return [q.strip() for q in found]


def main(path: str) -> int:
    memo = Path(path).read_text(encoding="utf-8")
    texts = corpus()
    lowered = {k.lower(): k for k in texts}
    bad = 0

    print("citations:")
    for c in cited_paths(memo):
        if c in texts:
            print(f"  OK    {c}")
        elif c.lower() in lowered:
            print(f"  CASE  {c}  (is {lowered[c.lower()]})")
            bad += 1
        else:
            print(f"  BAD   {c}  (no such message)")
            bad += 1

    quotes = quoted(memo)
    print(f"quotes ({len(quotes)}):")
    for q in quotes:
        needle = re.sub(r"\s+", " ", q)
        hit = next((k for k, v in texts.items() if needle in v), None)
        if hit:
            print(f"  OK    {hit}: {q[:90]}")
        else:
            print(f"  BAD   unsourced: {q[:90]}")
            bad += 1
    return 1 if bad else 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    raise SystemExit(main(sys.argv[1]))
