# flowlog

Import your [Balance](https://balance.software/) time-tracking day into
[FlowSavvy](https://my.flowsavvy.app) as tasks — turning a raw CSV
export into a clean, at-a-glance view of how the day actually went.

Built on a thin FlowSavvy API client (Pro API key). `public.json` is FlowSavvy's
OpenAPI spec, kept here as the source of truth for request/response shapes.

## Setup

1. **Get your key:** FlowSavvy → Settings → Integrations → API (requires Pro).
2. **Add it:** paste the key into `.env` after `FLOWSAVVY_API_KEY=` (this file is git-ignored).
3. **Install deps:**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
4. **Verify access (read-only):**
   ```bash
   python -m scripts.smoke_test
   ```

## Daily import: Balance → FlowSavvy

Recreates a day of [Balance](https://balance.software/) time tracking as tasks
in FlowSavvy, so the day is visible at a glance.

1. Export your Balance log as CSV and drop it into `inbox/`.
2. Run the import:
   ```bash
   python -m scripts.import_balance                 # every *.csv in inbox/
   python -m scripts.import_balance path/to.csv     # one specific file
   python -m scripts.import_balance file.csv --dry-run   # preview, create nothing
   ```

Each Balance session becomes a fixed-time **task** (`isAutoScheduled: false`),
pinned to its tracked span so the auto-scheduler never moves it: the `Notes`
field is the title (verbatim), `Start`/`End` set the span (Floating time zone),
and the notes carry a `tag:` line (from `Tags`) and a `break:` total. The
clock-out sentinel row is skipped.

Re-running a day **replaces** its prior import — no duplicates. Created task IDs
are tracked per date in `state/imported.json`; processed inbox files move to
`inbox/processed/`. Pass `--recalculate` to re-run the auto-scheduler afterward
(off by default, since these are past, fixed-time tasks).

## Layout

| Path | What it is |
| --- | --- |
| `flowsavvy/client.py` | Thin client — one method per API endpoint, pagination + errors handled |
| `flowsavvy/balance.py` | Pure Balance-CSV parser + FlowSavvy task-payload builder |
| `scripts/smoke_test.py` | Read-only auth check (lists calendars + lists) |
| `scripts/import_balance.py` | The daily Balance → FlowSavvy importer |
| `tests/test_balance_parser.py` | Parser tests (`python -m tests.test_balance_parser`) |
| `inbox/` | Drop Balance CSV exports here |
| `public.json` | FlowSavvy OpenAPI spec |
| `tests/fixtures/6-30-time-block.csv` | Sample time-tracking export |

## Using the client

```python
from flowsavvy import FlowSavvyClient

client = FlowSavvyClient()          # reads FLOWSAVVY_API_KEY from .env
for item in client.iter_items(itemType="task", completed=False):
    print(item["title"])
```

Datetimes for events/fixed-time tasks are **local** (`YYYY-MM-DDThh:mm:ss`, no
offset); the item's `timeZone` field decides the zone. After creating, updating,
or deleting items, call `client.recalculate()` to re-run auto-scheduling.
