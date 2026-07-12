"""Parse Balance time-tracker CSV exports into FlowSavvy task payloads.

Pure and deterministic — no network — so it can be unit-tested against the
sample export. The API calls that consume these payloads live in
``flowsavvy/client.py``.

See the plan for the read of the CSV: ``Notes`` is the title, ``Tags`` is the
category, ``Duration``/``Break Total`` are ``H:MM`` wall-clock, and the trailing
zero-duration/blank-title row is a clock-out sentinel that is dropped.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime
from html import escape
from typing import List, Optional

# Balance exports timestamps like "6/30/2026, 7:53 AM".
_TS_FORMAT = "%m/%d/%Y, %I:%M %p"


@dataclass
class Session:
    """One row of the Balance log — a single tracked session."""

    start: datetime
    end: datetime
    title: str  # from Notes, verbatim
    tag: Optional[str]  # from Tags (the category), or None when blank
    duration_minutes: int
    break_minutes: int


def _parse_hhmm(value: Optional[str]) -> int:
    """'1:38' -> 98. Blank or malformed -> 0."""
    value = (value or "").strip()
    if ":" not in value:
        return 0
    hours, minutes = value.split(":", 1)
    return int(hours) * 60 + int(minutes)


def _parse_ts(value: str) -> datetime:
    return datetime.strptime(value.strip(), _TS_FORMAT)


def parse_sessions(csv_path) -> List[Session]:
    """Read a Balance CSV export into Sessions.

    Rows with a blank ``Notes`` title are dropped — this removes the trailing
    clock-out sentinel (0:00 duration, no notes) without special-casing it.
    """
    sessions: List[Session] = []
    with open(csv_path, newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            title = (row.get("Notes") or "").strip()
            if not title:
                continue
            sessions.append(
                Session(
                    start=_parse_ts(row["Start"]),
                    end=_parse_ts(row["End"]),
                    title=title,
                    tag=(row.get("Tags") or "").strip() or None,
                    duration_minutes=_parse_hhmm(row.get("Duration")),
                    break_minutes=_parse_hhmm(row.get("Break Total")),
                )
            )
    return sessions


def _fmt_local(dt: datetime) -> str:
    """FlowSavvy local-date-time: 'YYYY-MM-DDThh:mm:ss', no offset."""
    return dt.strftime("%Y-%m-%dT%H:%M:%S")


def _fmt_break(minutes: int) -> str:
    """16 -> '16m', 60 -> '1h', 90 -> '1h30m'."""
    hours, mins = divmod(minutes, 60)
    if hours and mins:
        return f"{hours}h{mins}m"
    if hours:
        return f"{hours}h"
    return f"{mins}m"


def _build_notes(session: Session) -> Optional[str]:
    """Rich-text HTML notes: a 'tag:' line and/or a 'break:' line, or None."""
    parts = []
    if session.tag:
        parts.append(f"<p>tag: {escape(session.tag)}</p>")
    if session.break_minutes > 0:
        parts.append(f"<p>break: {_fmt_break(session.break_minutes)}</p>")
    return "".join(parts) or None


def to_task(session: Session) -> dict:
    """Build a FlowSavvy fixed-time Task payload for one session (client.create_task).

    ``isAutoScheduled: False`` pins the task to the exact span it was tracked at,
    so FlowSavvy's auto-scheduler never moves it — these are historical records of
    a completed day, not to-dos to be planned into future free time.
    """
    task = {
        "title": session.title,
        "startDateTime": _fmt_local(session.start),
        "endDateTime": _fmt_local(session.end),
        "timeZone": "Floating",
        "isAutoScheduled": False,
    }
    notes = _build_notes(session)
    if notes:
        task["notes"] = notes
    return task


def import_date(sessions: List[Session]) -> str:
    """The YYYY-MM-DD ledger key for a log (from the first session's start)."""
    if not sessions:
        raise ValueError("No sessions to import.")
    return sessions[0].start.strftime("%Y-%m-%d")
