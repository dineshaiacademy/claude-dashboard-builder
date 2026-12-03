# Report & Dashboard Studio changelog

Record user-facing changes under **Unreleased**. For each version, document what users can do, setup and upgrade
steps, compatibility changes, the shipped files, and what was verified. Use the completed version entry to prepare
the GitHub release with the [release template](releases/RELEASE_TEMPLATE.md).

## Unreleased

- Added a Claude Desktop setup guide linked from the extension details and referenced next to Database type. The guide is included in the bundle and covers connection fields, credentials, delivery options, and the first connection test.
- Added Windows screenshots of the Extensions entry, a blank database form, populated SAP HANA Cloud and SQLite examples, and the credential and publishing settings. The images are bundled with the guide for offline viewing.
## 1.1.0

### Reporting workflows

- Added `excel-dashboard` for native Excel charts and formula-linked KPIs, with filterable query sheets. The saved project rebuilds the same `.xlsx` file on refresh and supports delivery to local or synced folders, SharePoint via approved Microsoft Graph, or a supported connector in Claude.
- Added `prompt-library` with copy-ready examples covering every installed Studio skill, plus delivery and refresh recipes. The plugin listing and Desktop description now tell users where to start.
- Naya is the reporting assistant from Dinesh AI Academy. Run `/dashboard-builder:naya` in Claude Code for a menu,
  or add a request after the command to open the corresponding reporting workflow. Type `/dashboard-builder:`
  to see the available skills. The plugin installation ID and its four existing commands stay compatible.
- The Desktop bundle displays **Naya · Report & Dashboard Studio**. Enable it and address Naya in chat to build
  reports and dashboards, test a database connection, publish files, or set up a refresh.
- Added `extract-data`, `link-template`, `refresh-data`, and `automate-report` under `/dashboard-builder:`. Use them individually or build a pipeline from a connected database and a template in OneDrive, SharePoint, or a local folder.
- A saved project can write `index.html` with a linked JSON file, Excel workbook, and CSVs. The dashboard reads the selected format directly, with a configurable default. A hosted dashboard checks the selected files every minute. A page opened from disk offers a file picker. Excel and CSV parsing runs in the browser using bundled SheetJS CE 0.20.3. Saved SQL updates files at the same paths, and failed queries or changed columns leave the previous data in place.
- Project delivery can keep files on the host, copy them to a local or synced folder, publish through approved Microsoft Graph, or hand them off to an interactive connector. Scheduler commands now retain custom working folders and use the bundled Desktop launcher when present. See the [project setup and example](plugins/server/docs/linked-report-projects.md).

### Install and upgrade

- Install the `.mcpb` for Windows x64, macOS Apple Silicon, or Linux x86-64. The extension keeps the `dashboard-builder` ID and supports Python 3.11–3.14 with pip. It appears in Claude Desktop as **Naya · Report & Dashboard Studio**. Open a new chat and ask “Naya, how do I start?”
- Existing report specs keep their prior behavior. Regenerate a linked dashboard to add the source selector. Use an approved synced folder or Microsoft Graph destination for unattended delivery. A Claude connector can transfer files interactively when it supports the destination.
- Includes the v1.0.2 credential display guidance. If upgrading from v1.0.1, see the v1.0.2 entry below for password handling and data-source-specific setup.

### Local bundles and verification

| Platform | Bundle |
| --- | --- |
| Windows x64 | `dashboard-builder-1.1.0-windows.mcpb` |
| macOS Apple Silicon | `dashboard-builder-1.1.0-mac-arm.mcpb` |
| Linux x86-64 | `dashboard-builder-1.1.0-linux.mcpb` |

- All three archives passed checksum and integrity checks. The builder verified the pinned SheetJS browser asset. The package audit generated a CycloneDX SBOM for each bundle and found no OSV advisory matches for 33 packaged Python package versions.
- All 37 Python tests and three JavaScript tests passed. The Windows bundle launched with all 24 MCP tools and rebuilt a native Excel workbook and three-format HTML dashboard from SQLite using its packaged launcher.
- The Linux bundle launched in a Python 3.12 Linux container with all 24 MCP tools. The macOS archive was checked for Apple Silicon wheels across the four supported Python versions. Launch on a native Mac remains unverified.

## 1.0.2

- The Desktop Configure form keeps direct password entry available and warns that Claude Desktop can display the
  database password and Entra client secret as plain text under **Advanced options → Environment variables**.
- `show_config` now returns setup help for the configured data source or a type you name. HANA gets the interactive
  Secure User Store command. PostgreSQL, SQL Server, MySQL, MariaDB, and Oracle get password-free connection-file
  guidance. SQLite gets file-path setup. The Configure form and bundled README explain how to read that guidance.
- To remove a credential from the diagnostic panel, clear the saved field after verifying the replacement connection.

## 1.0.1

### Security and release verification

- Pinned `cryptography` to `51.0.0` for the plugin and bundle builds. The v1.0.0 Intel Mac bundle selected
  `48.0.1` and matched three upstream advisories. Use [CVE-2026-69247](https://github.com/advisories/GHSA-g6cj-pr64-35w5),
  [CVE-2026-69248](https://github.com/advisories/GHSA-m2h6-j472-rp4c), and
  [CVE-2026-69249](https://github.com/advisories/GHSA-jwv3-5hgf-82ww) for advisory scope and fixed versions.
- The release targets are Windows x64, macOS Apple Silicon, and Linux x86-64. The published Intel Mac download
  is paused until a bundle with the patched dependency passes testing on that architecture. Use Python 3.11–3.14
  with the bundle for your platform.
- The GitHub Actions release build checks SHA-256, inventories the packaged Python dependencies, queries OSV, and
  stops on any advisory match. A passing run produces per-bundle CycloneDX SBOMs, a dated security scan report, and
  GitHub build attestations. The attestation links the files to the workflow and tagged commit.
- Upgrade by installing the v1.0.1 `.mcpb` for your platform. The extension ID, database settings, and report spec
  format are the same as v1.0.0. Verify the bundle against the release's `SHA256SUMS.txt` before installing.

### Documentation

- Documented runtime dependencies and preflight checks for `dashboard-builder`, the Desktop extension, and the HANA
  Report Studio plugin. Explained synced-folder publishing, direct Microsoft Graph, the optional Claude connector
  handoff, and the v1.0.0 Graph drive-check limitation.

## 1.0.0

### Products and upgrade details

- Report & Dashboard Studio provides a Claude plugin for Claude Code and Cowork and a Claude Desktop extension with
  24 MCP tools. They share one MCP server under `plugins/server/`. Both use the [MIT License](plugins/server/LICENSE).
- The plugin and Desktop extension use the ID `dashboard-builder`. For a checkout or plugin registration that used
  the old ID `server`, use `dashboard-builder@dinesh-ai-academy` when installing from the Claude marketplace. In
  Claude Desktop, select the new `.mcpb` for your platform and check the database and publishing configuration before
  running a refresh. Settings migration from the earlier extension ID was outside the verified upgrade path.
- The Claude plugin launches its MCP server through `uv`. The Desktop bundle uses Python 3.11, 3.12, 3.13, or 3.14
  with pip on `PATH` as `python` on Windows or `python3` on macOS and Linux. In Desktop, use **Settings → Desktop app
  → Manage** next to **Extensions**, then **Advanced settings → Install Extension**. Configuration fields can be
  filled in after installation.
- The extension install description, the bundled README, the repository README, and the GitHub Sponsor configuration
  include an optional PayPal support link.

### Database connections and query limits

- Connect to SAP HANA, PostgreSQL, SQL Server or Azure SQL, MySQL or MariaDB, Oracle, and SQLite. Use `RDS_DB_URL`
  for a SQLAlchemy URL. Configure additional databases with `RDS_CONNECTIONS_FILE` and choose the connection for
  an entire report or for individual sections. See the [named connection example](plugins/server/examples/connections.example.json).
- SQLite uses Python's built-in driver. The bundle includes PyMySQL. The first use of SAP HANA, PostgreSQL, SQL Server,
  or Oracle downloads the corresponding driver and requires internet access. The SAP `hdbcli` driver is subject to
  SAP's license. See the [dependency and license details](THIRD-PARTY-NOTICES.md).
- Database tools accept a single read-only `SELECT` or `WITH` query and reject writes, DDL, `SELECT INTO`, and locking
  statements. PostgreSQL, MySQL, MariaDB, and Oracle use read-only transactions. SQLite uses `query_only`. Use a login
  with `SELECT` privileges for the datasets being reported.
- `run_query` returns up to 200 rows to Claude. `export_query` saves up to 50,000 rows as `.xlsx`, `.csv`, `.html`,
  or `.json`. Dashboard charts and tables can read up to 50,000 rows per section. Aggregate in SQL for larger datasets.

### Reports, dashboards, and refresh

- Combine KPI tiles, including comparisons against a prior period, with charts, tables, and explanatory text. Chart
  types are bar, line, area, pie, doughnut, horizontal bar, stacked bar, scatter, and radar. Choose the `executive`,
  `sales`, `finance`, `operations`, `hr`, `minimal`, or `dark` theme and use a dashboard or a printable report layout.
- Supply a custom HTML file with `{{TITLE}}`, `{{CONTENT}}`, and `{{SCRIPTS}}` placeholders. Preview query results
  before building. A failed section records its error while other sections can still render. Dashboard builds can
  write HTML, Excel workbooks, and CSV files. See the [sample dashboard spec](plugins/server/examples/daily-sales-dashboard.json),
  [finance report spec](plugins/server/examples/monthly-finance-report.json), and [HTML template](plugins/server/examples/custom-template.html).
- Save report specs under `RDS_HOME/reports/`. Run `--refresh <report-name>` for one report or `--refresh-all` for
  every saved spec. `get_refresh_schedule` supplies commands for Windows Task Scheduler and macOS or Linux cron.
  Scheduled jobs get settings from `refresh.env` or the user's environment and write their history to `logs/refresh.log`.
  The settings template leaves passwords and client secrets blank.
- Publish to a OneDrive-synced folder or upload directly to OneDrive or a SharePoint document library through
  Microsoft Graph. The direct option uses an Entra application with a tenant ID, client ID, and client secret.
  Refreshes replace files of the same name, so shared links keep pointing to the latest report. SharePoint commonly
  downloads HTML files. Publish the workbook alongside the dashboard for Excel for the web. See the
  [Microsoft 365 setup guide](plugins/server/docs/microsoft365-setup.md).

### Claude tools and skills

| Task | Tools included |
|---|---|
| Connection setup | `list_connections`, `test_connection`, `show_config` |
| Database exploration | `list_schemas`, `list_tables`, `describe_table`, `get_sample_data`, `search_columns` |
| Query and export | `run_query`, `export_query` |
| Dashboard design and build | `list_templates`, `preview_dashboard_spec`, `build_dashboard` |
| Saved reports | `save_report`, `list_reports`, `get_report`, `refresh_report`, `refresh_all_reports` |
| Publishing | `publish_file`, `test_microsoft365`, `list_published_files` |
| Scheduling and logs | `get_refresh_schedule`, `write_refresh_env_template`, `show_refresh_log` |

The Claude plugin adds the `build-dashboard`, `build-report`, `publish-and-schedule`, and `connect-database` skills.

### HANA Report Studio marketplace addition

- The repository marketplace also offers `hana-report-studio@dinesh-ai-academy` as a separate Claude plugin. It
  has its own Python engine, requirements, and proprietary license designation. The Desktop bundles listed below
  contain Report & Dashboard Studio.
- HANA Report Studio streams extracts from SAP HANA, SQLAlchemy sources, SQLite, Excel, or CSV into staged files.
  It builds formatted Excel workbooks and offline HTML dashboards, can split data across Excel sheets when it reaches
  Excel's row limit, and can reload dashboard data from an existing workbook. The refresh scripts support Windows
  Task Scheduler and macOS or Linux cron.
- The built-in templates cover Executive Sales, Store Performance, Category & Product Mix, Inventory Health,
  Customer & Loyalty, Promotion Effectiveness, and Generic Analytics. A custom template example includes the source
  HTML, slot mappings, and report spec. The eight skills cover project setup, data extraction, template selection,
  custom template import, workbook creation, dashboard rendering, Excel reuse, and daily refresh. See the
  [HANA Report Studio setup and examples](plugins/hana-report-studio/README.md).

### Desktop bundles and versioning

| Target | Version 1.0.0 file |
|---|---|
| Windows x64 | `dashboard-builder-1.0.0-windows.mcpb` |
| macOS Apple Silicon | `dashboard-builder-1.0.0-mac-arm.mcpb` |
| macOS Intel | `dashboard-builder-1.0.0-mac-intel.mcpb` |
| Linux x86-64 | `dashboard-builder-1.0.0-linux.mcpb` |

The local archive at `dist/1.0.0/` also includes `SHA256SUMS.txt` and a README for manual installation and builds.
The MCP server version sets the manifest version, bundle filenames, and archive directory. A repeat build verifies
existing bundles against `SHA256SUMS.txt` before reusing them. A new version gets its own `dist/<version>/` directory.

### Verification completed for 1.0.0

- All 25 offline tests passed, including SQLite query and write protection, report generation, local publication,
  scheduling commands, and extension manifest checks.
- All four archives passed SHA-256, archive integrity, manifest version, and architecture checks for the bundled
  Python variants. Each target was rerun individually and reused its verified archive.
- The Windows x64 archive was extracted and its launcher returned all 24 tools over MCP using the bundled dependencies.
  macOS and Linux validation covered the archives. Native execution on those platforms and installation through the
  Claude Desktop UI were outside the verification performed here.
- HANA Report Studio generated Excel and HTML from synthetic data for all seven built-in templates and the custom
  template example. A generated workbook also regenerated a dashboard. Live SAP HANA, Microsoft Graph publishing,
  and an unattended scheduled refresh remain unverified.
