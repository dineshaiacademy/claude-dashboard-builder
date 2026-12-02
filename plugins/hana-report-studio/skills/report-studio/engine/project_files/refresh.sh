#!/usr/bin/env bash
# macOS / Linux equivalent of refresh.cmd (cron: 30 6 * * * /bin/bash "/path/to/project/refresh.sh")
cd "$(dirname "$0")"
PY=.venv/bin/python; [ -x "$PY" ] || PY=python3
"$PY" engine/hrs_cli.py refresh report.yaml --quiet
RC=$?; echo "$(date) exit=$RC" >> logs/scheduler.log; exit $RC
