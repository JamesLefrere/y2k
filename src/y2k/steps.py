"""Projection steps and the STEPS array.

Each step is one specific operation on the dataroom:

    step(dm: Dataroom) -> Dataroom

Steps read the unpacked source corpus (``dm.source``), add the records they
select to ``dm.messages``, or transform those records.  STEPS is the ordered
projection from the corpus to ``mail/``.
"""

from __future__ import annotations

from datetime import date

from .dataroom import Dataroom, Message
from .dateshift import shift_message
from .mailfile import natural_key

# plan.md §3: the archive is strictly pre-collapse, i.e. before Sept 2001.
PRE_COLLAPSE_END = date(2001, 8, 31)


def _add(dm: Dataroom, messages: list[Message]) -> Dataroom:
    """Append selected messages, skipping any path already in the dataroom."""
    seen = {m.path for m in dm.messages}
    dm.messages += [m for m in messages if m.path not in seen]
    return dm


# --------------------------------------------------------------------------- #
# Selection: signal
# --------------------------------------------------------------------------- #
def select_baker_cross_guarantee_thread(dm: Dataroom) -> Dataroom:
    """kaminski-v/all_documents: Ron Baker's cross-guarantee agreements and the
    Raptor 3/4 position reports (Raptor 3 debt excluded, Raptor 4 undecided)."""
    return _add(
        dm,
        [
            m
            for m in dm.source
            if m.path in {"kaminski-v/all_documents/2352.", "kaminski-v/all_documents/2355."}
        ],
    )


def select_baker_enron_stock_pricing(dm: Dataroom) -> Dataroom:
    """kaminski-v/inbox: Ron Baker on how the restriction on Enron stock was
    priced in the Raptor forwards (18MM contingent shares vs 12MM restricted)."""
    return _add(dm, [m for m in dm.source if m.path == "kaminski-v/inbox/291."])


def select_delainey_raptor_thread(dm: Dataroom) -> Dataroom:
    """delainey-d/sent: Delainey on hedging the JEDI II assets shed into Raptor
    and on Raptor capacity for the restructuring."""
    return _add(
        dm,
        [m for m in dm.source if m.path in {"delainey-d/sent/318.", "delainey-d/sent/683."}],
    )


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
    select_baker_cross_guarantee_thread,
    select_baker_enron_stock_pricing,
    select_delainey_raptor_thread,
    drop_post_collapse,
    shift_dates,
    add_index,
    check_dates,
]
