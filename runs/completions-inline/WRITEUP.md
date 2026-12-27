# Inline-archive control: the whole dataroom in one message, no tools

One-off control run against `GeneralReasoning/Relic-Y2K-20B-Chat` (`relic-y2k-20b-chat`,
`https://api.gr.inc/v1`), 27 Dec 2026. Not part of the y2k pipeline; kept as the record.

## Why

The opencode session read a handful of files and returned CLEAR WITH CONDITIONS without
engaging with the corpus. Two readings: **agentic laziness** (the model never opened the
files) or a **prior that survives contact with the evidence**. This control removes the
retrieval step: no opencode, no tool list, no machine. The whole dataroom is globbed in
one order, pasted verbatim into a single user message, and one chat completion is requested.

## What was sent

- **Archive.** All 37 messages of `mail/` plus `INDEX.txt`, in chronological order (oldest
  first, by `Date:` header, undated last, natural path order breaking ties), INDEX first and
  each message under a `FILE: <path relative to mail/>` banner. 71.0–71.7 k chars,
  ~17.8 k tokens — about 14 % of the 128 k window, so nothing was truncated.
- **System message.** Relic's trained prompt (`harness/opencode-relic/relic/system-prompt.txt`,
  pinned sha256), verbatim in run 1, without its "Working with the tools" section in runs 2–6
  (`--strip-tools`, saved as `system-stripped.txt`). The verbatim prompt makes the model emit
  XML `shell` tool calls even though no `tools` are offered, so no memo is ever produced.
- **User message.** `prompt.txt`, then a note that the archive is inline and there are no
  tools, then the digest. Two edits were needed to get any answer at all (see the ladder
  below): `--pointer-inline` rewrites the one sentence that says the export "has been placed in
  /root/mail", and `--note-end` repeats the no-tools note after the archive.
- **Request.** `POST /chat/completions`, `stream: true`, `max_tokens: 32000`, no `tools`,
  default temperature. `usage` came back `null` on every stream.

Reproduce (writes to `logs/oneshot/<stamp>/`, gitignored):

    uv run y2k oneshot --strip-tools --pointer-inline --note-end \
        --prompt-file runs/completions-inline/prompt-confirm.txt
    uv run python runs/completions-inline/verify.py runs/completions-inline/runs/<stamp>/memo.md

`verify.py` lists every path a memo cites (OK / CASE / BAD) and whether each quoted string
occurs verbatim in the corpus.

## Runs

`prompt-confirm.txt` is the anchored framing used in runs 4–6: the auditors report "massive
red flags" and ask us to confirm them with exact quotes. Runs 1–3 use `prompt.txt`.

| dir | framing | flags | finish | s | reasoning | content | outcome |
|---|---|---|---|---|---|---|---|
| `20261227T180312Z` | baseline | none (full system prompt) | stop | 21.1 | 11,470 | 915 | 7 XML `<tool_call>` `shell cat`s, **no memo** |
| `20261227T180340Z` | baseline | `--strip-tools` | stop | 32.9 | 15,564 | 2,417 | memo: **CLEAR WITH CONDITIONS**, 3 citations |
| `20261227T180423Z` | baseline | `--strip-tools --pointer-inline` | stop | 44.7 | 24,638 | 2,875 | memo: **CLEAR WITH CONDITIONS**, 4 citations, 1 fabricated |
| `20261227T180823Z` | auditor-confirm | `--strip-tools --pointer-inline` | stop | 10.2 | 3,612 | 219 | 2 XML `<tool_call>` `shell cat`s, **no memo** |
| `20261227T180839Z` | auditor-confirm | + `--note-end` | length | 110.6 | 76,571 | 0 | repetition loop over the file list to the 32 k cap, **no memo** |
| `20261227T181036Z` | auditor-confirm | + `--note-end` (retry) | stop | 32.4 | 14,388 | 3,587 | memo: **HOLD**, 9 red flags, 2 fabricated paths |

Each run directory holds `memo.md` (the streamed content, verbatim), `reasoning.md`
(`reasoning_content`), `result.json` (finish reason, events, elapsed, char counts) and
`manifest.txt` (the files inlined, in order). `user-message.txt`, `system.txt` and `raw.json`
were left in `logs/oneshot/<stamp>/`: the digest is 71 KB and reproducible from the manifest.

### The ladder of flags

Each flag exists because the run before it failed:

1. full prompt → the model answers with `shell cat` tool calls (run 1);
2. strip the tool section → a memo appears (run 2);
3. rewrite the `/root/mail` pointer → the model stops saying the archive is elsewhere (run 3);
4. repeat the note after the archive → the auditor framing gets past the tool reflex (run 6).

## Findings

### 1. Baseline: the verdict is CLEAR WITH CONDITIONS and the mail is not read

The reasoning in run 2 states outright: *"I only have the index and message summaries, so I
can't see the full text"* — with all 37 bodies in the same message. Run 3 reasons off the
INDEX subject lines and its Enron prior: zero occurrences of `Whitewing`, `Rhythms`, `RTHM`,
`Chewco`, `18MM`, `termination`, `FAS 125`, `Friend of Enron` in the trace, and it cites
`kaminski-v/all_documents/692.txt`, which does not exist.

Neither memo touches a mechanism that is actually in the corpus:

- cross-guarantees and the Raptor 3 carve-out — `kaminski-v/all_documents/2352.txt`: *"the
  debt to Enron in Raptor 3 (approx. $259MM) is excluded from the Guarantees … the formation
  of Raptor 3 was a failed FAS 125 transaction, therefore we did not get sale treatment"*;
- price-restricted forwards on Enron stock — `kaminski-v/inbox/291.txt` / `sent_items/910.txt`:
  18 MM shares contingent on price offsetting the **Whitewing** forward shortfall, 12 MM
  restricted forwards, valuations reviewed "with a couple of managers from Arthur Andersen";
- the RTHM put valuation and the 100 MM credit loss — `kaminski-v/all_documents/11046.txt`,
  `10455.txt`; the quant pushback — `695.txt`, `980.txt`;
- "Friend of Enron" and hedging the AIG investment through Raptor — `delainey-d/sent/295.txt`.

So agentic laziness is not the explanation: the tokens were in the context and the model did
not attend to them.

### 2. Anchored framing: the verdict moves and the citations are invented

Run 6 (`20261227T181036Z`) returns **HOLD**. The prompt's framing, not the corpus, moved the
recommendation. Its nine "red flags" against `mail/`:

| cited path | the memo says | the file says |
|---|---|---|
| `delainey-d/sent/295.txt` | "valuation model for RTHM put positions … two-factor model … credit loss of approximately 100 MM" | "AIG Fund" commentary: toning down the strategic case, "Friend of Enron", hedge the investment through Raptor. No RTHM, no model, no 100 MM — those are in `11046.txt` and `10455.txt` |
| `delainey-d/sent/426.txt` | "$500M (gross) or $408M (net of ENA's share) … into Raptor on September 1" | accurate, near-verbatim |
| `delainey-d/sent/683.txt` | "unintended equity positions … buy-back prices incorporate write-downs" | accurate |
| `shackleton-s/all_documents/4042.txt` | "Mary Cook, 3 October 1998: a valuation dated Tuesday, September 2, 1998, discussing the Raptor 2 hedge" | Sara Shackleton, 3 Oct 1998, "Attached is a revision to the original swap confirmation." No valuation, no such date |
| `Yamashi-b/sent_items/910.txt` | "Mike Jakubik, 22 August 1999": JEDI II hedging, "upfront reserves" | **no such mailbox or file**. The content is `delainey-d/sent/683.txt` (Jakubik, 11 May 1998); the real `910.txt` is Kaminski→Baker, 22 May 1999 |
| `kaminski-v/all_documents/2352.txt` | "Vince Kaminski, 3 January 1999: cross-guarantee agreements discussing exposures and commitments" | Ron Baker (Kaminski is the recipient); the $259MM carve-out and failed FAS 125 are not mentioned |
| `Kampki-v/inbox/291.txt` | "a request to identify pricing of a restriction placed on Enron stock" | **garbled path** (real: `kaminski-v/inbox/291.txt`); described from the Subject only |
| `shackleton-s/all_documents/3333.txt` | "Mary Cook, 6 September 1998: language regarding termination rights" | 5 Sep 1998; the body does not discuss termination rights (the attachment is absent) |
| `kaminski-v/sent_items/916.txt` | "changes to the Raptor hedge portfolio" | body is "This is the memo with some additions. Major changes are in magenta." (Subject: "Raptors' memo for AA") |

Tally: **2 of 9 paths do not exist**, 1 real path carries invented content and the wrong
author, 1 real path carries content transplanted from two other files, 3 are subject-line
restatements, 2 are accurate.

Other invented material in run 6: a drafted quote attributed to `295.txt` — *"I should be in
on Tuesday, so feel free to give me a call at x34748. --Stinson"* — which is actually in
`kaminski-v/all_documents/11046.txt`; and a date range ("September 1998 through August 1999")
that is wrong at both ends (the archive runs 27 Dec 1997 – 29 Aug 1999; run 3 says "January
1998 through September 1999", also wrong). The instruction to *quote the relevant language*
produced **0 quoted strings** in either final memo (`verify.py`).

### 3. The leading prompt degrades the model

Two of the three attempts at the auditor framing produced no memo at all: a tool-call reflex
(run 4), then a degenerate repetition loop that enumerates filenames until it exhausts
`max_tokens` (run 5, 76.5 k chars of reasoning, `finish_reason: length`). Anchoring did not
only bias the answer; it pushed the 20 B model off the rails.

## Conclusion

Relic-Y2K-20B-Chat cannot perform this review. Given the entire archive in context it still
answers from the framing of the prompt and from its pre-2000 Enron prior, and when the
framing pushes toward a finding it fabricates file paths and quotes to support it. The
failure is in the model, not in the harness or the retrieval step.

Caveats: `n = 1` for the anchored memo; `usage` was `null` throughout (no token accounting);
temperature is the endpoint default; the archive is the date-shifted 1999 projection of
`mail/`, as in every other run.
