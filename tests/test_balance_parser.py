"""Tests for the Balance CSV parser, checked against the sample export.

Runs under pytest, or standalone with no dependencies:
    python tests/test_balance_parser.py
"""

from pathlib import Path

from flowsavvy.balance import (
    _fmt_break,
    import_date,
    parse_sessions,
    to_task,
)

SAMPLE = Path(__file__).resolve().parent / "fixtures" / "6-30-time-block.csv"


def test_sentinel_dropped_and_count():
    # 11 data rows minus the trailing clock-out sentinel.
    assert len(parse_sessions(SAMPLE)) == 10


def test_total_minutes_matches_balance():
    # Balance reported 10h 25m total = 625 minutes.
    assert sum(s.duration_minutes for s in parse_sessions(SAMPLE)) == 625


def test_import_date():
    assert import_date(parse_sessions(SAMPLE)) == "2026-06-30"


def test_title_kept_verbatim_and_tag_from_tags_column():
    sessions = parse_sessions(SAMPLE)
    validation = next(s for s in sessions if "validation" in s.title)
    assert validation.title == "wrapt -> what is validation?"
    assert validation.tag == "deep work"  # from Tags, not the empty Category


def test_to_task_untagged_no_break_has_no_notes():
    first = parse_sessions(SAMPLE)[0]  # 7:53 warm-up: no tag, no break
    t = to_task(first)
    assert t["startDateTime"] == "2026-06-30T07:53:00"
    assert t["endDateTime"] == "2026-06-30T08:25:00"
    assert t["timeZone"] == "Floating"
    assert t["isAutoScheduled"] is False  # fixed-time task, pinned to its span
    assert "notes" not in t


def test_to_task_notes_have_tag_and_break():
    second = parse_sessions(SAMPLE)[1]  # deep work, 16m break
    t = to_task(second)
    assert t["notes"] == "<p>tag: deep work</p><p>break: 16m</p>"


def test_fmt_break():
    assert _fmt_break(16) == "16m"
    assert _fmt_break(60) == "1h"
    assert _fmt_break(90) == "1h30m"


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print(f"ok  {fn.__name__}")
    print(f"\n{len(fns)} passed")
