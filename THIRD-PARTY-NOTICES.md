# Third-party software

The `dashboard-builder` plugin (Report & Dashboard Studio) and its Desktop extension use the [MIT License](plugins/server/LICENSE). Their Python dependencies retain their own licenses.

| Component | Version | License | Shipped in the .mcpb |
|---|---|---|---|
| [MCP Python SDK](https://pypi.org/project/mcp/) | 2.3.0 | MIT | Yes |
| [SQLAlchemy](https://pypi.org/project/SQLAlchemy/) | 2.1.9 | MIT | Yes |
| [openpyxl](https://pypi.org/project/openpyxl/) | 3.1.5 | MIT | Yes |
| [PyMySQL](https://pypi.org/project/PyMySQL/) | 1.2.4 | MIT | Yes |
| [psycopg](https://pypi.org/project/psycopg/) | 3.3.9 | LGPL-3.0 | No, installed on first PostgreSQL use |
| [pymssql](https://pypi.org/project/pymssql/) | 2.4.6 | LGPL-2.1 | No, installed on first SQL Server use |
| [python-oracledb](https://pypi.org/project/oracledb/) | 26.2.0 | Apache-2.0 / UPL-1.0 | No, installed on first Oracle use |
| [SAP HANA client for Python (hdbcli)](https://pypi.org/project/hdbcli/) | 2.30.32 | SAP Developer License Agreement | No, installed on first SAP HANA use |
| [sqlalchemy-hana](https://pypi.org/project/sqlalchemy-hana/) | 5.0.0 | Apache-2.0 | No, installed on first SAP HANA use |
| [Chart.js](https://www.chartjs.org/) | 4.4.1 | MIT | No, loaded by generated dashboards from cdnjs |
| [SheetJS Community Edition](https://docs.sheetjs.com/docs/getting-started/installation/standalone/) | 0.20.3 | Apache-2.0 | Yes, embedded in linked dashboards with Excel or CSV enabled |
| [Python](https://www.python.org/) | 3.11 to 3.14 | PSF License | No |

Each bundle includes `THIRD-PARTY-NOTICES.txt` with the versions and licenses of the packages it contains.

Report & Dashboard Studio vendors the [official SheetJS CE mini browser build](https://cdn.sheetjs.com/xlsx-0.20.3/package/dist/xlsx.mini.min.js) with SHA-256 `0cb353f830d7288385492c83d277b058ddeac664ca51cf1393aa1fd3e2b70939` and its [Apache 2.0 license](plugins/server/server/browser/LICENSE-sheetjs.txt).

SAP's `hdbcli` driver is downloaded on first use of an SAP HANA connection; SAP's license terms apply.

HANA Report Studio bundles its own [Chart.js license](plugins/hana-report-studio/skills/report-studio/engine/runtime/vendor/LICENSE-chartjs.md)
and [SheetJS license](plugins/hana-report-studio/skills/report-studio/engine/runtime/vendor/LICENSE-sheetjs.txt).

SAP and SAP HANA are trademarks of SAP SE. Microsoft, OneDrive, SharePoint, Excel and SQL Server are trademarks of the
Microsoft group of companies. Oracle and MySQL are trademarks of Oracle. PostgreSQL is a trademark of the PostgreSQL
Community Association.
