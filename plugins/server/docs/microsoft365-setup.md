# Publishing to OneDrive and SharePoint

Report & Dashboard Studio (`dashboard-builder`) uses its own MCP server to publish from Claude Code or the Desktop
bundle. Local report generation needs only the database and runtime. Publishing works through a synced local folder
or a direct Microsoft Graph API call. Both paths work without Claude's Microsoft 365 connector. See the
[runtime and preflight checklist](runtime-requirements.md) for the full setup.

## Option A — Copy into a synced folder

Sign in to OneDrive on the machine that runs the refresh. Sync the folder or SharePoint library and verify the
account can upload a file. Supply the filesystem path that the MCP server can see, such as one of these:

- OneDrive: `C:\Users\<you>\OneDrive - <Company>\Reports`
- A SharePoint library you synced with **Sync** (or *Add shortcut to My files*): `C:\Users\<you>\<Company>\<Site> - Documents\Reports`
- macOS: `~/Library/CloudStorage/OneDrive-<Company>/Reports`

The server copies the report there. The OneDrive app handles the upload when it is running, signed in, and online.
Entra credentials can stay blank. `test_microsoft365` checks whether the local directory exists. After a trial
publish, confirm the file appears in the browser and the sync app reports no error. For scheduled jobs, the account
running the job must have write access to the local folder. [Microsoft's SharePoint sync guide](https://support.microsoft.com/en-us/onedrive/sync/sharepoint-training/sync-sharepoint-files-and-folders)

## Option B — Upload to a SharePoint library with Microsoft Graph

The server uses an app-only token obtained by the OAuth client credentials flow. The refresh host needs network
access to `login.microsoftonline.com`, `graph.microsoft.com`, and the upload-session URL Microsoft returns for
larger files. Ask your Microsoft 365 administrator to register an app in **Microsoft Entra admin center → App
registrations**. [Microsoft Graph app-only authentication](https://learn.microsoft.com/en-us/graph/auth-v2-service)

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

4. With `Sites.Selected`, a SharePoint admin grants the site, e.g. with PnP PowerShell:

   ```powershell
   Grant-PnPAzureADAppSitePermission -AppId <client-id> -DisplayName "Report & Dashboard Studio" `
     -Site https://contoso.sharepoint.com/sites/Finance -Permissions Write
   ```

   or Graph `POST /sites/{site-id}/permissions` with `roles: ["write"]` and the app ID. Consent and the site grant
   are separate steps. [Microsoft's guide to selected permissions](https://learn.microsoft.com/en-us/graph/permissions-selected-overview)

5. Enter **tenant ID**, **client ID** and **client secret** in the extension's Configure screen (or the
   `RDS_M365_TENANT_ID`, `RDS_M365_CLIENT_ID`, and `RDS_M365_CLIENT_SECRET` settings). For a scheduled refresh use the
   scheduler's environment or the working folder's `refresh.env`. Set the destination to a direct library/folder URL
   such as `https://contoso.sharepoint.com/sites/Finance/Shared Documents/Reports`. Use a normal library URL under
   `/sites/` or `/teams/`, with the target folder already created. Sharing links and root-site URLs fall outside the
   v1.0.0 destination parser.
6. Run `test_microsoft365` and check the result. This tool resolves the site and library and requests drive metadata.
   A successful result doesn't verify write access to the folder. Microsoft also documents restrictions on app-only
   Get Drive calls (see below), so if the check fails specifically at drive metadata, validate the configured app
   with a small upload to an approved test folder. Then test a representative report. The server uses an upload
   session above 4 MiB. A small test only exercises the single-request upload path.

Existing files with the same name are replaced so links can stay the same across refreshes. If the target uses
sensitivity labels, verify replacement with a representative file. Microsoft Graph documents a limitation on replacing
protected content with app-only authentication. [Microsoft's upload API notes](https://learn.microsoft.com/en-us/graph/api/driveitem-put-content?view=graph-rest-1.0)

## OneDrive for Business URL and account limitations in v1.0.0

Use the synced-folder method for a user's OneDrive, including personal OneDrive. v1.0.0 recognizes the direct Graph
form `onedrive:user@company.com/Folder`. Its connection check calls `GET /users/{user}/drive`, and the SharePoint
check also finishes by requesting drive metadata. Microsoft documents Get Drive as unsupported with application
permissions. These checks may fail even when the app can access supported upload endpoints. For unattended
publishing, verify a SharePoint document library with the approved app and a test upload.
[Microsoft Graph Get Drive permissions](https://learn.microsoft.com/en-us/graph/api/drive-get?view=graph-rest-1.0)

## Using an existing Microsoft 365 connector

If Microsoft 365 is already connected in Claude, you can use it for an **interactive handoff**. The plugin builds
the report locally. Claude can then send the actual file with the connector when file writes are enabled, your
account can write to the destination, and the Claude session and connector can access and transfer that file type.
Test a small `.xlsx` or `.html` first. A path in a tool result alone doesn't transfer the file.
[Claude's Microsoft 365 connector guide](https://support.claude.com/en/articles/15183774-connect-to-microsoft-365)
[Claude's file transfer guide](https://support.claude.com/en/articles/18534325-send-files-to-connected-apps-and-save-files-from-them)

1. Ask Claude to build the report locally with publishing disabled (`build_dashboard` with `publish=false`).
2. In the same session, ask Claude to send the actual report file using the connected Microsoft 365 tool. Name the
   library and folder explicitly. If the tool cannot access the local file, attach it or add its folder to the
   session where supported.
3. Confirm the resulting file in OneDrive or SharePoint. For later interactive runs, use the same approved folder.

For a first trial, ask: *“Build the sales report as an Excel workbook and save it locally. Then use my connected
Microsoft 365 tool to send that workbook to the Finance Reports folder in SharePoint. Tell me if that tool can't
transfer the file.”*

The MCP server in v1.0.0 selects a local copy or direct Graph upload from the destination format. The connector
handoff happens in Claude. `publish_file` and the operating system's refresh job have no connector mode. If a future
release adds a choice, use explicit modes such as **Synced folder**, **Claude connector**, and **Direct Graph**.
Require an explicit destination and show errors on the chosen route so a failed operation cannot silently retry under
a different account. Use the connector for interactive sharing and direct Graph for unattended SharePoint refreshes.

## Viewing HTML dashboards from SharePoint

By default SharePoint Online downloads `.html` files rather than showing them in the browser (a security setting).
Practical options:

- Open the dashboard from the **synced folder** on each PC, or download and open it.
- Publish the **`.xlsx`** next to it: it opens in Excel for the web and Teams.
- Host the HTML on an internal web server / Azure Static Web App, or a Teams website tab, and publish there.
