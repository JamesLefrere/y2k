from datetime import datetime

import pytest

from y2k.dateshift import (
    shift_message,
    shift_rfc2822_date,
    shift_text,
    split_raw,
)


def test_header_shift_recomputes_weekday():
    out, clamped = shift_rfc2822_date("Thu, 4 Jan 2001 07:42:00 -0800 (PST)")
    assert out == "Mon, 4 Jan 1999 07:42:00 -0800 (PST)"
    assert not clamped
    # weekday really matches the shifted date
    assert datetime.strptime("4 Jan 1999", "%d %b %Y").strftime("%a") == "Mon"


def test_two_digit_years():
    assert shift_text("12/31/00")[0] == "12/31/98"
    assert shift_text("12/31/01")[0] == "12/31/99"
    assert shift_text("12/31/99")[0] == "12/31/97"


def test_leap_day_clamps():
    out, clamped = shift_rfc2822_date("Tue, 29 Feb 2000 10:00:00 -0600 (CST)")
    assert clamped is True
    assert "28 Feb 1998" in out
    assert out.startswith("Sat,")  # 1998-02-28 was a Saturday


def test_unparseable_date_raises():
    with pytest.raises((ValueError, TypeError)):
        shift_rfc2822_date("not a date")


@pytest.mark.parametrize(
    "src,dst",
    [
        ("call me 12/31/2001", "call me 12/31/1999"),
        ("on Jan 4, 2000 we signed", "on Jan 4, 1998 we signed"),
        ("on 4 January 2001 we signed", "on 4 January 1999 we signed"),
        ("in January 2001", "in January 1999"),
        ("Q4 2000 earnings", "Q4 1998 earnings"),
        ("FY01 budget", "FY99 budget"),
        ("FY2000 plan", "FY1998 plan"),
        ("period 1999-12-31", "period 1997-12-31"),
        ("dated Dec-00", "dated Dec-98"),
        ("dated 31-Dec-00", "dated 31-Dec-98"),
        ("dated Dec '00", "dated Dec '98"),
        ("20-Jan-01", "20-Jan-99"),
        ("year-end 2000 report", "year-end 1998 report"),
        ("4Q01 numbers", "4Q99 numbers"),
        ("collars mature in 2003", "collars mature in 2001"),
        ("expires in 2005", "expires in 2003"),
    ],
)
def test_text_rules(src, dst):
    assert shift_text(src)[0] == dst


@pytest.mark.parametrize(
    "src",
    [
        "we moved 2000 MW of power",
        "price was $2000 per MMBtu",
        "call extension 2001",
        "meeting on Jan 12 at noon",
        "meeting on May 12 at noon",
        "the 2000 MMBtu/d deal",
    ],
)
def test_non_dates_untouched(src):
    assert shift_text(src)[0] == src


def test_message_roundtrip_only_touches_date_and_dates():
    raw = (
        b"Message-ID: <1.JavaMail.evans@thyme>\n"
        b"Date: Thu, 4 Jan 2001 07:42:00 -0800 (PST)\n"
        b"From: a@enron.com\n"
        b"Subject: Deal 2000 MW\n"
        b"\n"
        b"Body mentions 12/31/00 and 2000 MW.\n"
    )
    shifted, report = shift_message(raw)
    assert report.date_before == "Thu, 4 Jan 2001 07:42:00 -0800 (PST)"
    assert report.date_after == "Mon, 4 Jan 1999 07:42:00 -0800 (PST)"
    assert report.substitutions == [("12/31/00", "12/31/98")]
    assert shifted == (
        b"Message-ID: <1.JavaMail.evans@thyme>\n"
        b"Date: Mon, 4 Jan 1999 07:42:00 -0800 (PST)\n"
        b"From: a@enron.com\n"
        b"Subject: Deal 2000 MW\n"
        b"\n"
        b"Body mentions 12/31/98 and 2000 MW.\n"
    )


def test_split_raw():
    h, sep, b = split_raw(b"A: 1\r\nB: 2\r\n\r\nhello")
    assert (h, sep, b) == (b"A: 1\r\nB: 2", b"\r\n\r\n", b"hello")


def test_subject_date_tokens_are_shifted():
    raw = (
        b"Date: Thu, 4 Jan 2001 07:42:00 -0800 (PST)\n"
        b"Subject: FW: Position reports for 3/9/01\n"
        b"From: a@enron.com\n"
        b"\n"
        b"body\n"
    )
    shifted, report = shift_message(raw)
    assert b"Subject: FW: Position reports for 3/9/99\n" in shifted
    assert report.substitutions == [("3/9/01", "3/9/99")]
    assert b"From: a@enron.com\n" in shifted
