"""Dataroom: the working set of messages that projection steps operate on."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

from .dateshift import split_raw
from .mailfile import (
    content_key,
    header_first,
    natural_key,
    parse_date,
    parse_headers,
    walk_mailbox,
)


class Message:
    """One message: its path in the source tree, its bytes, and parsed headers."""

    __slots__ = ("path", "raw", "_headers", "_body")

    def __init__(self, path: str, raw: bytes):
        self.path = path
        self.raw = raw
        self._headers: list[tuple[str, str]] | None = None
        self._body: bytes | None = None

    # -- location ----------------------------------------------------------
    @property
    def mailbox(self) -> str:
        return self.path.split("/", 1)[0]

    @property
    def folder(self) -> str:
        parts = self.path.split("/")
        return "/".join(parts[1:-1])

    @property
    def name(self) -> str:
        return self.path.rsplit("/", 1)[-1]

    # -- headers -----------------------------------------------------------
    @property
    def headers(self) -> list[tuple[str, str]]:
        if self._headers is None:
            self._headers = parse_headers(split_raw(self.raw)[0])
        return self._headers

    def header(self, name: str) -> str:
        return header_first(self.headers, name)

    @property
    def date_raw(self) -> str:
        return self.header("Date")

    @property
    def date(self) -> date | None:
        try:
            return parse_date(self.date_raw).date()
        except (TypeError, ValueError):
            return None

    @property
    def sender(self) -> str:
        return self.header("From")

    @property
    def to(self) -> str:
        return self.header("To")

    @property
    def subject(self) -> str:
        return self.header("Subject")

    @property
    def message_id(self) -> str:
        return self.header("Message-ID")

    # -- body --------------------------------------------------------------
    @property
    def body(self) -> bytes:
        if self._body is None:
            self._body = split_raw(self.raw)[2]
        return self._body

    @property
    def text(self) -> str:
        """Subject + body as latin-1 text (byte-preserving)."""
        return self.subject + "\n" + self.body.decode("latin-1")

    @property
    def content_key(self) -> str:
        return content_key(self.date_raw, self.sender, self.to, self.subject, self.body)

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"Message({self.path!r}, {self.date_raw!r}, {self.subject[:40]!r})"


@dataclass
class Dataroom:
    """The dataroom being built: the unpacked source corpus (read-only),
    the messages selected so far, and generated non-message files."""

    source: list[Message] = field(default_factory=list)
    messages: list[Message] = field(default_factory=list)
    extra: dict[str, bytes] = field(default_factory=dict)


def scan_source(source_dir: Path) -> list[Message]:
    """Every message in the unpacked source tree, in natural path order."""
    messages: list[Message] = []
    for mailbox_dir in sorted(source_dir.iterdir(), key=lambda p: natural_key(p.name)):
        if not mailbox_dir.is_dir():
            continue
        for path in walk_mailbox(mailbox_dir):
            rel = str(path.relative_to(source_dir))
            messages.append(Message(rel, path.read_bytes()))
    return messages
