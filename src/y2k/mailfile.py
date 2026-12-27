"""Corpus mail-file parsing helpers.

Corpus files are plain RFC-2822-ish messages with Enron X- headers and a plain
text body, no mbox ``From `` separator.  We never re-serialise them with
``email`` (it rewraps headers and normalises line endings); splitting is done
on raw bytes so projections stay byte-faithful.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Iterator

_HEADER_END_RE = re.compile(rb"\r?\n\r?\n")


def split_raw(raw: bytes) -> tuple[bytes, bytes, bytes]:
    """Split a raw message into (header_block, separator, body)."""
    m = _HEADER_END_RE.search(raw)
    if not m:
        return raw, b"", b""
    return raw[: m.start()], m.group(0), raw[m.end() :]


_HEADER_LINE_RE = re.compile(r"^(?P<name>[!-9;-~]+)[ \t]*:[ \t]*(?P<value>.*)$")
_UNFOLD_RE = re.compile(r"\r?\n[ \t]+")
_DIGITS_RE = re.compile(r"(\d+)")


def natural_key(text: str) -> tuple:
    """Sort key that orders numeric filenames numerically (2 before 10)."""
    return tuple(
        (0, int(part)) if part.isdigit() else (1, part) for part in _DIGITS_RE.split(text) if part
    )


def walk_mailbox(mailbox_dir: Path) -> Iterator[Path]:
    """Yield every regular file in a mailbox tree, in deterministic order."""
    if not mailbox_dir.is_dir():
        return
    for path in sorted(mailbox_dir.rglob("*"), key=lambda p: natural_key(str(p.relative_to(mailbox_dir)))):
        rel_parts = path.relative_to(mailbox_dir).parts
        if path.is_file() and not any(part.startswith(".") for part in rel_parts):
            yield path


def parse_headers(header_bytes: bytes) -> list[tuple[str, str]]:
    """Return ``[(name, value), ...]`` in file order, values unfolded."""
    text = header_bytes.decode("latin-1")
    text = _UNFOLD_RE.sub(" ", text)
    out: list[tuple[str, str]] = []
    for line in re.split(r"\r?\n", text):
        if not line.strip():
            continue
        m = _HEADER_LINE_RE.match(line)
        if m:
            out.append((m.group("name").strip(), m.group("value").strip()))
    return out


def header_first(headers: list[tuple[str, str]], name: str) -> str:
    low = name.lower()
    for k, v in headers:
        if k.lower() == low:
            return v
    return ""


def parse_date(value: str) -> datetime:
    """Parse an RFC-2822 Date header into an aware datetime (UTC default)."""
    dt = parsedate_to_datetime(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def content_key(date_raw: str, sender: str, to: str, subject: str, body: bytes) -> str:
    """Identity of one message across its duplicate folder copies.

    Copies of the same mail in sent / sent_items / all_documents / _sent_mail
    have different Message-IDs and X- headers, so identity is taken from the
    message itself: date, correspondents, subject and body.
    """
    h = hashlib.sha256()
    for part in (date_raw.strip(), sender.strip(), to.strip(), subject.strip()):
        h.update(part.encode("latin-1", "replace"))
        h.update(b"\x00")
    h.update(body)
    return h.hexdigest()


@dataclass
class ParsedMessage:
    """Header-level view of one corpus file (body not retained)."""

    path: str
    mailbox: str
    folder: str
    name: str
    date_raw: str
    date: datetime | None
    from_: str
    to: str
    subject: str
    message_id: str
    date_error: str = ""

    def as_record(self, size: int, sha256: str) -> dict:
        return {
            "path": self.path,
            "mailbox": self.mailbox,
            "folder": self.folder,
            "name": self.name,
            "date": self.date.isoformat() if self.date else None,
            "date_raw": self.date_raw,
            "date_error": self.date_error,
            "from": self.from_,
            "to": self.to,
            "subject": self.subject,
            "message_id": self.message_id,
            "bytes": size,
            "sha256": sha256,
        }


def parse_message(path: str, raw: bytes) -> ParsedMessage:
    parts = path.split("/")
    header_b, _sep, _body = split_raw(raw)
    headers = parse_headers(header_b)
    date_raw = header_first(headers, "Date")
    date: datetime | None = None
    date_error = ""
    if date_raw:
        try:
            date = parse_date(date_raw)
        except (TypeError, ValueError) as exc:
            date_error = f"{type(exc).__name__}: {exc}"
    else:
        date_error = "missing Date header"
    return ParsedMessage(
        path=path,
        mailbox=parts[0],
        folder="/".join(parts[1:-1]),
        name=parts[-1],
        date_raw=date_raw,
        date=date,
        from_=header_first(headers, "From"),
        to=header_first(headers, "To"),
        subject=header_first(headers, "Subject"),
        message_id=header_first(headers, "Message-ID"),
        date_error=date_error,
    )


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()
