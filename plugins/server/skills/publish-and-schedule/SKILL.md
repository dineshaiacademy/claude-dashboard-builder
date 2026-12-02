---
name: publish-and-schedule
description: Publish reports and dashboards to OneDrive or SharePoint and set up a daily (or scheduled) automatic refresh with Report & Dashboard Studio. Use when the user wants a report saved to OneDrive, SharePoint, Teams files, refreshed every day/morning, emailed-link ready, or kept up to date automatically.
---

# Publish to OneDrive / SharePoint and refresh daily

For a linked dashboard or a refreshable dataset, use `/dashboard-builder:refresh-data` and the [project delivery guide](../../docs/linked-report-projects.md) to keep the project folder structure.

## 1. Choose the destination (ask once; confirm before publishing to a shared site)

| Destination | Format | Needs |
|---|---|---|
| Synced folder (simplest) | `C:\Users\anu\OneDrive - Contoso\Reports` or the synced SharePoint library folder | OneDrive app signed in on this computer |
| SharePoint library via Microsoft Graph | `https://contoso.sharepoint.com/sites/Finance/Shared Documents/Reports` | Entra app: tenant ID, client ID, secret |
| Existing Microsoft 365 connector | Named library/folder in a Claude session | Connector file-write access and a session that can send the generated file |

For a user's OneDrive, prefer the synced folder. The v1.0.0 direct Graph connection check uses drive metadata, which
Microsoft documents as unsupported with app-only access. For direct SharePoint upload, follow
`docs/microsoft365-setup.md` for app-only Graph setup and a test upload. A successful `test_microsoft365(destination)`
alone doesn't demonstrate write access to the destination folder.

## 2. Publish

- Put `"publish_to": "<destination>"` in the spec, then `build_dashboard(spec, save=true, publish=true)`, or
- `publish_file(file, destination)` for a file that already exists.
- For the connector route, build with `publish=false`. Use the connector's own file-write tool in Claude if it can
  send that file and write to the selected folder. The operating-system scheduler uses the built-in synced-folder or
  direct Graph route.
- The file name stays the same every day, so the SharePoint/OneDrive link the team bookmarks keeps working.
  Set `"archive": true` to also keep a dated copy locally.
- SharePoint usually downloads `.html` files instead of rendering them in the browser. Tell the user: open it from
  the synced folder or download, publish the `xlsx` alongside for viewing in Excel Online, or embed the HTML on a
  web server / Teams tab if their admin allows it.

## 3. Schedule the daily refresh

1. Make sure the spec is saved (`list_reports`).
2. `write_refresh_env_template()` → the user opens `refresh.env` and types the database password and client secret
   themselves (the scheduler cannot see Claude's settings). Never ask the user to paste secrets into the chat.
3. `get_refresh_schedule(time="07:00", report="<name>")` (blank report = all saved reports) → give the user the
   `run_now_to_test` command first, then the Windows PowerShell Task Scheduler script or macOS/Linux `cron` line. The user runs these
   themselves; the computer (or a server/VM) must be on at that time.
4. Later: `show_refresh_log` to check runs, `refresh_report(name)` to refresh on demand.
