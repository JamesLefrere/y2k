"""Runner: apply the STEPS array to the unpacked source corpus and write mail/."""

from __future__ import annotations

import shutil
import time
from pathlib import Path

from .config import source_dir
from .dataroom import Dataroom, scan_source


def run(root: Path, steps: list, out_dir: Path | None = None) -> Dataroom:
    dm = Dataroom(source=scan_source(source_dir(root)))
    print(f"source: {len(dm.source)} messages")
    for i, step in enumerate(steps, 1):
        t0 = time.monotonic()
        before = len(dm.messages)
        dm = step(dm)
        print(
            f"{i:2d}. {step.__name__}  ->  {len(dm.messages)} messages "
            f"({len(dm.messages) - before:+d})  [{time.monotonic() - t0:.2f}s]"
        )
    write_tree(dm, out_dir or root / "mail")
    return dm


def write_tree(dm: Dataroom, out_dir: Path) -> None:
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)
    for m in dm.messages:
        dest = out_dir / m.path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(m.raw)
    for name, data in dm.extra.items():
        dest = out_dir / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
