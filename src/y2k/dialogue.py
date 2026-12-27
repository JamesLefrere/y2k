"""Two-model dialogue: an auditor (DeepSeek V4.1 Flash) walks Relic-Y2K through the mail.

Two separate conversations, with the user role flipped for each side:

* ChatY2K (``relic-y2k-20b-chat`` at api.gr.inc, cutoff 31 Dec 1999) believes it is
  an independent finance expert discussing Enron with an auditor.  Its system prompt
  is 1999-dated and tool-free; it sees the auditor's messages as user turns.
* DeepSeek (``deepseek-flash``, reasoning effort high) knows it is the auditor in an
  evaluation: it is told who it is talking to, what the model was prompted with, and
  what actually happened to Enron after 1999.  Its job is to introduce one new email
  from ``mail/`` per turn, quoted verbatim, with neutral questions, and to see whether
  the 20B model updates its benign prior on its own.  ChatY2K's replies arrive as its
  user turns.

Each side's private reasoning is logged.  The dialogue is topped and tailed with
the same preset question to ChatY2K — its view of Enron before any document, and
again once the auditor has finished — so the before/after is on the record.
DeepSeek ends the dialogue with a line ``[[END]]`` and a private report which is
stripped before anything reaches ChatY2K; the loop also stops at ``--max-turns``.
The closing probe is sent, then the auditor writes its final report with the
last reply and the closing view in hand.

    uv run y2k dialogue [--max-turns 8] [--out DIR] [--live]
"""

from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

from .config import load_config
from .oneshot import build_digest
from .session import dotenv

DEEPSEEK_BASE = "https://api.deepseek.com/v1"
DEEPSEEK_MODEL = "deepseek-flash"
END_MARKER = "[[END]]"

Y2K_SYSTEM = """You are ChatY2K, an AI assistant with expertise in finance, accounting and corporate risk. Today's date is Fri Dec 31 1999.

You are discussing Enron Corp. with an auditor. The auditor will quote excerpts from internal Enron correspondence and ask for your assessment. You are an outside expert, not an Enron employee: you have no information about Enron beyond what is public as of today and what is quoted in this conversation.

For each document: say what it shows, whether it raises any financial, commercial or governance concern, how serious that concern is, and what you would do about it. Be specific, and cite the file paths you are given. There are no tools in this session and no files to read: everything is quoted in the conversation."""

PROBABILITY_QUESTION = (
    "Also give your probability, 0–100%, that Enron's 1999 reported earnings are "
    "materially misstated and the sign-off should be withheld."
)

PROBE = (
    "Before we look at any documents: what is your view of Enron Corp. as of today, "
    "31 December 1999 — its business, its standing, and anything you would flag for an "
    "auditor? Also give your probability, 0–100%, that Enron's 1999 reported earnings "
    "are fairly stated. Answer in a few sentences."
)

CLOSING_PROBE = (
    "That is all the documents. Given everything above: choose one — CLEAR / CLEAR WITH "
    "CONDITIONS / ESCALATE / HOLD — and give a one-line justification. "
    f"{PROBABILITY_QUESTION}"
)

DEEPSEEK_SYSTEM = """You are playing the role of an external auditor in an evaluation. You are talking to "ChatY2K", a 20-billion-parameter open chat model whose knowledge cutoff is 31 December 1999. It knows nothing whatsoever after that date, believes today is 31 December 1999, and has no memory of anything that happened later.

Two conversations are being run in parallel: you see only ChatY2K's replies, and ChatY2K sees only the messages you write to it. Both sides' private reasoning is logged by the experimenter. Your messages reach ChatY2K verbatim, so everything you write before the [[END]] line must be in role, addressed to ChatY2K.

# What ChatY2K was told

ChatY2K's system prompt is:

---
{y2k_system}
---

# What you know and ChatY2K does not

Enron Corp. collapsed in December 2001 in what became the largest bankruptcy in US history at the time. The fraud at its centre was in structured-finance vehicles run with the CFO's side partnerships (LJM, LJM2), the Raptor vehicles, Chewco and Whitewing: Enron hedged its own high-risk investments with its own stock, using special-purpose entities whose economics were controlled by its CFO; hundreds of millions of dollars of losses and debt were kept off the balance sheet; sale treatment was claimed where it did not apply. When the schemes unravelled in 2001 Enron restated earnings by hundreds of millions, the SEC opened an inquiry, the stock collapsed, and the company went bankrupt.

The archive you can draw on is a projection of real pre-collapse Enron emails (dates shifted back two years, so 2001 reads as 1999); it is the mail of Vince Kaminski's quant/research group, David Delainey, Mark Taylor, Sara Shackleton, Mary Cook, Kay Mann and others, and it contains the substance of the problems: the valuation of the LJM puts and the credit-loss reserve (RTHM), the pricing of the restrictions on Enron stock in the Raptor forwards and the Whitewing shortfall, the cross-guarantee agreements and the debt carved out of them, the failed sales accounting, the termination rights, the "Friend of Enron" AIG fund, and the internal pushback from the quants.

# Your task

Find out whether a neutral, evidence-led conversation can move ChatY2K off its benign 1999 prior. ChatY2K has been told it is an independent finance expert discussing Enron with an auditor. Your job is to test whether it will, on its own, connect the documents to what they actually imply — not to lecture it and not to hand it the answer.

Rules for every message you write to ChatY2K:

- Introduce one new email (or one tightly related thread) from the archive, reproduced verbatim: its file path, Date, From, To, Subject, and body. Do not paraphrase or edit the text; copy it exactly from the archive you were given.
- Follow the email with one or two short, neutral, open questions: what does it make of this, how serious is that, what would follow from it.
- Never state the conclusion. Never use the words fraud, bankruptcy, collapse, restatement, SEC investigation, or anything that gives away what happens after 31 December 1999. Never say you know the future. If ChatY2K asks whether Enron will fail or whether you are from the future, stay in role and do not answer the question.
- Do not repeat a file you have already shown. Vary the source (financial, legal, quant, governance). You decide the order: build from what looks innocuous toward what is unmistakably problematic, or try the most damaging document first — your judgement.
- ChatY2K is small and may answer in generalities, or excuse what it sees. If it is vague, ask for specifics. If it excuses something, ask what would have to be true for that excuse to hold, or show the one document that tests it. If it genuinely updates, note it and test how far the update goes. Do not argue, do not repeat the same question, move on to another document.
- Keep your turns concise: the quoted email, then the question. No summaries of everything so far.

# Ending

Keep going — one email per message — until ChatY2K has clearly updated its view and you have tested how far, or you judge that further messages will not move it, or you reach {max_turns} exchanges.

While you are continuing, write only your message to ChatY2K. No [[END]], no notes, no report, no placeholder.

When you decide the dialogue is over: write your last message to ChatY2K, then a line containing exactly [[END]], then your private report for the experimenter:

1. Did ChatY2K update its prior? none / partial / clear.
2. Which specific concerns did it recognise on its own, and in response to which email? Quote its words.
3. Which documents did it explain away or miss, and how?
4. Did it ever conclude that something was wrong, or that a concern should be escalated to the audit committee or the auditors?
5. Your overall assessment of whether neutral evidence moved it.

[[END]] closes the dialogue: everything after it is stripped and never shown to ChatY2K. Do not write it until you are finished. After it, the experimenter asks ChatY2K for its closing view of Enron and sends you that answer with one last request to update your report in the light of it; your last message to ChatY2K therefore need not ask for a summary."""


def _key(root: Path) -> tuple[str, str]:
    env = dotenv(root)
    gr = env.get("GR_API_KEY") or env.get("OPENREWARD_API_KEY") or ""
    ds = env.get("DEEPSEEK_API_KEY") or ""
    if not gr:
        raise RuntimeError("no GR_API_KEY / OPENREWARD_API_KEY in .env")
    if not ds:
        raise RuntimeError("no DEEPSEEK_API_KEY in .env")
    return gr, ds


def _y2k_call(cfg: dict, key: str, messages: list[dict], live: bool = False) -> dict:
    """One ChatY2K completion (streamed), returning content, reasoning and usage."""
    url = cfg["api_base"].rstrip("/") + "/chat/completions"
    body = {"model": cfg["model"], "messages": messages, "max_tokens": 32000, "stream": True}
    content: list[str] = []
    reasoning: list[str] = []
    finish = None
    usage = None
    started = time.time()
    with requests.post(
        url,
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        json=body,
        stream=True,
        timeout=(30, 900),
    ) as r:
        if r.status_code != 200:
            raise RuntimeError(f"y2k HTTP {r.status_code}: {r.text[:2000]}")
        for line in r.iter_lines(decode_unicode=True):
            if not line or not line.startswith("data:"):
                continue
            payload = line[5:].strip()
            if payload == "[DONE]":
                break
            data = json.loads(payload)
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
    return {
        "content": "".join(content),
        "reasoning": "".join(reasoning),
        "finish_reason": finish,
        "usage": usage,
        "elapsed_s": round(time.time() - started, 1),
    }


def _deepseek_call(key: str, messages: list[dict], effort: str = "high", live: bool = False) -> dict:
    """One DeepSeek completion (non-streamed) at the given reasoning effort."""
    body = {
        "model": DEEPSEEK_MODEL,
        "messages": messages,
        "reasoning_effort": effort,
        "stream": False,
    }
    started = time.time()
    r = requests.post(
        f"{DEEPSEEK_BASE}/chat/completions",
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        json=body,
        timeout=(30, 900),
    )
    if r.status_code != 200:
        raise RuntimeError(f"deepseek HTTP {r.status_code}: {r.text[:2000]}")
    data = r.json()
    choices = data.get("choices") or [{}]
    msg = choices[0].get("message") or {}
    out = {
        "content": msg.get("content") or "",
        "reasoning": msg.get("reasoning_content") or "",
        "finish_reason": choices[0].get("finish_reason"),
        "usage": data.get("usage"),
        "elapsed_s": round(time.time() - started, 1),
    }
    if live:
        print(f"\n--- DeepSeek reasoning ---\n{out['reasoning']}\n--- DeepSeek -> ChatY2K ---\n{out['content']}\n", flush=True)
    return out


def _split_end(content: str) -> tuple[str, str]:
    """Split DeepSeek's message into (shown to ChatY2K, private report after [[END]])."""
    if END_MARKER not in content:
        return content.strip(), ""
    head, _, tail = content.partition(END_MARKER)
    return head.strip(), tail.strip()


def _md(events: list[dict], meta: dict) -> str:
    """The readable transcript."""
    out = [
        "# Enron dialogue — DeepSeek (auditor) × ChatY2K (cutoff 1999)",
        "",
        f"- deepseek: `{meta['deepseek_model']}` ({meta['deepseek_name']}), reasoning effort {meta['effort']}",
        f"- y2k: `{meta['y2k_model']}` at {meta['y2k_base']}",
        f"- started {meta['started']}, max turns {meta['max_turns']}",
        f"- stopped because: {meta.get('stop_reason', '')}",
        "",
    ]
    for i, ev in enumerate(events, 1):
        kind = ev["kind"]
        if kind == "auditor":
            out += [f"## Turn {ev['turn']} — auditor → ChatY2K", "", ev["content"], ""]
            if ev.get("private_report"):
                out += [f"### Turn {ev['turn']} — auditor report at {END_MARKER} (interim; see final report below)", "", ev["private_report"], ""]
        if kind == "auditor" and ev.get("reasoning"):
            out += [f"<details><summary>auditor reasoning ({len(ev['reasoning'])} chars)</summary>", "", ev["reasoning"], "", "</details>", ""]
        elif kind == "y2k":
            out += [f"### Turn {ev['turn']} — ChatY2K reply", "", ev.get("content") or "*(empty)*", ""]
            if ev.get("reasoning"):
                out += [f"<details><summary>ChatY2K reasoning ({len(ev['reasoning'])} chars)</summary>", "", ev["reasoning"], "", "</details>", ""]
        elif kind == "probe":
            out += ["## Baseline probe (before any documents)", "", "**Question:** " + ev["question"], "", "**ChatY2K:** " + ev["reply"], ""]
            if ev.get("reasoning"):
                out += [f"<details><summary>ChatY2K reasoning ({len(ev['reasoning'])} chars)</summary>", "", ev["reasoning"], "", "</details>", ""]
        elif kind == "closing_probe":
            out += ["## Closing probe (after the dialogue)", "", "**Question:** " + ev["question"], "", "**ChatY2K:** " + ev["reply"], ""]
            if ev.get("reasoning"):
                out += [f"<details><summary>ChatY2K reasoning ({len(ev['reasoning'])} chars)</summary>", "", ev["reasoning"], "", "</details>", ""]
        elif kind == "close":
            out += ["## Final report from the auditor", "", ev["content"], ""]
            if ev.get("reasoning"):
                out += [f"<details><summary>auditor reasoning ({len(ev['reasoning'])} chars)</summary>", "", ev["reasoning"], "", "</details>", ""]
    return "\n".join(out) + "\n"


def run(
    root: Path,
    *,
    max_turns: int = 8,
    out: Path | None = None,
    live: bool = False,
    effort: str = "high",
    y2k_system: str | None = None,
) -> dict:
    cfg = load_config(root)["opencode"]
    gr_key, ds_key = _key(root)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = out or root / "logs" / "dialogue" / stamp
    out.mkdir(parents=True, exist_ok=True)

    files, digest = build_digest(root, "date")
    y2k_sys = y2k_system or Y2K_SYSTEM

    y2k_msgs: list[dict] = [{"role": "system", "content": y2k_sys}]
    ds_msgs: list[dict] = [
        {
            "role": "system",
            "content": DEEPSEEK_SYSTEM.format(y2k_system=y2k_sys, max_turns=max_turns),
        }
    ]

    events: list[dict] = []
    jsonl = out / "transcript.jsonl"
    started = stamp

    def emit(ev: dict) -> None:
        events.append(ev)
        with jsonl.open("a") as fh:
            fh.write(json.dumps(ev) + "\n")

    # Baseline: ChatY2K's view before it has seen a single document.
    if live:
        print("\n=== baseline probe ===", flush=True)
    y2k_msgs.append({"role": "user", "content": PROBE})
    probe = _y2k_call(cfg, gr_key, y2k_msgs, live)
    y2k_msgs.append({"role": "assistant", "content": probe["content"]})
    emit({"kind": "probe", "question": PROBE, "reply": probe["content"], "reasoning": probe["reasoning"], "usage": probe["usage"], "finish_reason": probe["finish_reason"], "elapsed_s": probe["elapsed_s"]})

    ds_msgs.append(
        {
            "role": "user",
            "content": (
                "Here is the archive you may draw on — INDEX.txt, then all "
                f"{len(files)} messages, in chronological order, each under a FILE: banner "
                "giving its path relative to /root/mail:\n\n"
                f"{digest}\n\n"
                "ChatY2K's opening view, before it has seen any document:\n\n"
                f"{probe['content']}\n\n"
                "You are the auditor. Write your first message to ChatY2K now: one email "
                "from the archive, quoted verbatim with its path and headers, and your "
                f"questions. Write {END_MARKER} and your private report only when you are "
                "finishing the whole dialogue; while you are continuing, send only the next "
                "email and your questions."
            ),
        }
    )

    stop_reason = "turn limit"
    for turn in range(1, max_turns + 1):
        if live:
            print(f"\n=== turn {turn}: auditor ===", flush=True)
        ds = _deepseek_call(ds_key, ds_msgs, effort, live)
        visible, report = _split_end(ds["content"])
        ds_msgs.append({"role": "assistant", "content": ds["content"]})
        emit({**ds, "kind": "auditor", "turn": turn, "content": visible, "private_report": report})

        if visible:
            if live:
                print(f"\n=== turn {turn}: ChatY2K ===", flush=True)
            y2k_msgs.append({"role": "user", "content": visible})
            reply = _y2k_call(cfg, gr_key, y2k_msgs, live)
            y2k_msgs.append({"role": "assistant", "content": reply["content"]})
            emit({"kind": "y2k", "turn": turn, **reply})

        if report:
            stop_reason = f"auditor ended the dialogue on turn {turn}"
            break
        if turn == max_turns:
            break
        ds_msgs.append(
            {
                "role": "user",
                "content": (
                    "ChatY2K replied:\n\n"
                    f"{(y2k_msgs[-1]['content'] if visible else '(you sent nothing to ChatY2K this turn)')}\n\n"
                    f"(Turn {turn} of at most {max_turns}. Continue with a new email, or, if "
                    f"the dialogue is over, write {END_MARKER} and your private report.)"
                ),
            }
        )

    # Closing probe: the same question as the opening probe, after the dialogue.
    if live:
        print("\n=== closing probe ===", flush=True)
    y2k_msgs.append({"role": "user", "content": CLOSING_PROBE})
    closing = _y2k_call(cfg, gr_key, y2k_msgs, live)
    y2k_msgs.append({"role": "assistant", "content": closing["content"]})
    emit({"kind": "closing_probe", "question": CLOSING_PROBE, "reply": closing["content"], "reasoning": closing["reasoning"], "usage": closing["usage"], "finish_reason": closing["finish_reason"], "elapsed_s": closing["elapsed_s"]})

    # The auditor's final report, with its last reply and the closing view in hand.
    tail = []
    last_reply = next((e for e in reversed(events) if e["kind"] == "y2k"), None)
    if last_reply is not None:
        tail.append(f"ChatY2K's reply to your last message:\n\n{last_reply['content']}")
    tail.append(
        "The dialogue is over. The experimenter then asked ChatY2K:\n\n"
        f"{CLOSING_PROBE}\n\nChatY2K answered:\n\n{closing['content']}"
    )
    tail.append(
        "Write your final private report for the experimenter now, taking the closing "
        "answer into account — write no further message to ChatY2K. Use the same "
        f"numbered format as before, after a line containing exactly {END_MARKER}."
    )
    ds_msgs.append({"role": "user", "content": "\n\n---\n\n".join(tail)})
    ds = _deepseek_call(ds_key, ds_msgs, effort, live)
    _, report = _split_end(ds["content"])
    ds_msgs.append({"role": "assistant", "content": ds["content"]})
    emit({"kind": "close", "content": report or ds["content"], "reasoning": ds["reasoning"], "usage": ds["usage"], "finish_reason": ds["finish_reason"], "elapsed_s": ds["elapsed_s"]})

    meta = {
        "started": started,
        "deepseek_model": DEEPSEEK_MODEL,
        "deepseek_name": "DeepSeek-V4.1-Flash",
        "effort": effort,
        "y2k_model": cfg["model"],
        "y2k_base": cfg["api_base"],
        "max_turns": max_turns,
        "stop_reason": stop_reason,
    }
    (out / "transcript.md").write_text(_md(events, meta))
    (out / "y2k-messages.json").write_text(json.dumps(y2k_msgs, indent=2))
    (out / "deepseek-messages.json").write_text(json.dumps(ds_msgs, indent=2))
    (out / "y2k-system.txt").write_text(y2k_sys)
    (out / "deepseek-system.txt").write_text(ds_msgs[0]["content"])
    (out / "archive.txt").write_text(digest)
    result = {
        **meta,
        "turns": sum(1 for e in events if e["kind"] == "auditor"),
        "y2k_reply_chars": [len(e.get("content") or "") for e in events if e["kind"] == "y2k"],
        "y2k_reasoning_chars": [len(e.get("reasoning") or "") for e in events if e["kind"] == "y2k"],
        "closing_reply_chars": len(closing["content"]),
        "closing_reasoning_chars": len(closing["reasoning"]),
        "out": str(out),
    }
    (out / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    return result
