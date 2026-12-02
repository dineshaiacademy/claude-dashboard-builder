---
name: daily-refresh
description: Schedules and monitors the automatic daily refresh of a report project - SAP HANA extract, Excel workbook and HTML dashboard - with Windows Task Scheduler (or cron), retries, logs and failure checks, optionally plus a Claude scheduled task that checks the result each morning. Use for "refresh the Excel every day", "schedule the report", "automate the dashboard update", "did last night's refresh work", "change the refresh time", or "stop the daily refresh".
---

# Daily refresh

A project refreshes itself without Claude: `refresh.cmd` runs `engine/hrs_cli.py refresh report.yaml --quiet`
(extract → Excel → HTML), appends to `logs/refresh.log`, writes `logs/last_run.json`, and returns 0 OK / 2 warnings /
1 failed. The workbook's `Refresh Log` sheet keeps the last 60 runs.

## Set up (Windows - recommended; runs where HANA is reachable)
The user runs these once in the project folder (Claude cannot run Windows commands directly; give them the exact
lines, with the real folder path):
1. Double-click `setup.cmd` (creates `.venv`, installs requirements, creates `.env` from the example).
2. Credentials: `source.userstore_key` or `.env` + `.venv\Scripts\python.exe engine\hrs_cli.py set-password <USER>`.
3. Test: `refresh.cmd` → check `output\` and `logs\last_run.json` (you can read these via the connected folder).
4. Schedule: `powershell -ExecutionPolicy Bypass -File schedule_daily.ps1 -Time 06:30`
   (runs as the user, catches up if the PC was off, 3 retries 10 min apart, 3 h limit, no overlapping runs).
   Remove: `... schedule_daily.ps1 -Remove`. Run now: `Start-ScheduledTask -TaskName "HANA Report Studio - <folder>"`.
Pick a time after the nightly SAP loads finish and before people open the dashboard; ask if unknown.
The PC must be on and the user logged in (Interactive task). For an always-on run, an admin can register the same
`refresh.cmd` on a server/VM with a service account.

macOS/Linux: run `refresh.sh` with Bash through cron, e.g. `30 6 * * 1-6 /bin/bash "/path/to/project/refresh.sh"`.

## Chained reports
Reports built from another report's workbook (`excel-data-loader`) are scheduled 15-30 minutes after the master.

## Monitoring with Claude (optional)
Offer a Claude scheduled task (find the scheduling tool via ToolSearch; `requires_local_device: true`) that runs
shortly after the refresh time and: reads `<project>/logs/last_run.json`; if status is not OK or `finished` is not
today, reads the tail of `logs/refresh.log`, explains the cause in plain words and what to do; if OK, reports rows and
the headline KPI from the workbook's `Dashboard Data` sheet. Only run the extract from the scheduled task itself when
`test-connection` works from `device_bash` (see `../report-studio/references/where-to-run.md`).

## Status and troubleshooting
- `python3 engine/hrs_cli.py status report.yaml` (or read `logs/last_run.json`).
- `FAILED ... Connection` → VPN/host; `authentication` → password changed (re-run `set-password`);
  `privilege` → grants; `is open/locked` → workbook was open in Excel at refresh time (a dated copy was written).
- Warnings (exit 2) → a binding failed; the message names the slot; fix report.yaml, then `build`.
- Changing SQL or bindings needs no rescheduling - the task always runs the current report.yaml.
