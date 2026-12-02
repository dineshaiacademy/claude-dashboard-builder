---
name: refresh-data
description: Refresh a saved extract or linked HTML dashboard now, or schedule a daily SQL rerun for its Excel, CSV and JSON files. Use when the user asks to keep dashboard data current, change refresh time, or check a run.
---

# Refresh and verify saved reports

1. Use `list_reports` and `get_report` to find the exact saved spec. Confirm the date window rolls forward if intended, and verify the chosen delivery mode and target. A dashboard keeps the same JSON, workbook, and CSV paths for the formats the project generates.
2. For a one-time refresh, call `refresh_report` for that spec. Use `publish=false` for a local test. For connected-app delivery, hand off the actual files from this run in Claude. Show the output time, row counts and receipt from the approved destination.
3. For unattended refresh, use a local or synced folder reachable by the scheduler account, or approved Microsoft Graph publishing to a provisioned SharePoint project folder and `data/` subfolder. Validate an upload with the account that will run the job. Interactive connectors require a Claude session for delivery. If the user keeps that route, separate scheduled local generation from the manual upload and say which part runs automatically.
4. Confirm the requested time and scheduler host timezone. Use `write_refresh_env_template` if needed and have the user provide secrets directly on the host or through its approved secret store. Run `get_refresh_schedule(time, report)` for this report only. Test the returned command in the same account and environment as the scheduled job. Register or update the OS schedule only when authorized and the session can do it. Otherwise give the exact command and mark the schedule pending.
5. Verify scheduler registration and the first successful refresh before reporting automatic delivery as working. Check `show_refresh_log`, destination file time, and the dashboard's selected source and displayed timestamp. A dashboard served over HTTP(S) checks its selected source every minute. When opening `index.html` from disk, select the updated data file or CSV set in its file picker.
