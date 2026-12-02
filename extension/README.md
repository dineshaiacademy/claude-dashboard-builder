# Report & Dashboard Studio: Claude Desktop extension

Turn your database into finished reports and HTML dashboards with Claude. Built by [Dinesh AI Academy](https://dineshaiacademy.com).

- **Any SQL database:** SAP HANA, PostgreSQL, SQL Server / Azure SQL, MySQL / MariaDB, Oracle, SQLite, or any SQLAlchemy URL.
- **Any report:** KPI dashboards, charts (bar, line, area, pie, doughnut, stacked, horizontal, scatter, radar), tables,
  Excel workbooks, CSV extracts, printable reports. Seven themes or your own HTML template.
- **Publish and refresh daily:** to a SharePoint library or OneDrive folder, via Microsoft Graph or your synced folder.
- **Read-only.** Only one `SELECT` or `WITH` statement per query. Everything else is rejected.
- **Your credentials stay on your computer.** Nothing goes to Dinesh AI Academy.

## Install

1. Install **Python 3.11–3.14** with pip. Check with `python --version` on Windows or `python3 --version` on macOS and Linux.
2. Open Claude Desktop → **Settings → Extensions**, and drag in the `.mcpb` file for your computer
   (`windows`, `mac-arm` for Apple Silicon, or `linux`). Click **Install**.
3. Under **Configure**, enter the database type, host, a **read-only** user and its password. Every field is optional:
   skip it and Claude tells you what is missing the first time you ask.
4. Open a new chat, switch on **Report & Dashboard Studio** and ask:
   *"Test the connection, then build me a daily sales dashboard."*

The first use of PostgreSQL, SQL Server, Oracle or SAP HANA downloads that database driver once (needs internet).
SAP's `hdbcli` driver is under SAP's own license terms.

## Passwords and secrets

You can enter a password directly in **Configure**. Claude Desktop may show the saved password or Entra client
secret as plain text in **Advanced options → Environment variables**. Ask Claude to **show credential setup for
this database** for the steps that match your data source.

- **SAP HANA.** In PowerShell, run `hdbuserstore -i SET HANA_REPORTS HOST:PORT USER` with the SAP HANA Client
  installed. Replace `HOST:PORT` and `USER`, then enter the password at the prompt. Select a password-free
  connection file in **More connections**, for example `{"default":{"url":"hana://userkey=HANA_REPORTS"}}`.
  Configure TLS trust separately.
- **PostgreSQL, SQL Server, MySQL, MariaDB, or Oracle.** Use `password_env` in the connection file and have your
  approved secret manager supply the environment variable to the MCP server process.
- **SQLite.** Use the database file path. Leave the username and password blank.

See the [full credential setup guide](https://github.com/dineshaiacademy/claude-dashboard-builder/blob/main/plugins/server/docs/runtime-requirements.md#passwords-and-secrets).

## OneDrive and SharePoint setup

Local reports work without Microsoft 365. For a synced folder, enter its local path and let the signed-in OneDrive
app upload the files. For direct SharePoint publishing, configure an Entra app with the tenant ID, client ID, client
secret, and administrator-approved access to the site. The extension publishes independently of Claude's Microsoft
365 connector. Scheduled jobs need their own environment settings. See the
[Microsoft 365 publishing guide](https://github.com/dineshaiacademy/claude-dashboard-builder/blob/main/plugins/server/docs/microsoft365-setup.md).

## Safety

Use a database login that can only `SELECT`. Never use an admin login.

## Support this project

If Report & Dashboard Studio saved you time, you can [buy us a coffee via PayPal](https://www.paypal.com/ncp/payment/BY5NCR57JDUTC). Your support helps us fix bugs and test new releases.

## Licence

MIT: free for personal and commercial use. See `LICENSE` and `THIRD-PARTY-NOTICES.txt`.
SAP and SAP HANA are trademarks of SAP SE. Microsoft, OneDrive and SharePoint are trademarks of Microsoft.
Not affiliated with SAP SE, Microsoft or Anthropic. Support: support@dineshaiacademy.com
