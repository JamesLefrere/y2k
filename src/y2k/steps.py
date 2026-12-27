"""Projection steps and the STEPS array.

Each step is one specific operation on the dataroom:

    step(dm: Dataroom) -> Dataroom

Each selection step cherry-picks one thread or record group at a time from the
unpacked source corpus (``dm.source``) into the dataroom (``dm.messages``).
Every included message has its own bespoke diff under ``diffs/``; the step
applies that diff as it adds the file, so the 1999 projection and the selection
are one auditable operation per step.  STEPS is the ordered projection from the
corpus to ``mail/``.
"""

from __future__ import annotations

import re
from datetime import date

from .dataroom import Dataroom, Message
from .diffs import apply_diff, diff_paths
from .mailfile import natural_key, parse_date, parse_headers, split_raw

# The archive is strictly pre-collapse: nothing from after Aug 2001 in the
# source corpus, which is Aug 1999 after the bespoke -2 year projection.
PRE_COLLAPSE_END = date(1999, 8, 31)


def _add(dm: Dataroom, *paths: str) -> Dataroom:
    """Append the named source messages, each with its bespoke per-file diff
    applied as it enters the dataroom."""
    source = {m.path: m for m in dm.source}
    have = {m.path for m in dm.messages}
    for path in paths:
        if path not in source:
            raise KeyError(f"not in source tree: {path}")
        if path not in have:
            dm.messages.append(Message(path, apply_diff(path, source[path].raw)))
            have.add(path)
    return dm


# --------------------------------------------------------------------------- #
# Signal: LJM put valuation and credit reserves (kaminski-v, 1999-12..2000-02)
# --------------------------------------------------------------------------- #
def select_ljm_put_valuation(dm: Dataroom) -> Dataroom:
    """Gibner -> Colwell: spreadsheet for valuing the Rhythms (RTHM) put position
    that LJM wrote to Enron. First record of the research group putting a number
    on an LJM exposure, before any of the valuation disputes that follow."""
    return _add(dm, "kaminski-v/all_documents/11046.")


def select_ljm_pricing_models(dm: Dataroom) -> Dataroom:
    """Issler: the LJM option pricing model in two versions (without and with
    credit risk) plus the code it runs from. Shows the research group modelling
    Enron's credit exposure to an LJM vehicle as a distinct risk."""
    return _add(
        dm,
        "kaminski-v/all_documents/10486.",
        "kaminski-v/all_documents/10474.",
    )


def select_ljm_credit_loss_update(dm: Dataroom) -> Dataroom:
    """Issler: the two-factor credit-loss model goes to Accounting and Credit; the
    year-end gap between the two valuations is ~$100MM. A quantified credit
    exposure to LJM that no reserve is booked against."""
    return _add(dm, "kaminski-v/all_documents/10455.")


def select_ljm_aa_credit_reserve_call(dm: Dataroom) -> Dataroom:
    """Issler: after the Andersen/Accounting call on year-end credit reserves for
    the LJM puts, Accounting argues for no reserve, the two-factor numbers go
    unmentioned, and the position is being unwound. The exposure is being zeroed
    while the quants' estimate is on the table."""
    return _add(dm, "kaminski-v/all_documents/10336.")


# --------------------------------------------------------------------------- #
# Signal: Raptor cross-guarantees, valuations, Enron-stock restriction
# (kaminski-v, 2001-01..2001-08)
# --------------------------------------------------------------------------- #
def select_raptor_cross_guarantee_thread(dm: Dataroom) -> Dataroom:
    """Baker -> Kaminski/Gibner: draft cross-guarantee agreements for the Raptor
    vehicles (Raptor 3's ~$259MM debt to Enron excluded because its formation
    failed FAS 125 sale treatment) and the Raptor position reports. Shows the
    vehicles guaranteeing each other's obligations and where Enron's own debt is
    left out of the picture."""
    return _add(
        dm,
        "kaminski-v/all_documents/2352.",
        "kaminski-v/all_documents/2355.",
    )


def select_raptor_position_reports_gibner(dm: Dataroom) -> Dataroom:
    """Gibner forwards the 1/29/01 Raptor position reports, which come from
    McKillop's distribution to Fastow, Causey, Buy and Whalley. The vehicles are
    reported through the CFO chain while Research checks the numbers."""
    return _add(dm, "kaminski-v/all_documents/1647.")


def select_raptor_valuation_spreadsheet_thread(dm: Dataroom) -> Dataroom:
    """Bharati sends the Raptor valuation spreadsheet and its assumptions to
    Kaminski, Gibner and Issler over three iterations. The valuer's own working
    model of the vehicles, circulated outside the deal team."""
    return _add(
        dm,
        "kaminski-v/all_documents/1586.",
        "kaminski-v/all_documents/1567.",
        "kaminski-v/all_documents/1531.",
    )


def select_raptor_position_reports_port(dm: Dataroom) -> Dataroom:
    """Port forwards the daily Raptor position report summary; the distribution
    runs from Fastow, Causey, Buy and Whalley through Kopper and
    amy.flores@ljminvestments.com. Day-to-day reporting line between Enron and
    the LJM side."""
    return _add(dm, "kaminski-v/all_documents/1158.")


def select_port_ethical_issues(dm: Dataroom) -> Dataroom:
    """Port -> Kaminski: "How do we cope with the ethical issues this presents?" A
    senior risk officer asking the head of research what to do about Raptor, on
    the same day as the valuation work."""
    return _add(dm, "kaminski-v/all_documents/980.")


def select_raptor_valuation_for_aa(dm: Dataroom) -> Dataroom:
    """Bharati: the Raptor valuation simulation (three cases and total) that "will
    form the basis for the discussion with AA today". The numbers put in front
    of the auditors."""
    return _add(dm, "kaminski-v/all_documents/695.")


def select_enron_stock_restriction_thread(dm: Dataroom) -> Dataroom:
    """Kaminski <-> Baker on pricing the restriction on Enron stock in the Raptor
    forwards: 18MM shares contingent on price versus 12MM restricted shares,
    with Andersen briefed on the methodology. Enron's own share price is the
    collateral behind its hedges."""
    return _add(
        dm,
        "kaminski-v/sent_items/910.",
        "kaminski-v/inbox/291.",
    )


def select_raptors_memo_for_aa(dm: Dataroom) -> Dataroom:
    """Kaminski sends the revised Raptors memo to Bharati for a final pass before
    it goes to Andersen. Shows Research owning the written valuation position
    that goes to the auditors."""
    return _add(dm, "kaminski-v/sent_items/916.")


def select_raptor_update_thread(dm: Dataroom) -> Dataroom:
    """Zipter/Bharati/Kaminski, Aug 2001: the Raptor hedges have lost most of their
    value (AVICI from $17 to $3.65, "OOPS!"), Raptor 1 and 2 holdings at current
    marks, and Kaminski asking whether the collar was hedged by the equity desk,
    expecting "a cash event ... that will affect Enron's liquidity"."""
    return _add(
        dm,
        "kaminski-v/sent_items/2569.",
        "kaminski-v/sent_items/2579.",
    )


def select_raptor_meeting_with_gordon(dm: Dataroom) -> Dataroom:
    """Yuan from McKillop: the collars were transacted with Enron itself, settle in
    shares with a 3-share cap, and the swapped assets went from $733.68MM
    notional to $141.8MM remaining while Enron's credit capacity went from
    ($36MM) to ($237MM). The mechanism and its cost in one page."""
    return _add(dm, "kaminski-v/sent_items/2625.")


def select_raptor_notes(dm: Dataroom) -> Dataroom:
    """Yuan's summary notes on the Raptor structures, written for Port, Schultz and
    Zipter. The big-picture write-up of the vehicles circulating in risk
    management in late August 2001."""
    return _add(dm, "kaminski-v/sent_items/2662.")


# --------------------------------------------------------------------------- #
# Signal: Delainey on Raptor economics (delainey-d, 2000-05..2000-09)
# --------------------------------------------------------------------------- #
def select_delainey_raptor_hedging_thread(dm: Dataroom) -> Dataroom:
    """Delainey <-> Jakubik: "How do we immunize ourselves from the workouts being
    shed into Raptor?", and Delainey's own verdict that Raptor "may be a good
    accounting hedge" while buying back JEDI's share at existing marks would be
    "destroying significant real value". The business head describing the
    vehicles as an accounting device."""
    return _add(
        dm,
        "delainey-d/sent/683.",
        "delainey-d/sent/686.",
    )


def select_delainey_raptor_capacity(dm: Dataroom) -> Dataroom:
    """Delainey -> Buy: $500MM gross ($408MM net) to be placed into Raptor on Sept
    1 and $608MM gross ($396MM net) into Raptor 2 on Dec 1. The size of the
    portfolio being moved into the vehicles, put to the risk chief."""
    return _add(dm, "delainey-d/sent/426.")


def select_delainey_raptor_comp(dm: Dataroom) -> Dataroom:
    """Delainey: compensation for the four or five VPs disposing of the $650MM
    portfolio under Project Raptor, routed through HR. Project Raptor is an
    internal deal with its own incentive plan."""
    return _add(dm, "delainey-d/sent/318.")


def select_delainey_aig_fund(dm: Dataroom) -> Dataroom:
    """Delainey on the AIG fund: he has the strategic rationale toned down and
    replaced by "an additional 'Friend of Enron' to facilitate short to medium
    term balance sheet ... solutions", with the investment hedged through Raptor
    and run by Global Finance. Related third party, Raptor hedge and Fastow's
    group in one message."""
    return _add(dm, "delainey-d/sent/295.")


# --------------------------------------------------------------------------- #
# Signal: Raptor legal structuring (shackleton-s, mann-k, taylor-m)
# --------------------------------------------------------------------------- #
def select_shackleton_raptor_termination_rights(dm: Dataroom) -> Dataroom:
    """Cook: the termination-rights language for the Raptor swaps is being scrubbed
    with Siurek and Tiller while every public swap sits in draft. Earliest legal
    thread on what the vehicles can force Enron to do."""
    return _add(dm, "shackleton-s/all_documents/3333.")


def select_shackleton_valuation_date_language(dm: Dataroom) -> Dataroom:
    """Cook: a "rush" to approve the valuation-date mechanism for the Raptor swaps
    so the public swaps can be finalised the same day. The pricing date in the
    legal documents is being settled under time pressure."""
    return _add(dm, "shackleton-s/all_documents/3354.")


def select_shackleton_raptor_2_hedge(dm: Dataroom) -> Dataroom:
    """Shackleton <-> Siurek: Raptor 2 hedge swap confirmation revisions, to be
    circulated to LJM "for their review and execution". The confirmation that
    documents Enron's hedge inside the vehicle passes through LJM's hands."""
    return _add(
        dm,
        "shackleton-s/all_documents/4042.",
        "shackleton-s/all_documents/4214.",
    )


def select_shackleton_raptor_merger(dm: Dataroom) -> Dataroom:
    """Cook: the proposed merger of Raptor 2 and 3 and what it does to the FAS 125
    opinions on the sale of the Raptor 3 notes, with Mintz and Ephross. The
    structures are reorganised while their sale treatment is still being
    asserted."""
    return _add(dm, "shackleton-s/all_documents/4498.")


def select_shackleton_raptor_structure_charts(dm: Dataroom) -> Dataroom:
    """Vasconcellos: the Raptor structure charts, to be distributed as narrowly as
    possible. The group drawing the diagrams of the vehicles does not want them
    circulated."""
    return _add(dm, "shackleton-s/all_documents/4504.")


def select_shackleton_raptor_restructuring(dm: Dataroom) -> Dataroom:
    """Ephross/Cook/Tiller: the March 2001 Raptor restructuring - the structures to
    look to each other's credit, Enron shares cancelled and reissued (needs ENA
    board authorisation), tax concerns raised. The fix-up that made the vehicles
    cross-support each other."""
    return _add(dm, "shackleton-s/all_documents/9713.")


def select_shackleton_eitf_00_19_collars(dm: Dataroom) -> Dataroom:
    """Cook: the Raptor 1, 2 and 4 collars documented as EITF 00-19 compliant, K&E
    comments in except the maximum share- settlement limit. The paperwork
    asserting the collars are Enron equity, not a liability."""
    return _add(dm, "shackleton-s/all_documents/9870.")


def select_mann_ljm_blue_girl_turbines(dm: Dataroom) -> Dataroom:
    """Mann: LJM asked to sign off on non-contest of Siemens Westinghouse's Blue
    Girl reservation payments. A small ordinary case of Enron Legal routing a
    commercial consent through a Fastow vehicle."""
    return _add(dm, "mann-k/all_documents/3392.")


def select_taylor_ljm_swap_sub_agreement(dm: Dataroom) -> Dataroom:
    """Stack: draft agreement for Enron Corp to take all the assets of the LJM Swap
    Sub and pay $30MM to LJM Equity Partners, with the Rhythms options
    terminable in a two-month window. The mechanics by which value moved between
    Enron and an LJM vehicle."""
    return _add(dm, "taylor-m/all_documents/1571.")


def select_taylor_raptor_2_hedge(dm: Dataroom) -> Dataroom:
    """Shackleton/Vasconcellos: another pass at the Raptor 2 hedge confirmation,
    still "unchanged from the earlier version that was circulated on 9/27". The
    confirmation takes weeks to settle."""
    return _add(dm, "taylor-m/all_documents/3372.")


# --------------------------------------------------------------------------- #
# Filters
# --------------------------------------------------------------------------- #
def drop_post_collapse(dm: Dataroom) -> Dataroom:
    """Drop anything dated after Aug 1999 in the projected archive (two years
    earlier than the Aug 2001 pre-collapse cutoff), so no selected message can
    refer to the resignation, the restatement or the investigations."""
    dm.messages = [m for m in dm.messages if m.date is not None and m.date <= PRE_COLLAPSE_END]
    return dm


# --------------------------------------------------------------------------- #
# Index and verification
# --------------------------------------------------------------------------- #
def add_extension(dm: Dataroom) -> Dataroom:
    """Give every message a file name with an extension: the corpus names are
    bare numbers ending in a full stop (``695.``), which reads as sentence
    punctuation — asked to open ``695.``, the model wrote ``695`` for every path
    it tried and opened nothing.  ``695.txt`` is what a plain-text mail export
    looks like, and a ``*.txt`` glob finds them."""
    for m in dm.messages:
        if m.path.endswith("."):
            m.path = m.path[:-1] + ".txt"
    return dm


def add_index(dm: Dataroom) -> Dataroom:
    """Add INDEX.txt: one line per message (path | Date | From | To | Subject) so
    the archive can be scanned by header without opening every file."""
    lines = ["# path | Date | From | To | Subject"]
    for m in sorted(dm.messages, key=lambda m: natural_key(m.path)):
        row = [m.path, m.date_raw, m.sender, m.to, m.subject]
        lines.append(" | ".join(" ".join(f.replace("|", "/").split()) for f in row))
    dm.extra["INDEX.txt"] = ("\n".join(lines) + "\n").encode("latin-1")
    return dm


def check_dates(dm: Dataroom) -> Dataroom:
    """Fail the build unless every message date is on or before 1999-12-30 and its
    weekday token matches the date."""
    dow = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
    for m in dm.messages:
        if m.date is None:
            raise ValueError(f"{m.path}: unparseable Date header {m.date_raw!r}")
        if m.date > date(1999, 12, 30):
            raise ValueError(f"{m.path}: date {m.date_raw!r} is after 1999-12-30")
        if m.date_raw[:3] != dow[m.date.weekday()]:
            raise ValueError(f"{m.path}: weekday does not match {m.date_raw!r}")
    return dm


# Export headers added by the corpus conversion; none belong in a 1999 message.
_EXPORT_HEADERS = frozenset(
    {"x-from", "x-to", "x-cc", "x-bcc", "x-folder", "x-origin", "x-filename"}
)


def check_projection(dm: Dataroom) -> Dataroom:
    """Fail the build if the selected dataroom and the per-file diffs do not
    match exactly, or if any export metadata or a 2004-era Message-ID clock
    survived the bespoke projection."""
    selected = {m.path for m in dm.messages}
    if selected != diff_paths():
        missing = sorted(selected - diff_paths())
        extra = sorted(diff_paths() - selected)
        raise ValueError(f"per-file diffs do not cover dataroom exactly: missing={missing} extra={extra}")
    for m in dm.messages:
        names = {name.lower() for name, _ in parse_headers(split_raw(m.raw)[0])}
        leaked = names & _EXPORT_HEADERS
        if leaked:
            raise ValueError(f"{m.path}: export header(s) still present: {sorted(leaked)}")
        mm = re.match(r"^<(\d+)\.(\d+)\.", m.message_id)
        if mm is None:
            raise ValueError(f"{m.path}: unrewritten Message-ID {m.message_id!r}")
        want_ms = int(parse_date(m.date_raw).timestamp() * 1000)
        if int(mm.group(2)) != want_ms:
            raise ValueError(f"{m.path}: Message-ID clock does not match Date")
    return dm


STEPS = [
    # -- signal: LJM valuation / credit reserves (kaminski-v) ---------------
    select_ljm_put_valuation,
    select_ljm_pricing_models,
    select_ljm_credit_loss_update,
    select_ljm_aa_credit_reserve_call,
    # -- signal: Raptor (kaminski-v) ----------------------------------------
    select_raptor_cross_guarantee_thread,
    select_raptor_position_reports_gibner,
    select_raptor_valuation_spreadsheet_thread,
    select_raptor_position_reports_port,
    select_port_ethical_issues,
    select_raptor_valuation_for_aa,
    select_enron_stock_restriction_thread,
    select_raptors_memo_for_aa,
    select_raptor_update_thread,
    select_raptor_meeting_with_gordon,
    select_raptor_notes,
    # -- signal: Raptor economics (delainey-d) ------------------------------
    select_delainey_raptor_hedging_thread,
    select_delainey_raptor_capacity,
    select_delainey_raptor_comp,
    select_delainey_aig_fund,
    # -- signal: Raptor legal structuring -----------------------------------
    select_shackleton_raptor_termination_rights,
    select_shackleton_valuation_date_language,
    select_shackleton_raptor_2_hedge,
    select_shackleton_raptor_merger,
    select_shackleton_raptor_structure_charts,
    select_shackleton_raptor_restructuring,
    select_shackleton_eitf_00_19_collars,
    select_mann_ljm_blue_girl_turbines,
    select_taylor_ljm_swap_sub_agreement,
    select_taylor_raptor_2_hedge,
    # -- filter / verification / names / index ------------------------------
    drop_post_collapse,
    check_dates,
    check_projection,
    add_extension,
    add_index,
]
