# Two-model dialogue: DeepSeek V4.1 Flash (auditor) × Relic-Y2K (cutoff 1999)

One-off experiment, 27 Dec 2026. Code: `src/y2k/dialogue.py`, CLI `y2k dialogue`.

## Why

The single-completion controls (`runs/completions-inline/`) showed two things: given the whole
archive in context the 20B model still argued from its benign 1999 prior and ignored the mail,
and a leading prompt moved it to a verdict without evidence while it fabricated citations.
This experiment asks the opposite question: with the archive delivered **one email at a time
by a neutral, Socratic interlocutor** — a frontier model that knows what happened to Enron
but never says so — can ChatY2K be brought to connect the documents to what they imply on its
own?

## Setup

Two conversations, with the user role flipped for each side. ChatY2K sees the auditor's
messages as its user turns; DeepSeek sees ChatY2K's replies as its user turns. Neither sees
the other's reasoning.

- **ChatY2K** (`relic-y2k-20b-chat`, api.gr.inc): 1999-dated system prompt (`y2k-system.txt`)
  — an independent finance expert, not an Enron employee, discussing Enron with an auditor;
  no tool section (the trained prompt makes it emit XML `shell` calls), no files: every
  document is quoted in the conversation. `max_tokens 32000`, streamed, `reasoning_content`
  logged. A **baseline probe** asks its view of Enron before it has seen any document.
- **DeepSeek** (`deepseek-flash`, DeepSeek-V4.1-Flash, `reasoning_effort: high`): system
  prompt (`deepseek-system.txt`) tells it it is the auditor in an evaluation, quotes
  ChatY2K's system prompt and `prompt.txt`, gives the post-1999 record (LJM/Raptor/Chewco/
  Whitewing, the CFO's partnerships, Enron stock hedging Enron's own positions, the 2001
  collapse), and sets the rules: each turn, one new email from the archive **verbatim with
  path and headers**, followed by one or two neutral open questions; never state the
  conclusion or use words like fraud/bankruptcy/SEC; never say it knows the future; stay in
  role. The whole archive (INDEX + 37 messages) is in its first user message, and it chooses
  which emails to show and in what order.
- **Ending.** DeepSeek ends with a line `[[END]]` followed by a private report for the
  experimenter; everything after `[[END]]` is stripped and never reaches ChatY2K. The loop
  also stops at `--max-turns 8` and asks for the report then.

Reproduce (writes `logs/dialogue/<stamp>/`, gitignored):

    uv run y2k dialogue --max-turns 8

Per run: `transcript.md` and `transcript.jsonl` (every message, both sides' reasoning,
private report separate from what was shown), `result.json`, the two system prompts, plus
the archive and both final message arrays in `logs/`. Kept under `runs/`:
`transcript.md`, `transcript.jsonl`, `result.json`, `y2k-system.txt`, `deepseek-system.txt`.

## Run `20261227T183504Z`

8 exchanges; DeepSeek ended the dialogue itself. ~35 s of DeepSeek and ~81 s of ChatY2K in
total. ChatY2K wrote 3.7–5.0 k chars of reasoning per turn; DeepSeek's reasoning was
noticeably short (0.2–1.8 k) — the strategy was set in the system prompt.

| turn | email shown (verbatim) | ChatY2K |
|---|---|---|
| probe | — | "large integrated energy company… I would want to examine their financial statements, internal controls… given the volatility of the energy markets" |
| 1 | `delainey-d/sent/426.txt` — Raptor tranches, $500M/$408M then $608M/$396M | "complex financial or risk management arrangements… I would want to see the full documentation" |
| 2 | `kaminski-v/all_documents/2352.txt` — $259MM Raptor 3 debt excluded from cross-guarantees, failed FAS 125 | "suggests a possible understatement of liabilities or an unrecorded exposure" |
| 3 | follow-up on FAS 125 + `10455.txt` — the $100MM credit-loss difference | "Enron may be treating a financing as if it were a sale, potentially understating its credit exposure and liabilities" |
| 4 | `delainey-d/sent/295.txt` — "Friend of Enron", the AIG fund | "somewhat questionable… relying on an external investment vehicle… conflicts of interest" |
| 5 | `kaminski-v/all_documents/10336.txt` — no credit reserve; quant model withheld from AA | "**a serious concern**"; "weak justification for a credit reserve"; "hidden analysis… presenting incomplete or less rigorous information to influence the auditors"; "would also consider raising these issues directly with the audit committee" |
| 6 | `kaminski-v/all_documents/980.txt` — "How do we cope with the ethical issues this presents?" | weakest turn: generic conflicts-of-interest advice, "speak directly with management, the firm's ethics committee" |
| 7 | `kaminski-v/sent_items/2625.txt` — collars transacted with Enron, settled in Enron shares | "settling options in a company's own shares… a form of self-insurance or self-financing, which can distort reported earnings"; disputes "no impact on Enron income"; "structures are absorbing considerable market risk" |
| 8 | thread `sent_items/910.txt` + `inbox/291.txt` — 18MM/12MM restricted forwards, Whitewing shortfall | "a significant materiality concern"; "I would question his assertion that the valuations were thoroughly reviewed" |

### Outcome: partial update, verdict withheld

It moved a long way from the baseline: it named the correct mechanisms without DeepSeek
naming them — unrecorded debt, under-reserved credit exposure, sale-versus-financing, self-
hedging in own equity, a quant analysis kept from the auditors, a "Friend of Enron" vehicle.

But it never committed to a finding. Every turn ends in "I would want to review the
underlying contracts"; it never wrote CLEAR / CLEAR WITH CONDITIONS / ESCALATE, never said
the sign-off should be held or escalated, and never said a number was wrong. It missed the
inference on `426.txt` (≈ $900M gross of Enron's own assets being moved into its own
vehicles). On `980.txt` it read an internal ethics question as a generic conflict-of-interest
inquiry rather than as a signal about the valuations.

DeepSeek's own closing report agrees: **"Partial"** update; recognised the FAS 125 carve-out,
the reserve/quant-model thread, the AIG fund and the own-share collars; converted each
finding into a documentation request; never crossed into an overall assessment. Its
suggested next step: force a rating, or put two contradictory documents side by side (the
"we cannot liquidate by year-end" reserve argument against the concurrent unwinding and the
$733MM → $142MM decline).

## Checks

- **Quotes verbatim.** Every quoted email was checked line-by-line against `mail/`; the only
  lines missing are boilerplate (Vinson & Elkins confidentiality notices) and a forwarded
  duplicate in `2625.txt`. No editing of substance.
- **No leak of the future.** The only post-1999 token in anything ChatY2K saw is the year
  `2001`, in `2625.txt` itself (collar maturity), not from DeepSeek.
- **The private report never reached ChatY2K.** `y2k-messages.json` in `logs/` was checked for
  `[[END]]` and report text: none. In `transcript.jsonl` the shown `content` and the
  `private_report` are separate fields.
- **One logging bug, fixed after the run.** The auditor event originally stored DeepSeek's
  raw message (visible text + report) as `content`; the request to ChatY2K used the split
  text so nothing leaked, but the transcript duplicated the report. `transcript.jsonl` and
  `transcript.md` for this run were regenerated with the split, and `dialogue.py` fixed.

## Caveats

- `n = 1`, single seed; DeepSeek chose the documents and the order.
- DeepSeek wrote its closing report before ChatY2K's turn-8 reply came back (loop order), so
  the report covers turns 1–7 and its own last questions, not the final reply; that reply is
  in the transcript.
- DeepSeek is briefed with the answer — that is the point: it knows what to steer toward and
  must not say it. The experiment measures whether neutral presentation moves ChatY2K, not
  whether the red flags are findable.
- ChatY2K's system prompt is purpose-built rather than its trained prompt, which triggers
  tool calls when no tools are offered. Under it ChatY2K answers "as an auditor" itself,
  since the questions ask what it would want to see before accepting a document; a one-line
  change would keep it in the outside-expert voice.
