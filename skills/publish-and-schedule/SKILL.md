---
name: publish-and-schedule
description: Publish reports and dashboards to OneDrive or SharePoint and set up a daily (or scheduled) automatic refresh with Report & Dashboard Studio. Use when the user wants a report saved to OneDrive, SharePoint, Teams files, refreshed every day/morning, emailed-link ready, or kept up to date automatically.
---

# Publish to OneDrive / SharePoint and refresh daily

## 1. Choose the destination (ask once; confirm before publishing to a shared site)

| Destination | Format | Needs |
|---|---|---|
| Synced folder (simplest) | `C:\Users\anu\OneDrive - Contoso\Reports` or the synced SharePoint library folder | OneDrive app signed in on this computer |
| SharePoint library via Microsoft Graph | `https://contoso.sharepoint.com/sites/Finance/Shared Documents/Reports` | Entra app: tenant ID, client ID, secret |
| OneDrive for Business via Graph | `onedrive:anu@contoso.com/Reports` or its `-my.sharepoint.com/personal/...` URL | Entra app with Files.ReadWrite.All |

For the Graph options run `test_microsoft365(destination)` first. If it is not set up, point the user to
`docs/microsoft365-setup.md` (least privilege: **Sites.Selected** granted on just that site). If an
`ms-graph-app-setup` skill is available, it can walk them through the app registration.

## 2. Publish

- Put `"publish_to": "<destination>"` in the spec, then `build_dashboard(spec, save=true, publish=true)`, or
- `publish_file(file, destination)` for a file that already exists.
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
   `run_now_to_test` command first, then the Windows `schtasks` or macOS/Linux `cron` line. The user runs these
   themselves; the computer (or a server/VM) must be on at that time.
4. Later: `show_refresh_log` to check runs, `refresh_report(name)` to refresh on demand.
