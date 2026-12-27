"""Project config (pinned source + unpacked mailboxes)."""

from __future__ import annotations

import tomllib
from pathlib import Path


def load_config(root: Path) -> dict:
    return tomllib.loads((root / "config.toml").read_text())


def raw_dir(root: Path) -> Path:
    return root / "data" / "raw"


def source_dir(root: Path) -> Path:
    return root / "data" / "source"


def catalog_path(root: Path) -> Path:
    return root / "data" / "catalog.jsonl"


def run_dir(root: Path) -> Path:
    return root / load_config(root)["opencode"]["run_dir"]
