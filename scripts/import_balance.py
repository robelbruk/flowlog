"""Import a Balance CSV export into FlowSavvy as tasks.

Daily workflow:
    1. Export your Balance log as CSV and drop it into ./inbox/
    2. Run:  python -m scripts.import_balance

Each tracked session becomes a fixed-time task (pinned to its tracked span, so
the auto-scheduler leaves it alone). Re-running the same day replaces the prior
import (no duplicates), tracked via a local ledger in state/imported.json.

    python -m scripts.import_balance                 # all *.csv in ./inbox
    python -m scripts.import_balance path/to.csv     # one specific file
    python -m scripts.import_balance file.csv --dry-run
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from flowsavvy import FlowSavvyClient, FlowSavvyError
from flowsavvy.balance import import_date, parse_sessions, to_task

ROOT = Path(__file__).resolve().parent.parent
INBOX = ROOT / "inbox"
PROCESSED = INBOX / "processed"
LEDGER = ROOT / "state" / "imported.json"


def _load_ledger() -> dict:
    return json.loads(LEDGER.read_text()) if LEDGER.exists() else {}


def _save_ledger(ledger: dict) -> None:
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    LEDGER.write_text(json.dumps(ledger, indent=2, sort_keys=True) + "\n")


def _resolve_inputs(arg) -> list:
    if arg:
        path = Path(arg)
        if not path.exists():
            sys.exit(f"File not found: {path}")
        return [path]
    files = sorted(INBOX.glob("*.csv"))
    if not files:
        sys.exit(f"No CSV files in {INBOX}. Drop your Balance export there first.")
    return files


def _import_file(client, path: Path, ledger: dict, dry_run: bool, recalc: bool) -> None:
    sessions = parse_sessions(path)
    if not sessions:
        print(f"  {path.name}: no sessions found, skipping.")
        return

    date = import_date(sessions)
    tasks = [to_task(s) for s in sessions]
    total = sum(s.duration_minutes for s in sessions)

    print(f"\n  {path.name} -> {date}  ({len(tasks)} tasks, {total // 60}h {total % 60}m)")
    for s, t in zip(sessions, tasks):
        note = " · ".join(
            p for p in (
                s.tag and f"tag: {s.tag}",
                s.break_minutes and f"break: {s.break_minutes}m",
            ) if p
        )
        span = f"{t['startDateTime'][11:16]}–{t['endDateTime'][11:16]}"
        print(f"    {span}  {s.title}" + (f"   [{note}]" if note else ""))

    if dry_run:
        print(f"  [dry-run] nothing created.")
        return

    # Idempotency: delete a prior import of this date before recreating it.
    for item_id in ledger.get(date, []):
        try:
            client.delete_item(item_id)
        except FlowSavvyError as e:
            if e.status_code != 404:  # 404 = already gone, fine
                raise

    created = [client.create_task(t).get("id") for t in tasks]
    ledger[date] = created
    _save_ledger(ledger)

    if recalc:
        client.recalculate()

    # Only files that came from the inbox get archived; a path arg stays put.
    if path.parent == INBOX:
        PROCESSED.mkdir(parents=True, exist_ok=True)
        path.rename(PROCESSED / path.name)

    print(f"  imported {len(created)} tasks" + (" (recalculated)" if recalc else ""))


def main() -> int:
    parser = argparse.ArgumentParser(description="Import a Balance CSV export into FlowSavvy.")
    parser.add_argument("path", nargs="?", help="CSV file to import (default: all *.csv in ./inbox)")
    parser.add_argument("--dry-run", action="store_true", help="Print what would be imported; create nothing.")
    parser.add_argument("--recalculate", action="store_true", help="Run the FlowSavvy auto-scheduler after import.")
    args = parser.parse_args()

    inputs = _resolve_inputs(args.path)

    client = None
    if not args.dry_run:
        try:
            client = FlowSavvyClient()
        except ValueError as e:
            sys.exit(f"Setup error: {e}")

    ledger = _load_ledger()
    print(f"Importing {len(inputs)} file(s){' [dry-run]' if args.dry_run else ''}:")
    try:
        for path in inputs:
            _import_file(client, path, ledger, args.dry_run, args.recalculate)
    except FlowSavvyError as e:
        sys.exit(f"\nAPI error: {e}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
