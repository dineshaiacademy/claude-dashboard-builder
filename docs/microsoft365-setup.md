# Publishing to OneDrive and SharePoint

Report & Dashboard Studio can put each refreshed report into OneDrive or a SharePoint document library in two ways.

## Option A: your synced folder (no setup)

If the OneDrive app is signed in on the computer that runs the refresh, set the destination to the synced folder:

- OneDrive: `C:\Users\<you>\OneDrive - <Company>\Reports`
- A SharePoint library you synced with **Sync** (or *Add shortcut to My files*): `C:\Users\<you>\<Company>\<Site> - Documents\Reports`
- macOS: `~/Library/CloudStorage/OneDrive-<Company>/Reports`

The server copies the file there and the OneDrive app uploads it. Simple, but the PC must be on and signed in.

## Option B: Microsoft Graph (unattended, works on a server)

Ask your Microsoft 365 administrator to register an app in **Microsoft Entra admin center → App registrations**:

1. **New registration** → name `Report & Dashboard Studio` → single tenant → Register.
   Note the **Directory (tenant) ID** and **Application (client) ID**.
2. **Certificates & secrets → New client secret** → note the secret **value** (shown once). Put a reminder in the
   calendar before it expires.
3. **API permissions → Add → Microsoft Graph → Application permissions**, pick the least you need, then
   **Grant admin consent**:

   | Destination | Permission | Scope |
   |---|---|---|
   | One SharePoint site (recommended) | `Sites.Selected` | Then grant the app `write` on just that site (below) |
   | Any SharePoint site | `Sites.ReadWrite.All` | Whole tenant: avoid if you can |
   | Users' OneDrive (`onedrive:user@…`) | `Files.ReadWrite.All` | Whole tenant |

4. With `Sites.Selected`, a SharePoint admin grants the site, e.g. with PnP PowerShell:

   ```powershell
   Grant-PnPAzureADAppSitePermission -AppId <client-id> -DisplayName "Report & Dashboard Studio" `
     -Site https://contoso.sharepoint.com/sites/Finance -Permissions Write
   ```

   or Graph: `POST /sites/{site-id}/permissions` with `roles: ["write"]` and the app's id.

5. Enter **tenant ID**, **client ID** and **client secret** in the extension's Configure screen (or the
   `RDS_M365_*` variables / `refresh.env`), and a destination such as
   `https://contoso.sharepoint.com/sites/Finance/Shared Documents/Reports`.
6. Ask Claude: *"Test the Microsoft 365 connection."* (`test_microsoft365`).

Files up to 4 MB are uploaded in one request; larger ones use an upload session. Existing files with the same
name are replaced, so links stay the same every day.

## Viewing HTML dashboards from SharePoint

By default SharePoint Online downloads `.html` files rather than showing them in the browser (a security setting).
Practical options:

- Open the dashboard from the **synced folder** on each PC, or download and open it.
- Publish the **`.xlsx`** next to it: it opens in Excel for the web and Teams.
- Host the HTML on an internal web server / Azure Static Web App, or a Teams website tab, and publish there.
