"""Prerequisites: fetch the corpus tarball, unpack mailboxes, build a catalog.

These are not pipeline steps; they prepare the source tree that the pipeline
reads from.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import tarfile
import urllib.request
from pathlib import Path

from .config import catalog_path, load_config, raw_dir, source_dir
from .dateshift import split_raw
from .mailfile import (
    content_key,
    natural_key,
    parse_message,
    sha256_bytes,
    walk_mailbox,
)


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch(root: Path) -> Path:
    """Download the pinned corpus tarball into data/raw and verify it."""
    src = load_config(root)["source"]
    dest = raw_dir(root) / src["filename"]
    want_size = int(src["size_bytes"])

    if not dest.exists() or dest.stat().st_size != want_size:
        dest.parent.mkdir(parents=True, exist_ok=True)
        part = dest.with_name(dest.name + ".part")
        print(f"downloading {src['url']} -> {part}")
        with urllib.request.urlopen(src["url"]) as resp, part.open("wb") as fh:
            while chunk := resp.read(1 << 20):
                fh.write(chunk)
        part.replace(dest)

    size = dest.stat().st_size
    sha = _sha256(dest)
    if size != want_size or sha != src["sha256"].lower():
        raise RuntimeError(f"source mismatch: size={size} sha256={sha}")
    print(f"{dest} ok ({size} bytes, sha256 {sha[:12]}...)")
    return dest


def unpack(root: Path) -> Path:
    """Extract the configured mailboxes from the tarball into data/source."""
    cfg = load_config(root)
    mailboxes = list(cfg["unpack"]["mailboxes"])
    tar_root = cfg["source"]["tar_root"]
    tarball = raw_dir(root) / cfg["source"]["filename"]
    out_dir = source_dir(root)
    marker = out_dir / ".unpacked.json"
    tarball_sha = cfg["source"]["sha256"].lower()

    if marker.exists():
        old = json.loads(marker.read_text())
        if old.get("tarball_sha256") == tarball_sha and old.get("mailboxes") == sorted(mailboxes):
            print(f"{out_dir} already unpacked")
            return out_dir

    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)

    wanted = set(mailboxes)
    counts = {m: 0 for m in mailboxes}
    total_bytes = 0
    with tarfile.open(tarball, "r:gz") as tar:
        for member in tar:
            if not member.isreg():
                continue
            parts = member.name.split("/")
            if len(parts) < 4 or parts[0] != tar_root or parts[1] not in wanted:
                continue
            rel = parts[1:]
            if any(p in ("..", "") for p in rel):
                continue
            dest = out_dir.joinpath(*rel)
            dest.parent.mkdir(parents=True, exist_ok=True)
            fh = tar.extractfile(member)
            assert fh is not None
            data = fh.read()
            dest.write_bytes(data)
            counts[rel[0]] += 1
            total_bytes += len(data)

    marker.write_text(
        json.dumps(
            {
                "tarball_sha256": tarball_sha,
                "mailboxes": sorted(mailboxes),
                "files": counts,
                "bytes": total_bytes,
            },
            indent=2,
            sort_keys=True,
        )
        + "\n"
    )
    print(f"unpacked {sum(counts.values())} files ({total_bytes / 1e6:.1f} MB): {counts}")
    return out_dir


def catalog(root: Path) -> Path:
    """Write data/catalog.jsonl: headers + content identity for every message."""
    cfg = load_config(root)
    mailboxes = list(cfg["unpack"]["mailboxes"])
    out_path = catalog_path(root)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    errors: list[str] = []
    for mailbox in mailboxes:
        for path in walk_mailbox(source_dir(root) / mailbox):
            rel = str(path.relative_to(source_dir(root)))
            raw = path.read_bytes()
            msg = parse_message(rel, raw)
            if msg.date_error:
                errors.append(f"{rel}: {msg.date_error}")
            row = msg.as_record(size=len(raw), sha256=sha256_bytes(raw))
            row["content_key"] = content_key(
                msg.date_raw, msg.from_, msg.to, msg.subject, split_raw(raw)[2]
            )
            rows.append(row)

    rows.sort(key=lambda r: natural_key(r["path"]))
    with out_path.open("w", encoding="latin-1") as fh:
        for row in rows:
            fh.write(json.dumps(row, sort_keys=True) + "\n")

    dated = sorted(r["date"] for r in rows if r["date"])
    print(
        f"{len(rows)} files, {len({r['content_key'] for r in rows})} distinct messages, "
        f"{len(errors)} date errors, {dated[0][:10]} .. {dated[-1][:10]}"
    )
    return out_path
