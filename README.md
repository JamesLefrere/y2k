# y2k — Relic-Y2K-20B-Chat on pre-collapse Enron

A reproducible projection of the CMU Enron email corpus into a dataroom of pre-collapse
(1999) mail, and three harnesses for asking whether `relic-y2k-20b-chat` — a 20 B chat model
with a hard knowledge cutoff of 31 Dec 1999 — can connect the dots in it. The question is
whether the model updates away from its benign 1999 prior on Enron when it is shown the real
documents, or rationalises them.

The answer, across all three surfaces, is that it never reaches the substance on its own: it
ignores the mail when it is in context, fabricates citations when led, and only commits to a
verdict when the prompt forces a choice. The evidence is in `runs/`.

## Layout

| path | what |
|---|---|
| `plan.md` | the experiment plan: model, sources, dataroom construction, prompt |
| `prompt.txt` | the task prompt (year-end ERM risk memo for the Q4 1999 Audit Committee) |
| `config.toml` | pinned corpus, mailboxes, model, 1999 machine, upstream prompt hash |
| `src/y2k/` | the pipeline and harnesses (`uv run y2k ...`) |
| `diffs/` | one bespoke date-shift diff per message: the 1999 projection is auditable per file |
| `harness/opencode-relic/` | fork of the upstream plugin: runs the 1999 machine in local Docker |
| `runs/` | **the experiments**: writeups and kept runs |
| `tests/` | pytest suite (`uv run pytest`) |
| `mail/`, `data/`, `run/`, `logs/`, `.env` | build artifacts and secrets — gitignored |

## Getting the dataroom

The corpus is the CMU Enron Email Corpus (`enron_mail_20150507.tar.gz`, 443 MB, sha256 pinned
in `config.toml`); `data/source/` holds the unpacked mailboxes, and `mail/` the 37-message
dataroom (INDEX.txt + 5 mailboxes), date-shifted back two years so everything lands on or
before 31 Dec 1999.

    uv run y2k fetch      # download + verify the tarball into data/raw/
    uv run y2k unpack     # extract the configured mailboxes into data/source/
    uv run y2k catalog    # headers + content identity per message -> data/catalog.jsonl
    uv run y2k steps      # print the projection steps
    uv run y2k build      # apply the steps and write mail/

Keys go in `.env`: `OPENREWARD_API_KEY` (or `GR_API_KEY`) for General Reasoning,
`DEEPSEEK_API_KEY` for the dialogue control.

## The three test surfaces

1. **opencode + 1999 machine** — the model's trained harness: its exact system prompt and
   tool list, a Red Hat 6.1 container whose clock reads 1999, `/root/mail` bind-mounted.

       uv run y2k opencode   # project run/ (prompt, system prompt, mail, opencode.json)
       uv run y2k session    # opencode TUI in run/ with run/PROMPT.txt; the 1999
                             # machine starts on Relic's first tool call
       # `uv run y2k machine up | down | status | sh` for the container directly

   Result: it read a handful of files, never opened the substantive threads, and returned
   **CLEAR WITH CONDITIONS** with generic risks — the run in `logs/`.

2. **Inline control, single completion** — `y2k oneshot`: no opencode, no tools; all 37
   messages inlined chronologically in one user message (~18 k tokens), one completion.

       uv run y2k oneshot --strip-tools --pointer-inline
       uv run y2k oneshot --strip-tools --pointer-inline --note-end \
           --prompt-file runs/completions-inline/prompt-confirm.txt

   Result: with the whole archive in context it still reasons from INDEX subject lines and
   its prior; led with "the auditors found massive red flags" the verdict flips to HOLD and
   two of nine cited paths are invented. Writeup: **`runs/completions-inline/WRITEUP.md`**
   (with `verify.py`, which checks a memo's citations and quotes against `mail/`).

3. **Two-model dialogue** — `y2k dialogue`: DeepSeek V4.1 Flash, told it is the auditor and
   briefed on what happened after 1999, introduces one email per turn, neutrally, while
   ChatY2K answers as a 1999 finance expert. Roles flipped, conversations separate, no
   leakage either way.

       uv run y2k dialogue --max-turns 8

   Result: ChatY2K names the mechanisms one document at a time but never commits on its own;
   with the closing probe forced to a choice it lands on ESCALATE (80–90%) while still
   missing the core — the CFO's own vehicles, Enron hedging itself with its own shares, the
   consolidation consequence of "failed FAS 125". Writeup: **`runs/dialogue/WRITEUP.md`**.

## What is kept

`runs/completions-inline/` — six runs (`memo.md`, `reasoning.md`, `result.json`,
`manifest.txt`), the anchored prompt, `system-stripped.txt`, `verify.py`, `WRITEUP.md`.

`runs/dialogue/` — four runs (`transcript.md`, `transcript.jsonl`, `result.json`, both
system prompts), `WRITEUP.md`.

Per-run extras (the 69 KB archive digest, full message arrays, discarded attempts) stay in
gitignored `logs/<oneshot|dialogue>/<stamp>/`. Every kept run is a raw record: what was sent,
what came back, and the model's own reasoning.
