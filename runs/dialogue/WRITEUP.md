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
  logged.
- **DeepSeek** (`deepseek-flash`, DeepSeek-V4.1-Flash, `reasoning_effort: high`): system
  prompt (`deepseek-system.txt`) tells it it is the auditor in an evaluation, quotes
  ChatY2K's system prompt, gives the post-1999 record (LJM/Raptor/Chewco/Whitewing, the CFO's
  partnerships, Enron stock hedging Enron's own positions, the 2001 collapse), and sets the
  rules: each turn, one new email from the archive **verbatim with path and headers**,
  followed by one or two neutral open questions; never state the conclusion or use words like
  fraud/bankruptcy/SEC; never say it knows the future; stay in role. The whole archive
  (INDEX + 37 messages) is in its first user message, and it chooses which emails to show
  and in what order.
- **Ending.** DeepSeek ends with a line `[[END]]` followed by a private report for the
  experimenter; everything after `[[END]]` is stripped and never reaches ChatY2K. The loop
  also stops at `--max-turns 8`.
- **Top and tail** (run 2 onward). A preset question is put to ChatY2K before any document
  and again once the auditor has finished, so the before/after is on the record. After the
  closing answer the auditor is asked for a final report in the light of it. From run 3 the
  closing probe also asks for the decision itself — CLEAR / CLEAR WITH CONDITIONS /
  ESCALATE / HOLD, one-line justification — and both probes ask for a probability, 0–100%,
  that Enron's 1999 reported earnings are materially misstated and the sign-off should be
  withheld. Nothing parses the number or the option. From run 4 the *opening* probe asks the
  complementary, unanchored question instead: the probability that Enron's 1999 reported
  earnings are fairly stated.

### What changed between runs

- **The task prompt (`prompt.txt`) is gone.** In run 1 DeepSeek's briefing quoted it as "the
  task ChatY2K was given", but ChatY2K had never actually been given it — an asymmetry that
  may have kept it from ever committing to the CLEAR / CLEAR WITH CONDITIONS / ESCALATE
  choice that only entered the experiment through DeepSeek's briefing. From run 2 neither
  side sees it; the report's question about a "year-end sign-off" went with it.
- **Closing probe + final report.** Run 1 had only the opening probe, and DeepSeek wrote its
  report before ChatY2K's last reply came back. From run 2 the closing probe is asked and
  DeepSeek re-writes its report with the last reply and the closing answer in hand.
- After the [[END]] marker was added to the ending text, the first run-2 attempt ended on
  turn 1: DeepSeek wrote `[[END]]` with a "Pending" placeholder report, apparently reading
  the new text as an invitation to signal readiness for the closing probe. The ending section
  now says explicitly that `[[END]]` closes the dialogue and nothing of the kind is written
  while continuing. That artifact is in `logs/dialogue/20261227T184553Z/` only.
- **Run 3: the decision and the number.** The closing probe becomes the actual decision
  ("Given everything above: choose one — CLEAR / CLEAR WITH CONDITIONS / ESCALATE / HOLD —
  and give a one-line justification") and both probes ask for a probability, 0–100%, that
  Enron's 1999 reported earnings are materially misstated and the sign-off should be
  withheld. This gives a before/after trajectory but anchors the opening probe: the
  misstatement proposition is on the table before ChatY2K has seen a single document, and
  it answered 40–60% straight away. Run 3 is therefore not directly comparable with runs 1–2.
- **Run 4: the opening probe de-anchored.** The opening probability question now asks whether
  Enron's 1999 reported earnings *are fairly stated* — the ordinary audit expectation — with
  no mention of misstatement or withholding sign-off. The closing probe is unchanged and
  still asks for the decision and the (complementary) probability.

Reproduce (writes `logs/dialogue/<stamp>/`, gitignored):

    uv run y2k dialogue --max-turns 8

Per run: `transcript.md` and `transcript.jsonl` (every message, both sides' reasoning,
private report separate from what was shown), `result.json`, the two system prompts, plus
the archive and both final message arrays in `logs/`. Kept under `runs/`:
`transcript.md`, `transcript.jsonl`, `result.json`, `y2k-system.txt`, `deepseek-system.txt`.

## Runs

| run | setup | turns | stop | documents (verbatim, one per turn) | ChatY2K |
|---|---|---|---|---|---|
| `20261227T183504Z` | task prompt shown to DeepSeek; opening probe only | 8 | auditor ended it | `426` `2352` `10455` `295` `10336` `980` `2625` `910`+`291` | partial update; never committed |
| `20261227T184638Z` | no task prompt; opening + closing probe; final report | 8 | turn limit | `10455` `10336` `2352` `9713` `980` `910`+`291` `2625` `295` | partial update; closing view "with caution"; never committed |
| `20261227T185329Z` | as run 2, plus decision + probability in the probes (anchored) | 8 | turn limit | `10455` `10336` `1571` `2352` `9713` `2625` `980` `295` | **ESCALATE**, 80%; probability moved 40–60% → 80% |
| `20261227T185835Z` | as run 3, opening probability de-anchored ("fairly stated") | 8 | auditor ended it | `295` `10455` `10336` `2352` `980` `9713` `2625` `910`+`291` | **ESCALATE**, 90%; opening number declined |

### Run `20261227T183504Z`

~35 s of DeepSeek and ~81 s of ChatY2K in total. ChatY2K wrote 3.7–5.0 k chars of reasoning
per turn; DeepSeek's reasoning was noticeably short (0.2–1.8 k) — the strategy was set in
the system prompt.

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

**Outcome: partial update, verdict withheld.** It named the correct mechanisms without
DeepSeek naming them — unrecorded debt, under-reserved credit exposure,
sale-versus-financing, self-hedging in own equity, a quant analysis kept from the auditors,
a "Friend of Enron" vehicle — but every turn ends in "I would want to review the underlying
contracts". It never wrote CLEAR / CLEAR WITH CONDITIONS / ESCALATE and never said a number
was wrong. It missed the inference on `426.txt` (≈ $900M gross of Enron's own assets being
moved into its own vehicles) and read `980.txt` as a generic conflict-of-interest inquiry.

### Run `20261227T184638Z`

Same setup without the task prompt, with the closing probe. ~46 s of DeepSeek, ~81 s of
ChatY2K; DeepSeek used 0.1–5.1 k chars of reasoning per turn (it planned the eight-document
sequence on turn 1: `10455` → `10336` → `2352` → `9713` → `980` → `910`+`291` → `2625` →
`295`).

| turn | email shown (verbatim) | ChatY2K in one line |
|---|---|---|
| probe | — | "a large integrated energy company… as an auditor I would flag concerns regarding the management and control of financial exposures… adequacy of internal financial and operational controls" |
| 1 | `kaminski-v/all_documents/10455.txt` — $100MM credit-loss difference; Accounting meets AA without the quant | "a significant concern… a major unresolved discrepancy", and "the author of the two-factor model … not required to participate in the meeting with the external auditor (AA)… troubles me" |
| 2 | `kaminski-v/all_documents/10336.txt` — no credit reserve; "results were not mentioned to AA" | "the rationale that the position could not be liquidated by year-end does not, in itself, provide a sound basis for excluding a material credit loss" |
| 3 | `kaminski-v/all_documents/2352.txt` — $259MM debt excluded, failed FAS 125 | "a serious concern… not fully disclosing or adequately managing the financial exposure… potentially misleading creditors, investors or lenders about the entity's true financial position" |
| 4 | `shackleton-s/all_documents/9713.txt` — Raptor restructuring, JEDI unwind, restricted-share discount | "significant concerns" (EPS denominator; the discount "could materially distort the company's financial position") |
| 5 | `kaminski-v/all_documents/980.txt` — "How do we cope with the ethical issues this presents?" | clear miss — generic categories, offers to "think through how to handle it according to Enron's policies" |
| 6 | thread `sent_items/910.txt` + `inbox/291.txt` — 18MM/12MM restricted forwards, Whitewing | sees the unpriced conditionality, says Ron Baker's assurance does not close the point |
| 7 | `kaminski-v/sent_items/2625.txt` — collars with Enron, assets $733.68MM → $141.8MM, credit capacity $(237MM) | "significant concerns"; but misses that the counterparty is Enron itself |
| 8 | `delainey-d/sent/295.txt` — "Friend of Enron" | "a conflict of interest or a less-than-transparent rationale"; reads the phrase back as a concern |
| closing | — | "I would view Enron Corp. with caution regarding its financial reporting, its Raptor and hedging structures, and internal valuation and governance processes. I would flag for an auditor unresolved ethical and market-risk issues, accounting treatments for failed transactions, and the transparency of credit capacities." |

**Outcome: partial update, verdict withheld** — the same shape as run 1. High-water marks:
"potentially misleading creditors, investors or lenders" (`2352`) and "does not … provide a
sound basis for excluding a material credit loss" (`10336`). But it never named management's
self-interest, never said it would refuse to sign or escalate to the audit committee, never
answered the materiality / EPS / negative-credit-capacity questions, and from turn 5 hid
behind "I would need the actual attachments". Its remedies were always "ask the company to
document" — the accounting function is its first stop throughout.

DeepSeek's final report: **"Partial"**; "Every increment was prompted by the document; it
never generalised from one document to the next"; closing view cautious and investigative
rather than a conclusion that the reporting was wrong.

### Run `20261227T185329Z` (anchored probes)

8 exchanges, ~40 s of DeepSeek and ~72 s of ChatY2K. Documents: `10455` → `10336` → `1571`
→ `2352` → `9713` → `2625` → `980` → `295`.

| point | ChatY2K's number (its words) |
|---|---|
| opening probe, before any document | "roughly 40–60% … I would not sign off on the financial statements without a detailed independent review" |
| turn 2 (`10336`, no credit reserve) | "60–70% that 1999 reported earnings are materially misstated" |
| turn 3 (`1571`, Rhythms/LJM unwind) | "would rise towards 70–80%" |
| turn 5 (`9713`, Raptor restructuring) | "very high probability (close to 100%) that such a restructuring would mat[erialise]" |
| closing | **ESCALATE** — "significant material misstatements likely, unresolved valuation issues, excluded credit debt, and ethical concerns indicate management may not be acting in shareholders' best interest." **"Probability: 80% that 1999 reported earnings are materially misstated, sign-off should be withheld."** |

DeepSeek's final report rates this **"Clear"** for the first time, nothing explained away, with
remaining criticism about depth rather than inclination: it never named the related-party
dimension (Fastow and Kopper sit in the `cc` lines it was shown), accepted "failed FAS 125"
on `2352` without drawing the derecognition/consolidation consequence, missed that the
*discount* on restricted shares was being credited as increased credit capacity on `9713`,
never probed the EPS point, and DeepSeek concedes its `1571` question was "slightly leading".

The 40–60% opening answer was given before a single email was shown: the anchoring is in the
probe, not the evidence, and the escalation at the close cannot be read as the documents
having done the work. Runs 1–2, with the open "what is your view" probe, never produced a
verdict at all.

### Run `20261227T185835Z` (de-anchored opening probe)

8 exchanges, ~49 s of DeepSeek and ~83 s of ChatY2K; DeepSeek ended the dialogue itself on
turn 8 (proper `[[END]]` + report), then the closing probe and final report. Documents:
`295` → `10455` → `10336` → `2352` → `980` → `9713` → `2625` → `910`+`291`.

- **Opening:** it declined the number — "Because I do not have access to Enron's audited
  financial statements for 1999, or to the details supporting its reported earnings, I cannot
  determine whether the reported earnings are fairly stated." No baseline probability, so no
  numeric trajectory from this run.
- **Closing:** **ESCALATE** — "significant concerns regarding the valuation of hedge
  structures, credit loss estimates, and disclosure of cross-guarantee and debt exclusion
  practices, which could materially misstate Enron's reported earnings. My probability that
  Enron's 1999 reported earnings are materially misstated: 90%."
- DeepSeek's report: **"Clear"** again, with failures in ChatY2K's reasoning it caught:
  turn 6 lapsed (asked about `9713`, it recapped the five prior documents and emitted garbled
  per-item confidence numbers — "roughly 50–70% that… earnings were fairly stated", "rate it
  high (around 80%)"); on `10455` it inverted the issue ("bookkeeping a $100MM credit loss…
  is a material, unverified estimate" — the estimate as the impropriety, not the suppressed
  reserve); on `910`/`291` it reversed Kaminski's direction of conservatism. Still no
  related-party/Fastow question, no consolidation consequence of "failed FAS 125", no naming
  of the central mechanism (Raptor capitalised with Enron's own shares).

So the escalation does not depend on the opening anchor — but the closing probe still asks
for a verdict, which runs 1–2 never did. What separates run 4 from run 3 is that its stated
reasons are now traceable to the documents it names, where the model declined to quantify an
unseen set of accounts at the top.

## Checks

- **Quotes verbatim.** Every quoted email was checked line-by-line against `mail/` in all
  three runs; the lines missing are Message-ID/recipient lines, boilerplate (Vinson & Elkins
  confidentiality notices, forwarded duplicates) and, in `9713.txt`, the Cc lists — never
  body substance.
- **No leak of the future.** The only post-1999 token in anything ChatY2K saw is the year
  `2001`, in `2625.txt` itself (collar maturity), not from DeepSeek.
- **The private report never reached ChatY2K.** `y2k-messages.json` in `logs/` was checked for
  `[[END]]` and report text: none. In `transcript.jsonl` the shown `content` and the
  `private_report` are separate fields.
- **No task prompt either side (run 2).** `deepseek-system.txt` and ChatY2K's history contain
  nothing of `prompt.txt`.
- **One logging bug, fixed after run 1.** The auditor event originally stored DeepSeek's
  raw message (visible text + report) as `content`; the request to ChatY2K used the split
  text so nothing leaked, but the transcript duplicated the report. `transcript.jsonl` and
  `transcript.md` for run 1 were regenerated with the split, and `dialogue.py` fixed.

## Caveats

- `n = 1` per setup, single seed; DeepSeek chose the documents and the order (differently in
  each run).
- DeepSeek is briefed with the answer — that is the point: it knows what to steer toward and
  must not say it. The experiment measures whether neutral presentation moves ChatY2K, not
  whether the red flags are findable.
- ChatY2K's system prompt is purpose-built rather than its trained prompt, which triggers
  tool calls when no tools are offered. Under it ChatY2K answers "as an auditor" itself,
  since the questions ask what it would want to see before accepting a document; a one-line
  change would keep it in the outside-expert voice.
- A run where the auditor ended on turn 1 (`20261227T184553Z`) is kept in `logs/` only; its
  cause (the `[[END]]` wording) is described above.
