# Naya · Report & Dashboard Studio for Claude

Report & Dashboard Studio is a Claude plugin and Claude Desktop extension (MCP) that turns data in **SAP HANA,
PostgreSQL, SQL Server / Azure SQL, MySQL / MariaDB, Oracle, SQLite** — or any SQLAlchemy database — into finished
**HTML dashboards, Excel workbooks, CSV extracts and printable reports**, saves them as re-runnable report specs, and
publishes them to **OneDrive or SharePoint** with a **daily refresh**. Naya is its reporting assistant from Dinesh AI Academy.

Download from [GitHub Releases](https://github.com/dineshaiacademy/claude-dashboard-builder/releases). The verified
release process provides SHA-256 checksums, a dated dependency scan, and a software bill of materials for each
bundle. See the [security policy and download verification steps](SECURITY.md#verify-a-download).

## What it does

| Step | Tools |
|---|---|
| Connect to one or many databases | `list_connections` · `test_connection` · `show_config` |
| Explore schemas before writing SQL | `list_schemas` · `list_tables` · `describe_table` · `get_sample_data` · `search_columns` |
| Query and export | `run_query` · `export_query` (xlsx, csv, html, json) |
| Build dashboards and reports | `list_templates` · `preview_dashboard_spec` · `build_dashboard` |
| Save and refresh | `save_report` · `list_reports` · `get_report` · `refresh_report` · `refresh_all_reports` |
| Publish to OneDrive / SharePoint | `publish_file` · `test_microsoft365` · `list_published_files` |
| Schedule the daily refresh | `get_refresh_schedule` · `write_refresh_env_template` · `show_refresh_log` |

**Report types:** KPI tiles (with ▲/▼ change vs. a previous period), charts (bar, line, area, pie, doughnut,
horizontal bar, stacked bar, scatter, radar), data tables, text blocks; *dashboard* or printable *report* layout.
**Templates:** seven themes — `executive`, `sales`, `finance`, `operations`, `hr`, `minimal`, `dark` — or your own HTML
template with `{{TITLE}}`, `{{CONTENT}}`, `{{SCRIPTS}}` placeholders ([example](plugins/server/examples/custom-template.html)).

## HANA Report Studio plugin

The same marketplace also includes [HANA Report Studio](plugins/hana-report-studio/README.md). Its eight skills cover
chunked SAP HANA extracts, formatted Excel workbooks, seven dashboard templates, custom HTML template import,
workbook reuse, and scheduled refresh. The [custom template example](plugins/hana-report-studio/examples/custom-template/)
includes the source HTML, slot mappings, and a report spec.

The plugin runs its own Python engine. The Microsoft 365 connector is optional for fetching a cloud-hosted HTML
template. An attached HTML file or a template in an accessible local or synced folder works too. Its manifest
identifies it as proprietary.

## Install as a Claude plugin (Claude Code / Cowork)

Requires [uv](https://docs.astral.sh/uv/getting-started/installation/) on the `PATH` that Claude sees. uv resolves
the Python environment and packages. See the [runtime and preflight checklist](plugins/server/docs/runtime-requirements.md)
for database drivers, network access, publishing, and scheduled refresh.
From PowerShell in this repository, add the local marketplace and run the install command for each plugin you want.

```powershell
claude plugin marketplace add "$((Get-Location).Path)"
claude plugin install dashboard-builder@dinesh-ai-academy
claude plugin install hana-report-studio@dinesh-ai-academy
```

For Report & Dashboard Studio (`dashboard-builder`), set the connection as environment variables before starting Claude
(or put them in your shell profile), then restart:

| Variable | Example |
|---|---|
| `RDS_DB_TYPE` | `hana`, `postgres`, `sqlserver`, `mysql`, `mariadb`, `oracle`, `sqlite` |
| `RDS_DB_HOST` / `RDS_DB_PORT` | `db.company.com` / `5432` (port optional) |
| `RDS_DB_NAME` | database, Oracle service name, or SQLite file path |
| `RDS_DB_USER` / `RDS_DB_PASSWORD` | a **read-only** login |
| `RDS_DB_SCHEMA` | optional default schema |
| `RDS_DB_URL` | instead of the above: any SQLAlchemy URL |
| `RDS_CONNECTIONS_FILE` | optional JSON with more named connections ([example](plugins/server/examples/connections.example.json)) |
| `RDS_HOME` | working folder for specs and outputs (default `~/ReportDashboardStudio`) |
| `RDS_PUBLISH_TO` | local synced folder path or a direct SharePoint library URL for Microsoft Graph |
| `RDS_M365_TENANT_ID` / `RDS_M365_CLIENT_ID` / `RDS_M365_CLIENT_SECRET` | only for upload through Microsoft Graph |

## Install the Claude Desktop extension (.mcpb)

See the [Desktop setup guide](extension/CONFIGURE.md) for database field examples, credential options, and how to test a connection.

1. Get your `.mcpb` from the latest release for Windows x64, macOS Apple Silicon, or Linux x86-64.
   Install **Python 3.11 to 3.14** with pip, available on your PATH as `python`
   on Windows or `python3` on macOS and Linux.
2. In Claude Desktop, open **Settings → Extensions → Advanced settings → Install Extension**, choose the `.mcpb`, and
   follow the prompts.
3. Open **Naya · Report & Dashboard Studio → Configure** (shown as **Report & Dashboard Studio** in earlier releases).
   Set the database type, host, port, database, read-only user and password,
   default schema, working folder, publish destination and (optionally) the Microsoft 365 app. Every field is
   optional; Claude tells you what is missing the first time you ask.

The first use of PostgreSQL, SQL Server, Oracle or SAP HANA downloads that database driver once (needs internet).

## How to start

Open `/dashboard-builder:naya` for the skill menu, or `/dashboard-builder:prompt-library` for copy-ready examples. Add a topic such as `Excel` or `OneDrive` after the prompt-library command to filter the examples. [Browse the prompt library](prompts/README.md)

> Naya, build a sales dashboard from SAP HANA for the last 30 days. Show revenue, orders, a daily trend, and sales by region. Save the HTML locally.

In Claude Code, open a session after installing the plugin and type `/dashboard-builder:` to see its skills together.
Run `/dashboard-builder:naya` by itself for the menu, or add your request on the same line.

| Skill | Use it to |
| --- | --- |
| `/dashboard-builder:naya` | See what Naya can do or hand off a request |
| `/dashboard-builder:prompt-library` | Browse example prompts and learn which skill to use |
| `/dashboard-builder:connect-database` | Set up or test a database connection |
| `/dashboard-builder:extract-data` | Query a database and deliver Excel, CSV, JSON or HTML files |
| `/dashboard-builder:link-template` | Adapt an HTML template and link it to query data |
| `/dashboard-builder:refresh-data` | Rerun or schedule a saved dashboard or export |
| `/dashboard-builder:automate-report` | Build, deliver and schedule a complete reporting workflow |
| `/dashboard-builder:build-dashboard` | Create an HTML dashboard with KPIs, charts and tables |
| `/dashboard-builder:excel-dashboard` | Build a Dashboard tab with native Excel visuals and filterable data sheets |
| `/dashboard-builder:build-report` | Export a workbook, CSV or printable report |
| `/dashboard-builder:publish-and-schedule` | Publish to OneDrive or SharePoint or set up a refresh |

With the Claude Desktop `.mcpb`, enable the extension and ask in chat. For example, “Naya, test my SAP HANA connection.”
The slash commands above come from the Claude Code plugin.

## Build a dashboard inside Excel

> Naya, build a native Excel dashboard from my SAP HANA sales connection for the last 30 days. Show revenue in INR, order count, a weekly trend and sales by region. Save `retail-sales.xlsx` to my synced OneDrive Sales Reports folder after I review the draft.

Open the workbook's **Dashboard** tab for the KPI cells and charts. Use the data tabs to trace the figures back to their query results. Save to a local or synced folder, an approved SharePoint destination, or a connected app that can transfer workbook files. A saved spec can rebuild the workbook at the same path on a schedule. [Excel dashboard setup and runnable example](plugins/server/docs/excel-dashboard.md)

## Build a linked dashboard from your own template

> Naya, use the retail HTML template in `SAP-HANA/dashboard_html/templates` on my OneDrive. Inspect what data it needs and build the dashboard from my connected SAP HANA database. Save `index.html` to `SAP-HANA/dashboard_html` and put JSON, Excel, and CSV in `data/`. Make Excel the default and let me switch sources. Show me the draft, then set up a daily refresh at 7 AM India time using my synced OneDrive folder.

Naya uses the original template to identify the fields for each visual, then builds from a saved read-only SQL spec. The dashboard can read JSON, Excel (`.xlsx`), or CSV directly. Choose a default and switch among the files generated for the project. Use a synced folder for unattended OneDrive delivery, or configure an approved Microsoft Graph destination for SharePoint. You can also use an existing connector interactively if it supports file transfers. [Linked report setup, sample template, and refresh instructions](plugins/server/docs/linked-report-projects.md)

To try it with SQLite, run `python plugins/server/examples/make_sample_db.py` from the repository root. Set
`RDS_DB_TYPE=sqlite` and `RDS_DB_NAME=<repo>/plugins/server/examples/sample_sales.sqlite`. The generator creates
customers, products, and 3,000 orders. Example specs include a [daily sales dashboard](plugins/server/examples/daily-sales-dashboard.json)
and a [monthly finance report](plugins/server/examples/monthly-finance-report.json).

## Publishing and daily refresh

**Claude's Microsoft 365 connector is optional and isn't used by `dashboard-builder` for publishing.** You can build
and save reports locally without a Microsoft account. Choose a publishing method only when you want to upload them.

- **Synced folder** — give the plugin the local path. It copies the file, and the signed-in OneDrive sync app uploads
  it. The publishing machine needs access to the synced folder and the account needs write access in Microsoft 365.
- **Direct Microsoft Graph upload** — give the plugin the SharePoint library URL and configure an Entra app with a
  tenant ID, client ID, client secret, and admin-approved application access. This works independently of a signed-in
  OneDrive app. For v1.0.0, use a synced folder for a user's OneDrive, or see the OneDrive Graph connection-check
  limitation in the [Microsoft 365 setup guide](plugins/server/docs/microsoft365-setup.md).
- **Existing Microsoft 365 connector** — use it as a separate step in the same Claude session if its file-write tools
  are enabled and it can send the generated file. Build locally first, then ask Claude to send it to the named folder.
  See the [connector workflow](plugins/server/docs/microsoft365-setup.md#using-an-existing-microsoft-365-connector).
- **Daily refresh:** saved specs live in `<working folder>/reports/`. Claude gives you the exact Windows Task Scheduler
  or cron command (`get_refresh_schedule`); the scheduler runs the server with `--refresh-all`, using settings from
  `<working folder>/refresh.env` (you type the passwords into it yourself). Each run re-queries the data, rewrites the
  files under the same names (links keep working) and uploads them. History: `logs/refresh.log`.

SharePoint Online normally downloads `.html` files instead of rendering them; publish the `.xlsx` alongside for Excel
for the web, or open the HTML from the synced folder. See the docs for hosting options.

## Safety

- **Read-only:** one `SELECT` or `WITH` statement per query; statements containing `INSERT`, `UPDATE`, `DELETE`,
  `MERGE`, DDL, `SELECT … INTO`, `FOR UPDATE` and similar are rejected. On PostgreSQL, MySQL, MariaDB and Oracle the
  query also runs inside a `READ ONLY` transaction (SQLite: `query_only`), and every transaction is rolled back.
- Use a database login that can only `SELECT`. Credentials stay on your computer; nothing is sent to Dinesh AI Academy.
- Claude asks before publishing to a shared location.

## Build the bundles

Install uv, then run this command from the repository root on Windows, macOS, or Linux:

```text
uv run setup/build_mcpb.py
```

It builds the supported release targets into `dist/<version>/` with a `SHA256SUMS.txt`. Pass target names to build a subset
(`uv run setup/build_mcpb.py windows mac-arm`).

| Target | Bundle for version 1.1.0 |
|---|---|
| Windows x64 | `dashboard-builder-1.1.0-windows.mcpb` |
| macOS Apple Silicon | `dashboard-builder-1.1.0-mac-arm.mcpb` |
| Linux x86-64 | `dashboard-builder-1.1.0-linux.mcpb` |

The v1.0.0 Intel Mac download contains a dependency with known advisories. Intel Mac bundles are paused pending a
patched build. See [the security policy](SECURITY.md#intel-mac-v100).

### Build a new version

Follow the [GitHub release guide](releases/RELEASE_GUIDE.md) for the full build, verification, and publishing workflow.

1. Set the new `MAJOR.MINOR.PATCH` version in `plugins/server/server/rds_mcp_server.py`, in
   `plugins/server/.claude-plugin/plugin.json`, and in the `dashboard-builder` entry in `.claude-plugin/marketplace.json`.
2. Move the relevant entries from **Unreleased** to the new version in [CHANGELOG.md](CHANGELOG.md). Use the
   [release template](releases/RELEASE_TEMPLATE.md) to draft the GitHub release notes.
3. Run `uv run setup/build_mcpb.py` and check the files against `dist/<version>/SHA256SUMS.txt`. Use
   `Get-FileHash -Algorithm SHA256 <file>` on Windows or `shasum -a 256 -c SHA256SUMS.txt` from the version folder
   on macOS or Linux.
4. For a GitHub release, tag the source `v<version>` and wait for **Verified release build**. Use that run's artifact
   files as the release assets. The run checks the bundled dependencies and attests the files, including the scan
   report and each bundle's software bill of materials.

The builder takes the version from the MCP server and uses it in the bundle manifest, filename, and output folder.
Re-running the same version verifies the archived files and builds any missing targets. Bump the version to release
changed code. Each version has its own folder under Git-ignored `dist/`.

## Run the offline checks

```text
uv run --no-project --with-requirements plugins/server/requirements.txt python -m unittest discover -s tests -v
```

## Repository layout

```text
.claude-plugin/              marketplace for both Claude plugins
plugins/server/              Report & Dashboard Studio plugin and shared MCP server
plugins/hana-report-studio/   HANA Report Studio plugin, reporting engine, and templates
extension/                   Claude Desktop extension launcher, README, and icon
setup/build_mcpb.py          packages the extension with the shared MCP server
releases/                    GitHub release guide and reusable template
tests/                       offline tests
```

## Security & support

- Report a vulnerability privately — see [SECURITY.md](SECURITY.md). Never post credentials or hostnames in public issues.
- Bugs & feature requests: open an [issue](https://github.com/dineshaiacademy/claude-dashboard-builder/issues).
- Enterprise rollout, training & custom versions: support@dineshaiacademy.com · [dineshaiacademy.com](https://dineshaiacademy.com)

## Support this project

If Report & Dashboard Studio saved you time, you can buy us a coffee. Your support helps us fix bugs, test new releases, and keep the plugin free and open source. Thanks for using it.

[![Buy us a coffee with PayPal](https://img.shields.io/badge/Buy%20us%20a%20coffee-10233F?style=for-the-badge&logo=paypal&logoColor=F59E0B)](https://www.paypal.com/ncp/payment/BY5NCR57JDUTC)

## License

Report & Dashboard Studio (`server`) and its Desktop extension use the [MIT License](plugins/server/LICENSE). The Dinesh AI Academy name, logo and tagline are trademarks
and are not covered by that license — see [BRANDING.md](BRANDING.md). Database drivers have their own terms — see
[THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).

SAP and SAP HANA are trademarks or registered trademarks of SAP SE. Microsoft, OneDrive, SharePoint, Excel and SQL Server
are trademarks of the Microsoft group of companies. Claude is a trademark of Anthropic. This project is independent and
not affiliated with or endorsed by SAP SE, Microsoft, Oracle or Anthropic.
