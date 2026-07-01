#!/bin/bash
# Wrapper so an Apple Shortcut (or a Finder double-click) can run the importer.
# cd into the project root first: `python -m scripts.import_balance` needs the
# repo on sys.path, and .env is loaded from the working directory.
#
# Any extra args are passed through, e.g. run_import.sh --dry-run
PROJECT="/Users/robelbruk/Dev/flowlog"
cd "$PROJECT" || exit 1
exec "$PROJECT/.venv/bin/python" -m scripts.import_balance "$@"
