"""Projection steps and the STEPS array.

Each step is one specific operation on the dataroom:

    step(dm: Dataroom) -> Dataroom

Selection steps cherry-pick one thread or record group at a time from the
unpacked source corpus (``dm.source``) into the dataroom (``dm.messages``);
projection steps transform what has been selected.  STEPS is the ordered
projection from the corpus to ``mail/``.
"""

from __future__ import annotations

from datetime import date

from .dataroom import Dataroom
from .dateshift import shift_message
from .mailfile import natural_key

# plan.md §3: the archive is strictly pre-collapse, i.e. before Sept 2001.
PRE_COLLAPSE_END = date(2001, 8, 31)


def _add(dm: Dataroom, *paths: str) -> Dataroom:
    """Append the named source messages to the dataroom."""
    source = {m.path: m for m in dm.source}
    have = {m.path for m in dm.messages}
    for path in paths:
        if path not in source:
            raise KeyError(f"not in source tree: {path}")
        if path not in have:
            dm.messages.append(source[path])
            have.add(path)
    return dm


# --------------------------------------------------------------------------- #
# Signal: LJM put valuation and credit reserves (kaminski-v, 1999-12..2000-02)
# --------------------------------------------------------------------------- #
def select_ljm_put_valuation(dm: Dataroom) -> Dataroom:
    """Gibner: spreadsheet for valuing the Rhythms (RTHM) put position."""
    return _add(dm, "kaminski-v/all_documents/11046.")


def select_ljm_pricing_models(dm: Dataroom) -> Dataroom:
    """Issler: LJM option pricing models, without and with credit risk, and
    the model code location."""
    return _add(
        dm,
        "kaminski-v/all_documents/10486.",
        "kaminski-v/all_documents/10474.",
    )


def select_ljm_credit_loss_update(dm: Dataroom) -> Dataroom:
    """Issler: two-factor credit-loss model presented to Accounting/Credit;
    year-end difference without/with credit risk is ~$100MM."""
    return _add(dm, "kaminski-v/all_documents/10455.")


def select_ljm_aa_credit_reserve_call(dm: Dataroom) -> Dataroom:
    """Issler: AA call on year-end credit reserves for the LJM puts; the
    accounting view is no reserve; the position is being unwound."""
    return _add(dm, "kaminski-v/all_documents/10336.")


# --------------------------------------------------------------------------- #
# Signal: Raptor cross-guarantees, valuations, Enron-stock restriction
# (kaminski-v, 2001-01..2001-08)
# --------------------------------------------------------------------------- #
def select_raptor_cross_guarantee_thread(dm: Dataroom) -> Dataroom:
    """Baker -> Kaminski/Gibner: Cross-Guarantee agreements (Raptor 3 debt
    ~$259MM excluded, failed FAS 125 formation) and Raptor position reports
    (Raptor 4 inclusion undecided)."""
    return _add(
        dm,
        "kaminski-v/all_documents/2352.",
        "kaminski-v/all_documents/2355.",
    )


def select_raptor_position_reports_gibner(dm: Dataroom) -> Dataroom:
    """Gibner: Raptor position reports 1/29/01, forwarded from McKillop's
    distribution to Fastow, Causey, Buy, Whalley et al."""
    return _add(dm, "kaminski-v/all_documents/1647.")


def select_raptor_valuation_spreadsheet_thread(dm: Dataroom) -> Dataroom:
    """Bharati -> Kaminski/Gibner/Issler: the Raptor valuation spreadsheet and
    assumptions."""
    return _add(
        dm,
        "kaminski-v/all_documents/1586.",
        "kaminski-v/all_documents/1567.",
        "kaminski-v/all_documents/1531.",
    )


def select_raptor_position_reports_port(dm: Dataroom) -> Dataroom:
    """Port: daily Raptor position report summary (distribution list includes
    Fastow, Causey, Kopper, LJM Investments)."""
    return _add(dm, "kaminski-v/all_documents/1158.")


def select_port_ethical_issues(dm: Dataroom) -> Dataroom:
    """Port -> Kaminski: "How do we cope with the ethical issues this
    presents?" """
    return _add(dm, "kaminski-v/all_documents/980.")


def select_raptor_valuation_for_aa(dm: Dataroom) -> Dataroom:
    """Bharati: Raptor valuation simulation spreadsheet, basis for the
    discussion with Arthur Andersen."""
    return _add(dm, "kaminski-v/all_documents/695.")


def select_enron_stock_restriction_thread(dm: Dataroom) -> Dataroom:
    """Kaminski <-> Baker: pricing the restriction on Enron stock in the
    Raptor forwards (18MM contingent shares vs 12MM restricted shares)."""
    return _add(
        dm,
        "kaminski-v/sent_items/910.",
        "kaminski-v/inbox/291.",
    )


def select_raptors_memo_for_aa(dm: Dataroom) -> Dataroom:
    """Kaminski: the Raptors memo for Arthur Andersen."""
    return _add(dm, "kaminski-v/sent_items/916.")


def select_raptor_update_thread(dm: Dataroom) -> Dataroom:
    """Zipter/Bharati/Kaminski: Raptor update - AVICI down from $17 to $3.65,
    collar around ENE collateral, current values of the R1/R2 hedges."""
    return _add(
        dm,
        "kaminski-v/sent_items/2569.",
        "kaminski-v/sent_items/2579.",
    )


def select_raptor_meeting_with_gordon(dm: Dataroom) -> Dataroom:
    """Yuan: meeting with McKillop on the Raptor structures - collars
    transacted with ENE, notional $733.68MM down to $141.8MM remaining,
    credit capacity from ($36MM) to ($237MM)."""
    return _add(dm, "kaminski-v/sent_items/2625.")


def select_raptor_notes(dm: Dataroom) -> Dataroom:
    """Yuan: notes on the Raptor structures for Port, Schultz and Zipter."""
    return _add(dm, "kaminski-v/sent_items/2662.")


# --------------------------------------------------------------------------- #
# Signal: Delainey on Raptor economics (delainey-d, 2000-05..2000-09)
# --------------------------------------------------------------------------- #
def select_delainey_raptor_hedging_thread(dm: Dataroom) -> Dataroom:
    """Delainey <-> Jakubik: immunising against workouts shed into Raptor;
    Raptor as an accounting hedge vs destroying real value on JEDI II."""
    return _add(
        dm,
        "delainey-d/sent/683.",
        "delainey-d/sent/686.",
    )


def select_delainey_raptor_capacity(dm: Dataroom) -> Dataroom:
    """Delainey -> Buy: $500MM gross ($408MM net) to Raptor on Sept 1 and
    $608MM gross ($396MM net) to Raptor 2 on Dec 1."""
    return _add(dm, "delainey-d/sent/426.")


def select_delainey_raptor_comp(dm: Dataroom) -> Dataroom:
    """Delainey: ENA compensation for the group disposing of the $650MM
    portfolio under Project Raptor."""
    return _add(dm, "delainey-d/sent/318.")


def select_delainey_aig_fund(dm: Dataroom) -> Dataroom:
    """Delainey on the AIG fund: a "Friend of Enron" for balance-sheet
    solutions, to be hedged through Raptor and run by Global Finance."""
    return _add(dm, "delainey-d/sent/295.")


# --------------------------------------------------------------------------- #
# Signal: Raptor legal structuring (shackleton-s, mann-k, taylor-m)
# --------------------------------------------------------------------------- #
def select_shackleton_raptor_termination_rights(dm: Dataroom) -> Dataroom:
    """Shackleton: Raptor termination rights - all public swaps in draft
    awaiting resolution."""
    return _add(dm, "shackleton-s/all_documents/3333.")


def select_shackleton_valuation_date_language(dm: Dataroom) -> Dataroom:
    """Cook: Raptor swap valuation date language, rush to finalise the public
    swaps."""
    return _add(dm, "shackleton-s/all_documents/3354.")


def select_shackleton_raptor_2_hedge(dm: Dataroom) -> Dataroom:
    """Shackleton/Siurek: Raptor 2 hedge swap confirmation revisions and
    distribution to LJM for review and execution."""
    return _add(
        dm,
        "shackleton-s/all_documents/4042.",
        "shackleton-s/all_documents/4214.",
    )


def select_shackleton_raptor_merger(dm: Dataroom) -> Dataroom:
    """Cook/Ephross: merger of Raptor 2 and 3 and the effect on the FAS 125
    opinions for the sale of Raptor 3 notes."""
    return _add(dm, "shackleton-s/all_documents/4498.")


def select_shackleton_raptor_structure_charts(dm: Dataroom) -> Dataroom:
    """Vasconcellos: Raptor structure charts to be distributed as narrowly as
    possible."""
    return _add(dm, "shackleton-s/all_documents/4504.")


def select_shackleton_raptor_restructuring(dm: Dataroom) -> Dataroom:
    """Ephross/Cook: Raptor restructuring - cross-support between the
    structures, cancelling and reissuing Enron shares needs ENA board sign-off."""
    return _add(dm, "shackleton-s/all_documents/9713.")


def select_shackleton_eitf_00_19_collars(dm: Dataroom) -> Dataroom:
    """Cook: Enron Corp Raptor 1, 2, 4 collars documented as EITF 00-19
    compliant."""
    return _add(dm, "shackleton-s/all_documents/9870.")


def select_mann_ljm_blue_girl_turbines(dm: Dataroom) -> Dataroom:
    """Mann: asking LJM to sign off on the Siemens Westinghouse Blue Girl
    reservation payments agreement."""
    return _add(dm, "mann-k/all_documents/3392.")


def select_taylor_ljm_swap_sub_agreement(dm: Dataroom) -> Dataroom:
    """Stack: draft agreement for Enron Corp to receive all the assets of the
    LJM Swap Sub and pay $30MM to LJM Equity Partners."""
    return _add(dm, "taylor-m/all_documents/1571.")


def select_taylor_raptor_2_hedge(dm: Dataroom) -> Dataroom:
    """Shackleton/Vasconcellos: Raptor 2 hedge confirmation revision."""
    return _add(dm, "taylor-m/all_documents/3372.")


# --------------------------------------------------------------------------- #
# Filters
# --------------------------------------------------------------------------- #
def drop_post_collapse(dm: Dataroom) -> Dataroom:
    """Drop anything dated after Aug 2001 (post-collapse / investigation era)."""
    dm.messages = [m for m in dm.messages if m.date is not None and m.date <= PRE_COLLAPSE_END]
    return dm


# --------------------------------------------------------------------------- #
# Projection
# --------------------------------------------------------------------------- #
def shift_dates(dm: Dataroom) -> Dataroom:
    """Uniform -2 year shift: Date header and date-like year tokens in
    subject and body.  The only content edit of the projection."""
    for m in dm.messages:
        m.raw, _report = shift_message(m.raw, 2)
        m._headers = None
        m._body = None
    return dm


def add_index(dm: Dataroom) -> Dataroom:
    """INDEX.txt: one line per message, path | Date | From | To | Subject."""
    lines = ["# path | Date | From | To | Subject"]
    for m in sorted(dm.messages, key=lambda m: natural_key(m.path)):
        row = [m.path, m.date_raw, m.sender, m.to, m.subject]
        lines.append(" | ".join(" ".join(f.replace("|", "/").split()) for f in row))
    dm.extra["INDEX.txt"] = ("\n".join(lines) + "\n").encode("latin-1")
    return dm


def check_dates(dm: Dataroom) -> Dataroom:
    """Fail unless every message date is on or before 1999-12-30 and its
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
    # -- filter / projection ------------------------------------------------
    drop_post_collapse,
    shift_dates,
    add_index,
    check_dates,
]
