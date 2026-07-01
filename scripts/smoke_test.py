"""Read-only auth check: lists your calendars and task lists.

Run this after putting your key in .env to confirm end-to-end access before
building anything on top. Does not create or modify anything.

    python -m scripts.smoke_test
"""

from flowsavvy import FlowSavvyClient, FlowSavvyError


def main() -> int:
    try:
        client = FlowSavvyClient()
    except ValueError as e:
        print(f"Setup error: {e}")
        return 1

    try:
        calendars = client.list_calendars()
        lists = client.list_lists()
    except FlowSavvyError as e:
        print(f"Auth/API error: {e}")
        print("Check that the key in .env is correct and your account has Pro.")
        return 1

    print("Auth OK.\n")

    print("Calendars:")
    for cal in calendars.get("calendars") or []:
        default = " (default)" if cal.get("id") == calendars.get("defaultCalendarId") else ""
        print(f"  - {cal.get('title')}  [{cal.get('source')}] id={cal.get('id')}{default}")

    print("\nTask lists:")
    default_list = lists.get("defaultListId")
    print(f"  - inbox{' (default)' if default_list is None else ''}")
    for lst in lists.get("lists") or []:
        default = " (default)" if lst.get("id") == default_list else ""
        print(f"  - {lst.get('title')}  id={lst.get('id')}{default}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
