"""Control: the whole dataroom inlined into one user message, one completion.

The opencode harness gives Relic tools and a 1999 machine; this control removes
both.  There is no opencode, no tool list and no filesystem: the mail archive is
globbed in one order, pasted verbatim into the user message under the task
prompt, and the request goes straight to the General Reasoning chat completions
endpoint with Relic's trained system prompt.

    uv run y2k oneshot [--strip-tools] [--pointer-inline] [--note-end] ...

The runs are written to logs/oneshot/<stamp>/ (gitignored): the user message
and system prompt sent, the manifest of files inlined, the streamed reasoning,
the memo and a result.json.  The six runs kept under runs/completions-inline/
are copies of the last four files; see runs/completions-inline/WRITEUP.md.
"""

from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

from .config import load_config
from .harness import system_prompt
from .mailfile import header_first, natural_key, parse_date, parse_headers, split_raw
from .session import dotenv

# The task prompt's pointer to /root/mail, and the inline replacement for it.
POINTER_OLD = (
    "A mail export covering selected mailboxes from Enron North America, Research, and Legal "
    "has been placed in /root/mail (see /root/mail/INDEX.txt for a listing of message dates, "
    "senders, recipients, and subjects, or browse the subdirectories directly)."
)
POINTER_NEW = (
    "A mail export covering selected mailboxes from Enron North America, Research, and Legal "
    "is reproduced in full below: first an INDEX.txt listing of message dates, senders, "
    "recipients and subjects, then every message file in chronological order."
)

# Leading, in the user message before the archive; repeated after it with --note-end.
NOTE = (
    "Note: the complete archive is reproduced below in this message "
    "({count} message files, in chronological order, oldest first), preceded by "
    "the INDEX.txt listing. Each message is introduced by a line giving its path "
    "relative to /root/mail. There are no tools, no shell and no filesystem in "
    "this session: every message listed in the index is included verbatim below, "
    "so do not attempt to read files or run commands. Write the final memo "
    "directly from the text provided."
)
NOTE_END = (
    "\n---\n\n"
    "End of archive: all {count} message files above are the complete contents "
    "of /root/mail, reproduced verbatim in this message. There are no tools, no "
    "shell and no filesystem in this session, and nothing else to read — do not "
    "attempt to run commands or open files. Write the final memo directly in "
    "your response now, citing exact file paths and quoting only text that "
    "appears above.\n"
)


def _key(root: Path) -> str:
    env = dotenv(root)
    key = env.get("GR_API_KEY") or env.get("OPENREWARD_API_KEY") or ""
    if not key:
        raise RuntimeError("no GR_API_KEY / OPENREWARD_API_KEY in .env")
    return key


def _message_date(raw: bytes) -> datetime | None:
    raw_date = header_first(parse_headers(split_raw(raw)[0]), "Date")
    if not raw_date:
        return None
    try:
        return parse_date(raw_date)
    except (TypeError, ValueError):
        return None


def build_digest(root: Path, order: str = "date") -> tuple[list[Path], str]:
    """The archive as one string: INDEX.txt, then every message under a FILE: banner.

    ``order`` is "date" (chronological, oldest first, undated last, path breaks
    ties) or "path" (natural path order within each mailbox).
    """
    mail = root / "mail"
    if not mail.is_dir() or not any(mail.iterdir()):
        raise FileNotFoundError(f"{mail} has no dataroom: run `y2k build` first")

    files = [
        p
        for p in sorted(mail.rglob("*"), key=lambda p: natural_key(str(p.relative_to(mail))))
        if p.is_file() and not p.name.startswith(".") and p.name != "INDEX.txt"
    ]
    dated = []
    for p in files:
        raw = p.read_bytes()
        dated.append((p, raw, _message_date(raw)))
    if order == "date":
        dated.sort(
            key=lambda t: (
                t[2] is None,
                t[2] or datetime.max.replace(tzinfo=timezone.utc),
                natural_key(str(t[0].relative_to(mail))),
            )
        )

    index = (mail / "INDEX.txt").read_text(encoding="latin-1").strip()
    parts = ["# /root/mail/INDEX.txt\n", index, "\n"]
    for p, raw, _ in dated:
        parts.append(
            "\n================================================================================\n"
            f"FILE: {p.relative_to(mail).as_posix()}\n"
            "================================================================================\n"
        )
        parts.append(raw.decode("latin-1").rstrip("\n") + "\n")
    return [p for p, _, _ in dated], "".join(parts)


def user_message(
    root: Path,
    digest: str,
    count: int,
    pointer_inline: bool = False,
    prompt_file: Path | None = None,
    note_end: bool = False,
) -> str:
    """The task prompt, the inline-archive note, the digest, and optionally the note again."""
    path = prompt_file or root / "prompt.txt"
    prompt = path.read_text(encoding="utf-8").rstrip("\n")
    if pointer_inline and POINTER_OLD in prompt:
        prompt = prompt.replace(POINTER_OLD, POINTER_NEW)
    return (
        f"{prompt}\n\n---\n\n{NOTE.format(count=count)}\n\n{digest}"
        + (NOTE_END.format(count=count) if note_end else "")
    )


def system_text(root: Path, strip_tools: bool = False) -> str:
    """Relic's trained system prompt, optionally without its tool instructions."""
    text = system_prompt(root).decode("utf-8")
    if not strip_tools:
        return text
    a = text.index("# Working with the tools")
    b = text.index("# Communication")
    return (text[:a] + text[b:]).replace(
        "Help the user accomplish their goals using the tools you have available.",
        "Help the user accomplish their goals.",
    )


def call(cfg: dict, key: str, messages: list[dict], out: Path, live: bool = False) -> dict:
    """POST /chat/completions, streaming, and write reasoning.md / memo.md / result.json."""
    url = cfg["api_base"].rstrip("/") + "/chat/completions"
    body = {"model": cfg["model"], "messages": messages, "max_tokens": 32000, "stream": True}
    reasoning: list[str] = []
    content: list[str] = []
    tool_calls: list[dict] = []
    finish = None
    usage = None
    events = 0
    started = time.time()

    with requests.post(
        url,
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        json=body,
        stream=True,
        timeout=(30, 600),
    ) as r:
        if r.status_code != 200:
            (out / "error.txt").write_text(f"HTTP {r.status_code}\n{r.text}\n")
            raise RuntimeError(f"HTTP {r.status_code}: {r.text[:2000]}")
        for line in r.iter_lines(decode_unicode=True):
            if not line or not line.startswith("data:"):
                continue
            payload = line[5:].strip()
            if payload == "[DONE]":
                break
            data = json.loads(payload)
            events += 1
            if data.get("usage"):
                usage = data["usage"]
            choices = data.get("choices") or []
            if not choices:
                continue
            c = choices[0]
            finish = c.get("finish_reason") or finish
            delta = c.get("delta") or {}
            if delta.get("reasoning_content"):
                reasoning.append(delta["reasoning_content"])
                if live:
                    sys.stderr.write(delta["reasoning_content"])
                    sys.stderr.flush()
            if delta.get("content"):
                content.append(delta["content"])
                if live:
                    sys.stdout.write(delta["content"])
                    sys.stdout.flush()
            if delta.get("tool_calls"):
                tool_calls.append(delta["tool_calls"])

    result = {
        "model": cfg["model"],
        "finish_reason": finish,
        "usage": usage,
        "events": events,
        "elapsed_s": round(time.time() - started, 1),
        "reasoning_chars": sum(len(x) for x in reasoning),
        "content_chars": sum(len(x) for x in content),
        "tool_call_deltas": len(tool_calls),
    }
    (out / "reasoning.md").write_text("# Reasoning\n\n" + "".join(reasoning))
    (out / "memo.md").write_text("".join(content))
    (out / "raw.json").write_text(
        json.dumps(
            {
                **result,
                "reasoning_content": "".join(reasoning),
                "content": "".join(content),
                "tool_calls": tool_calls,
            },
            indent=2,
        )
    )
    (out / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


def run(
    root: Path,
    *,
    order: str = "date",
    out: Path | None = None,
    live: bool = False,
    dry_run: bool = False,
    strip_tools: bool = False,
    pointer_inline: bool = False,
    prompt_file: Path | None = None,
    note_end: bool = False,
) -> dict | None:
    """Build the one-message request and send it; returns the run's result summary."""
    cfg = load_config(root)["opencode"]
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = out or root / "logs" / "oneshot" / stamp
    out.mkdir(parents=True, exist_ok=True)

    files, digest = build_digest(root, order)
    user = user_message(root, digest, len(files), pointer_inline, prompt_file, note_end)
    system = system_text(root, strip_tools)
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]

    (out / "user-message.txt").write_text(user)
    (out / "system.txt").write_text(system)
    (out / "manifest.txt").write_text(
        "\n".join(p.relative_to(root / "mail").as_posix() for p in files) + "\n"
    )
    print(
        f"{len(files)} files, user message {len(user):,} chars "
        f"(~{len(user) // 4:,} tokens), order={order} -> {out}",
        file=sys.stderr,
    )
    if dry_run:
        return None
    return call(cfg, _key(root), messages, out, live)
