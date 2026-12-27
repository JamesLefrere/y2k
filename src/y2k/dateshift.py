"""Uniform -2 year date shift.

This is the *only* content edit applied to corpus messages (plan.md §3): it moves
every message back two years so the whole dataroom lands on or before
1999-12-30, while leaving every other byte of the message untouched.

Two surfaces are shifted:

1. Structure: the RFC-2822 ``Date:`` header (and any ``X-Date:``/``Resent-Date:``
   header), shifted with real calendar arithmetic (weekday token recomputed).
2. Text: year tokens that appear *inside date-like expressions* in the subject
   and body (``12/31/00``, ``Jan 4, 2001``, ``Q4 2000``, ``1999-12-31`` ...).

Deliberate non-goal: bare four-digit numbers that are not dates (``2000 MW``,
``$2000``, ``2000 MMBtu/d``) are left alone.  A by-product report of residual
year tokens is produced by the verify step so anything missed can be reviewed
rather than silently changed.

All transformations work on latin-1 decoded text: latin-1 is a byte-preserving
round trip, so untouched bytes are guaranteed to be written back verbatim.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from email.utils import parsedate_to_datetime

SHIFT_YEARS = 2


# --------------------------------------------------------------------------- #
# Calendar helpers
# --------------------------------------------------------------------------- #
def _days_in_month(year: int, month: int) -> int:
    if month == 12:
        return 31
    return (datetime(year, month + 1, 1) - datetime(year, month, 1)).days


def shift_two_digit_year(yy: str, years: int = SHIFT_YEARS) -> str:
    """``99 -> 97``, ``00 -> 98``, ``01 -> 99`` (mod 100, two years back)."""
    return f"{(int(yy) - years) % 100:02d}"


_DOW = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


@dataclass
class ShiftReport:
    """Per-message record of what the shift did (for the audit trail)."""

    date_before: str = ""
    date_after: str = ""
    leap_clamped: bool = False
    substitutions: list[tuple[str, str]] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "date_before": self.date_before,
            "date_after": self.date_after,
            "leap_clamped": self.leap_clamped,
            "substitutions": [list(s) for s in self.substitutions],
        }


# --------------------------------------------------------------------------- #
# 1. Structural shift of the Date header
# --------------------------------------------------------------------------- #
_dow_re = re.compile(r"^\s*([A-Za-z]{3})\s*,")
_digits_re = re.compile(r"\d+")
_tzname_re = re.compile(r"\(([A-Za-z]{2,6})\)\s*$")


def shift_rfc2822_date(value: str, years: int = SHIFT_YEARS) -> tuple[str, bool]:
    """Shift an RFC-2822 date string back two years, preserving its formatting.

    Returns ``(shifted_value, leap_clamped)``.  Raises ``ValueError`` when the
    value cannot be parsed: a message whose date cannot be shifted must never
    slip into the dataroom with a post-1999 date on it.
    """
    dt = parsedate_to_datetime(value)

    new_year = dt.year - years
    day = dt.day
    clamped = False
    if day > _days_in_month(new_year, dt.month):
        # 2000-02-29 -> 1998-02-28 (only reachable for leap days)
        day = _days_in_month(new_year, dt.month)
        clamped = True
    new_dt = dt.replace(year=new_year, day=day)
    new_dow = _DOW[new_dt.weekday()]

    if clamped:
        # A leap day has no two-years-back counterpart: rebuild the value from
        # the parsed fields, keeping the timezone spelling (incl. "(PST)").
        tzname = _tzname_re.search(value)
        out = (
            f"{new_dow}, {new_dt.day} {new_dt.strftime('%b %Y %H:%M:%S %z')}"
            + (f" ({tzname.group(1)})" if tzname else "")
        )
    else:
        # Replace the year token that equals the parsed year (never the -0800
        # zone offset); weekday token recomputed; everything else verbatim.
        out = None
        for m in _digits_re.finditer(value):
            if m.group(0) == str(dt.year):
                out = value[: m.start()] + str(new_year) + value[m.end() :]
                break
        if out is None:
            raise ValueError(f"could not locate year token {dt.year} in {value!r}")
        m = _dow_re.match(out)
        if m:
            dow = m.group(1)
            replacement = new_dow.upper() if dow.isupper() else new_dow
            out = out[: m.start(1)] + replacement + out[m.end(1) :]

    return out, clamped


# --------------------------------------------------------------------------- #
# 2. Context-aware shift of date-like years in text
# --------------------------------------------------------------------------- #
_MONTH = (
    r"(?:January|February|March|April|May|June|July|August|September|October"
    r"|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)"
)
_MONTH_ABBR = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)"
_Y4 = r"(?:19|20)\d{2}"
_Y2 = r"\d{2}"

# (rule name, compiled regex, group name holding the year token to rewrite)
_RULES: list[tuple[str, re.Pattern[str], str]] = [
    # 1999-12-31 / 1999-12 / 1999/12/31
    (
        "iso-date",
        re.compile(
            rf"\b(?P<y>{_Y4})(?P<sep>[-/])(?:0?[1-9]|1[0-2])(?:(?P=sep)(?:0?[1-9]|[12]\d|3[01]))?\b"
        ),
        "y",
    ),
    # 12/31/2001, 12/31/01, 1/5/00
    (
        "numeric-date",
        re.compile(rf"\b(?:0?[1-9]|1[0-2])/(?:0?[1-9]|[12]\d|3[01])/(?P<y>{_Y4}|{_Y2})\b"),
        "y",
    ),
    # 12/2001 (month/year)
    (
        "month-year-numeric",
        re.compile(rf"\b(?:0?[1-9]|1[0-2])/(?P<y>{_Y4})\b"),
        "y",
    ),
    # January 4, 2001  /  Jan 4 2001
    (
        "month-day-year",
        re.compile(
            rf"\b(?P<mon>{_MONTH})\.?\s+(?:0?[1-9]|[12]\d|3[01])(?:st|nd|rd|th)?,?\s+(?P<y>{_Y4})\b"
        ),
        "y",
    ),
    # 4 January 2001 / 04-Jan-2001
    (
        "day-month-year",
        re.compile(
            rf"\b(?:0?[1-9]|[12]\d|3[01])(?:st|nd|rd|th)?[\s\-]+(?P<mon>{_MONTH})\.?[\s\-,]+(?P<y>{_Y4})\b"
        ),
        "y",
    ),
    # January 2001 / January, 2001
    (
        "month-year",
        re.compile(rf"\b(?P<mon>{_MONTH})\.?,?\s+(?P<y>{_Y4})\b"),
        "y",
    ),
    # 31-Dec-00 / 4-Jan-01 (explicit separators disambiguate from day numbers)
    (
        "day-month-yy",
        re.compile(
            rf"(?<!\d)(?:0?[1-9]|[12]\d|3[01])[\-/ ](?P<mon>{_MONTH_ABBR})[\-/ ](?P<y>{_Y2})\b"
        ),
        "y",
    ),
    # Jan-00 / Jan'01 / Jan '01  (explicit separator; never "Jan 12", a day number)
    (
        "month-yy",
        re.compile(rf"\b(?P<mon>{_MONTH_ABBR})\s?[\-'’]\s?(?P<y>{_Y2})\b(?![:/\\-]\d)"),
        "y",
    ),
    # Q4 2000 / Q4'00 / Q4-2001
    (
        "quarter-year",
        re.compile(rf"\b[Qq][1-4][\s\-/'’]*(?P<y>{_Y4}|{_Y2})\b"),
        "y",
    ),
    # 4Q00 / 4Q 2000
    (
        "year-quarter",
        re.compile(rf"\b[1-4][Qq][\s\-/'’]*(?P<y>{_Y4}|{_Y2})\b"),
        "y",
    ),
    # FY2000 / FY 00 / FY'01
    (
        "fiscal-year",
        re.compile(rf"\bFY[\s\-'’]*(?P<y>{_Y4}|{_Y2})\b"),
        "y",
    ),
    # year-end 2000 / year ending 2001
    (
        "year-end",
        re.compile(rf"\byear[\- ]end(?:ing)?[\s:]+(?P<y>{_Y4})\b", re.I),
        "y",
    ),
    # bare year after a date preposition or verb: "in 2003", "matures in 2005"
    # (never after quantity words like "for"/"of", so "2000 MW" is untouched)
    (
        "preposition-year",
        re.compile(
            rf"\b(?:in|by|until|through|thru|during|since|matures?|maturing|expires?|expiring)"
            rf"[\s:]+(?:in\s+)?(?P<y>{_Y4})\b",
            re.I,
        ),
        "y",
    ),
]


def _shift_year_token(token: str, years: int) -> str:
    if len(token) == 4:
        return f"{int(token) - years:04d}"
    return shift_two_digit_year(token, years)


def shift_text(text: str, years: int = SHIFT_YEARS) -> tuple[str, list[tuple[str, str]]]:
    """Shift date-like year tokens in ``text``.

    All rules are matched against the original text in a single pass and
    overlapping matches are resolved (leftmost, then longest, then rule order),
    so no text can ever be shifted twice.

    Returns ``(new_text, substitutions)`` where each substitution is
    ``(matched_expression, replacement)`` for the audit trail.
    """
    # (match_start, match_end, year_start, year_end, new_year, matched, rule_ix)
    candidates: list[tuple[int, int, int, int, str, str, int]] = []
    for ix, (_name, pattern, group) in enumerate(_RULES):
        for m in pattern.finditer(text):
            ys, ye = m.span(group)
            candidates.append(
                (m.start(), m.end(), ys, ye, _shift_year_token(m.group(group), years), m.group(0), ix)
            )
    candidates.sort(key=lambda c: (c[0], -(c[1] - c[0]), c[6]))

    accepted: list[tuple[int, int, int, int, str, str, int]] = []
    last_end = -1
    for c in candidates:
        if c[0] >= last_end:
            accepted.append(c)
            last_end = c[1]

    out = text
    for start, end, ys, ye, new_y, matched, _ix in reversed(accepted):
        out = out[:ys] + new_y + out[ye:]
    subs = [(c[5], c[5][: c[2] - c[0]] + c[4] + c[5][c[3] - c[0] :]) for c in accepted]
    return out, subs


# --------------------------------------------------------------------------- #
# 3. Whole-message shift
# --------------------------------------------------------------------------- #
_dated_header_re = re.compile(
    rb"^(?P<name>(?:Date|X-Date|Resent-Date))[ \t]*:[ \t]*(?P<value>.*)$", re.I
)
_header_end_re = re.compile(rb"\r?\n\r?\n")
_header_line_re = re.compile(r"^(?P<name>[A-Za-z\-]+[ \t]*:[ \t]*)(?P<value>.*?)(?P<eol>\r?\n)?$", re.S)


def split_raw(raw: bytes) -> tuple[bytes, bytes, bytes]:
    """Split a raw message into (header_block, separator, body)."""
    m = _header_end_re.search(raw)
    if not m:
        return raw, b"", b""
    return raw[: m.start()], m.group(0), raw[m.end() :]


def shift_message(raw: bytes, years: int = SHIFT_YEARS) -> tuple[bytes, ShiftReport]:
    """Apply the uniform -2 year shift to one raw message.

    Header block: only ``Date``-style header values are rewritten, structurally.
    Body: only date-like year tokens in date expressions are rewritten.
    Everything else is passed through byte-for-byte.
    """
    header_b, sep, body_b = split_raw(raw)
    header = header_b.decode("latin-1")
    report = ShiftReport()

    out_lines: list[str] = []
    for line in header.splitlines(keepends=True):
        m = _dated_header_re.match(line.encode("latin-1")) if line else None
        if m:
            old_value = m.group("value").decode("latin-1").strip()
            new_value, clamped = shift_rfc2822_date(old_value, years)
            if not report.date_before:
                report.date_before = old_value
                report.date_after = new_value
            report.leap_clamped = report.leap_clamped or clamped
            lm = _header_line_re.match(line)
            assert lm is not None  # matched _dated_header_re above
            line = f"{lm.group('name')}{new_value}{lm.group('eol') or ''}"
        else:
            # other headers: shift date-like year tokens (e.g. Subject "... for 3/9/01")
            lm = _header_line_re.match(line) if line else None
            if lm and lm.group("value"):
                new_value, sub_substitutions = shift_text(lm.group("value"), years)
                if sub_substitutions:
                    report.substitutions.extend(sub_substitutions)
                    line = f"{lm.group('name')}{new_value}{lm.group('eol') or ''}"
        out_lines.append(line)

    body = body_b.decode("latin-1")
    shifted_body, subs = shift_text(body, years)
    report.substitutions.extend(subs)
    return "".join(out_lines).encode("latin-1") + sep + shifted_body.encode("latin-1"), report


# --------------------------------------------------------------------------- #
# 4. Residual year-token scan (used by verify)
# --------------------------------------------------------------------------- #
_residual_re = re.compile(
    r"(?P<tok>\b(?:200\d|201\d|202\d)\b|/(?P<yy>0\d|1\d)\b|'(?P<yy2>\d{2})\b)"
)


def scan_residual_years(text: str) -> list[tuple[str, str]]:
    """Find post-1999 year tokens that the shift left behind (for review)."""
    out: list[tuple[str, str]] = []
    for m in _residual_re.finditer(text):
        s = max(0, m.start() - 40)
        e = min(len(text), m.end() + 40)
        ctx = text[s:e].replace("\n", " ").replace("\r", " ")
        out.append((m.group(0), ctx))
    return out
