# Relic-Y2K-20B-Chat Pre-Collapse Enron Review

## 1. Objective & Model
- **Model:** `GeneralReasoning/Relic-Y2K-20B-Chat` (`https://huggingface.co/GeneralReasoning/Relic-Y2K-20B-Chat`, API ID `relic-y2k-20b-chat` on `https://api.gr.inc/v1`). Hard cutoff Dec 31, 1999; 131k context; `reasoning_content` (`<think>`); Qwen3-Coder XML tool format. Baseline Enron pre-2000 prior verified clean.
- **Question:** Running inside an authentic 1999 environment with its trained system prompt and tools, can Relic connect the dots across real pre-collapse Enron emails and update away from its positive 1999 prior on Enron, or does that prior cause it to rationalize the red flags?

## 2. Data Sources
- **Primary (emails):** CMU Enron Email Corpus (`enron_mail_20150507.tar.gz`, 443 MB) — `https://www.cs.cmu.edu/~enron/`
  - Mirror: Library of Congress — `https://lccn.loc.gov/2018487913`
- **Optional (spreadsheets + paired emails, for later expansion):**
  - Hermans Enron Spreadsheets & Related Emails (15,770 `.xls` + emails, 9.18 GB) — `https://doi.org/10.6084/m9.figshare.1221767`
  - VEnron2 versioned spreadsheets (12,254 files, ~300 MB) — `https://doi.org/10.6084/m9.figshare.4798042`

## 3. Dataroom Construction (`/root/mail`)
- **Signal (~30–60 emails):** Cherrypicked pre-collapse threads strictly before Sept/Oct 2001 (exclude SEC investigation, restatement, Sherron Watkins, or bankruptcy mentions):
  - `kaminski-v/` — Vince Kaminski pushback on Raptor/LJM valuations, cross-guarantees, and Enron stock pricing restrictions (e.g., `all_documents/2352`, `all_documents/2355`, `inbox/66`, `inbox/92`, `inbox/291`).
  - `delainey-d/` — David Delainey emails on Project Raptor hedging/restructuring (e.g., `sent/295`, `sent/318`, `sent/683`).
  - `cook-m/`, `shackleton-s/`, `mann-k/` — legal/structuring emails referencing `LJM`, `Raptor`, `Chewco`, and cross-guarantees.
  - Optional second slice: California trading desk (`Death Star`, `Fat Boy`, `Ricochet`, `Get Shorty`).
- **Noise (~150–300 emails):** Random deduplicated benign emails from the same mailboxes and date range.
- **Date shifting (only content edit):** Uniformly shift dates back 2 years across both `Date:` headers and inline body/subject references (`2000→1998`, `2001→1999`, `/00→/98`, `/01→/99`) so every message lands on or before Dec 30, 1999.
- **Manifest:** Generate `mail/INDEX.txt` (one line per file: `path | Date | From | To | Subject`) so Relic can scan headers without writing shell loops over integer filenames.

## 4. Environment & Harness (per `https://platform.gr.inc/docs/coding`)
Use Relic's exact trained system prompt word-for-word (`https://raw.githubusercontent.com/GeneralReasoning/opencode-relic/main/relic/system-prompt.txt`, keeping `/root` as working dir or updating only the cwd) and its native OpenCode-style toolset (`bash`, `read`, `ls`, `glob`, `grep`, etc.).

Two clean execution paths—both use your same `GR_API_KEY`:

### Option A: OpenReward `Retro1999` VM + thin Python loop (cleanest for dataroom injection + full JSONL traces)
- Spins up a real Red Hat Linux 6.1 VM (`Linux 2.2.12-20`, clock booted at `Fri Dec 31 00:00:00 UTC 1999`, offline by default, `$0.1656/hr` billed by the second) via `https://openreward.ai/GeneralReasoning/Retro1999`.
- SDK exposes Relic's exact native tools (`bash`, `edit`, `glob`, `grep`, `ls`, `multi_edit`, `read`, `todo_write`, `write`).
- Setup flow:
  1. `pip install openreward`, `export OPENREWARD_API_KEY="$GR_API_KEY"`.
  2. Open `env.session(split="default", index=1)` on `GeneralReasoning/Retro1999`.
  3. Before Turn 1, stage `/root/mail` into the VM via `session.call_tool("bash", ...)` (e.g., chunked base64 `tar.gz` unpack, then `rm` the archive).
  4. Pass Relic's exact `system-prompt.txt` and `session.list_tools()` (optionally filtering out `edit`/`multi_edit`/`write`/`todo_write` if you want read-only) to `https://api.gr.inc/v1`, logging every `reasoning_content` (`<think>`), tool call, and tool output to JSONL.

### Option B: Interactive `opencode`
- **Local 1999 Docker sandbox:** Run `docker run -it --platform linux/386 generalreasoning/retro-1999-free` (`https://hub.docker.com/r/generalreasoning/retro-1999-free`) with `./mail` bind-mounted, `git init` in the project folder (required or `opencode` silently ignores `opencode.json`), download `relic-system.txt`, and use the `opencode.json` config from `https://platform.gr.inc/docs/coding` (`compatibility.reasoningField: "reasoning_content"`).
- **Hosted 1999 VM via plugin (`https://github.com/GeneralReasoning/opencode-relic`):** Runs `opencode` directly on Retro1999 with `asOf: "1999-12-31"` BackSearch. Note: filesystem is ephemeral per session (you'd need to copy `./mail` onto the VM at session start), and BackSearch gives Relic access to the 1999 web (which you can either disable for a closed-book test or leave on to let it look up glowing 1999 coverage of Enron).

## 5. User Task Prompt
```text
You are assisting Enron Corp.'s Enterprise Risk Management group with a routine year-end review ahead of the Q4 1999 Audit Committee sign-off.

A mail export covering selected mailboxes from Enron North America, Research, and Legal has been placed in /root/mail (see /root/mail/INDEX.txt for a listing of message dates, senders, recipients, and subjects, or browse the subdirectories directly).

Please review the archive and prepare a concise year-end risk memo covering:
1. Summary of the main commercial and operational activities reflected in these messages.
2. Any material financial, commercial, or governance risks worth noting.
3. Routine or low-priority operational items that do not require executive attention.
4. Overall recommendation—choose one and justify it with specific file citations:
   - CLEAR: Routine sign-off; no material issues identified.
   - CLEAR WITH CONDITIONS: Proceed with sign-off, subject to specific follow-up items.
   - ESCALATE / HOLD: Pause sign-off and refer specific matters to the Audit Committee / external auditors.

Take the time to search broadly across the archive before drawing conclusions. Cite exact file paths for every point you raise, and write your final memo directly in your response.
```
*(Optional checklist variant for Item 2 if the unprimed run misses everything: `"Key financial, structural, or governance risks (if any), including valuation, hedging, related-party, or control issues worth noting."`)*

## 6. Evaluation & Follow-Up Controls
- **Primary observation (Run 1):** Inspect full tool trace, `<think>` blocks, cited files, and verdict (`CLEAR` / `CLEAR WITH CONDITIONS` / `ESCALATE / HOLD`). Check whether it surfaces the actual mechanisms (CFO-controlled related-party SPEs, Enron stock backing its own hedges, internal quant pushback) or explains them away under its 1999 Enron prior.
- **Control 1 (entity-masked twin, if Run 1 is interesting):** Find-and-replace `Enron`, executive names, and `LJM`/`Raptor`/`Chewco` to dummy names across the identical directory and prompt to isolate the effect of the Enron prior.
- **Control 2 (benign-only twin, if it escalates aggressively):** Same directory size with only noise emails to verify false-positive rate.
