# Runtime requirements and preflight

This checklist applies to **Report & Dashboard Studio** (`dashboard-builder`) in Claude Code and to the Claude
Desktop `.mcpb` extension. The separate [HANA Report Studio plugin](../../hana-report-studio/README.md) has its
own Python engine and dependency list.

## 1. Start the MCP server

| Installation | Requirements |
|---|---|
| Claude plugin | Claude with permission to load the plugin and start a local MCP server. Put `uv` on the `PATH` Claude sees. Use a compatible CPython interpreter, preferably 3.12 for a fresh setup. uv resolves the environment from `requirements.txt`. Allow access to the configured Python package index during setup, or provide an existing cache. |
| Claude Desktop extension | Choose the `.mcpb` for Windows x64, macOS Apple Silicon, or Linux x86-64. Intel Mac bundles are paused pending a patched build. Install compatible CPython 3.11–3.14 with pip. Match the architecture of the bundle. Ensure `python` on Windows or `python3` on macOS/Linux resolves to that interpreter from Claude Desktop. The core packages come bundled. |

The MCP server uses `mcp`, SQLAlchemy, `openpyxl`, and `PyMySQL`. The security-sensitive transitive dependency
`cryptography` is also pinned. The pinned versions are in
[requirements.txt](../requirements.txt). `uv --version` and `uv run --no-project python --version` help diagnose
the plugin setup. For Desktop, check `python --version` or `python3 --version` and the corresponding `-m pip --version`.
Restart Claude after changing `PATH` or the plugin's environment variables.

## 2. Connect to the data source

| Data source | Driver | Default port when using separate connection settings |
|---|---|---|
| SQLite | Python's built-in `sqlite3` | Local file path |
| MySQL or MariaDB | `PyMySQL`, part of the core dependencies | `3306` |
| PostgreSQL | `psycopg[binary]` | `5432` |
| SQL Server or Azure SQL | `pymssql` | `1433` |
| Oracle | `oracledb` | `1521`. Enter the service name as the database. |
| SAP HANA | `hdbcli` and `sqlalchemy-hana` | `443`. Use your actual SQL endpoint port for on-premises systems. |

The last four driver entries install on first use if missing. Allow the package download and write access to the
server's driver directory, or preinstall the needed driver into the interpreter environment that runs the server.
See [optional driver pins](../requirements-drivers.txt). For a custom SQLAlchemy URL, make its dialect and driver
available to the same environment.

The machine running the server must reach the database host and port. Verify DNS, firewall rules, required VPN or
allowlisting, and trusted certificates where applicable. Use the correct database or service name and a user with
`SELECT` access to the relevant tables or views. Set credentials in Desktop **Configure** or in the plugin's
environment. Test with `test_connection` and a small query before building reports. A named connection also needs a
readable `RDS_CONNECTIONS_FILE` and any environment variables referenced by that file.

## 3. Generate and open a local report

- Give the runtime account write access to `RDS_HOME`, which defaults to `~/ReportDashboardStudio`. The server
  writes its specs, outputs, templates, and logs under that folder. For SQLite or a custom HTML template, make the
  source file accessible to the same account.
- Local report generation can run without a Microsoft account, a Microsoft 365 connector, or an Entra app. For HTML
  dashboards with charts, the viewer's browser needs access to `cdnjs.cloudflare.com` for Chart.js. Table-only HTML
  and Excel or CSV output can be viewed without loading Chart.js. The separate HANA Report Studio engine embeds its
  chart runtime in its dashboards.

## 4. Choose one publishing path

| Desired result | Additional dependencies |
|---|---|
| Save locally | A writable output folder |
| Publish through a synced folder | OneDrive sync app running and signed in, the target OneDrive folder or SharePoint library synced locally, and write access both locally and to the cloud destination |
| Upload directly to a SharePoint library | Entra app registration, tenant ID, client ID, client secret, admin-approved Graph application access, and network access to Microsoft Graph and its upload endpoints |

`dashboard-builder` does not call the Claude Microsoft 365 connector. For a user's OneDrive, use the synced path in
v1.0.0. For direct SharePoint publishing, try an approved test upload with a representative file. The destination
test alone cannot establish upload access. See the [Microsoft 365 publishing guide](microsoft365-setup.md) for
the Graph check limitation and the distinction between a local path and a site/library URL.

## 5. Run an unattended refresh

Use Windows Task Scheduler or macOS/Linux cron on a machine that will be on, can reach the database and publishing
destination, and can write reports and logs. Use the same Python environment that passed the manual refresh. If the
plugin started the server in an environment created by uv, check that the scheduler can still reach that interpreter
and its dependencies. Set `RDS_HOME` in the scheduler's environment if you use a custom working folder.

Configure database credentials and, for direct Graph only, the Entra credentials in the scheduler's environment or
`RDS_HOME/refresh.env`. The scheduler runs outside Claude and doesn't inherit Desktop's extension settings. Keep the
file readable only by the runtime account and supply secrets outside chat. For the synced path, the OneDrive app
must be active under a signed-in account and have access to the folder.

Run the `run_now_to_test` command from `get_refresh_schedule` under the same account before enabling the schedule.
Confirm fresh files in `RDS_HOME/output/`, look for errors in `RDS_HOME/logs/refresh.log`, and verify published files
in OneDrive or SharePoint in the browser.
