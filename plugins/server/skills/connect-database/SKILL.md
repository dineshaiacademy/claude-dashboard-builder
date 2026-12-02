---
name: connect-database
description: Set up, add or troubleshoot database connections for Report & Dashboard Studio (SAP HANA, PostgreSQL, SQL Server / Azure SQL, MySQL / MariaDB, Oracle, SQLite, any SQLAlchemy URL). Use when the connection fails, the user wants to add another database, or asks how to configure the plugin.
---

# Connect a database

1. Use `show_config` for the configured database and its `credential_setup` instructions. If the user is setting up
   a database type first, pass it to `show_config(database_type=...)`. Use `list_connections` for named connections.
   The tool results omit passwords. The Desktop **Advanced options → Environment variables** panel may display
   directly entered values as plain text. Give the matching setup steps and keep passwords out of chat.
2. `test_connection(connection)` — the error message already says the likely cause and fix; relay it plainly.

## Settings

Claude Desktop extension: **Settings → Extensions → Report & Dashboard Studio → Configure**.
Claude Code / Cowork plugin: environment variables `RDS_DB_TYPE`, `RDS_DB_HOST`, `RDS_DB_PORT`, `RDS_DB_NAME`,
`RDS_DB_USER`, `RDS_DB_PASSWORD`, `RDS_DB_SCHEMA` (or one `RDS_DB_URL`), then restart Claude.

| Type | Default port | Notes |
|---|---|---|
| `hana` | 443 | HANA Cloud SQL endpoint, no https://. Driver: SAP hdbcli (SAP license), installed on first use |
| `postgres` | 5432 | Also Supabase, Neon, Azure / AWS RDS PostgreSQL |
| `sqlserver` | 1433 | Also Azure SQL Database (user `name@server` not needed with pymssql) |
| `mysql` / `mariadb` | 3306 | Driver bundled |
| `oracle` | 1521 | `database` = service name (e.g. `XEPDB1`), thin mode, no Oracle client needed |
| `sqlite` | – | `database` = path to the file; `python examples/make_sample_db.py` from the plugin directory generates `examples/sample_sales.sqlite` |

## More than one database

Named connections go in `connections.json` (in the working folder, or the file set as *More connections*). Keep
passwords out of it: `password_env` names an environment variable that holds the password. Example:
`examples/connections.example.json`. Then use `"connection": "<name>"` in a spec or per section.

## Safety

Always a read-only login (e.g. `GRANT SELECT` only, or a read replica). The server additionally accepts only one
`SELECT`/`WITH` statement and runs it in a read-only transaction where the database supports that.
