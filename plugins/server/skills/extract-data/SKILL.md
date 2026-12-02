---
name: extract-data
description: Query an existing read-only database connection and export the result to Excel, CSV, JSON, or printable HTML. Use for data extracts, delivering files to a folder or connector, or saving an extract for later refresh.
---

# Extract and deliver database data

1. Identify the business question, named connection, dates or filters, result granularity, format and destination. Use configured connections and ask only for decisions that affect the result. Check the actual tables and columns before writing SQL. Test a read-only query with `run_query`; use explicit aliases, and get a deterministic order when relevant. Check the row limit and never present an incomplete extract as complete.
2. For a single one-off dataset, use `export_query` for `xlsx`, `csv`, `json` or printable `html`. For several named datasets, multiple formats, or a file that must refresh, use `build_dashboard` project mode with one `table` section per dataset, an explicit `key`, and `outputs` set to the requested `xlsx`, `csv`, and/or `json`. Read [the project contract](../../docs/linked-report-projects.md) for spec and delivery details. For any other extension, use an available writer only if it can create and verify the real format. Otherwise name the formats available.
3. Build locally before sending to a shared destination. Use the exact approved folder. For a local or synced folder or configured Microsoft Graph delivery, verify the file receipt. For a connected app (including OneDrive or SharePoint), check that it can send the actual file and write to that folder. Send each file to the named folder, then verify the returned name or link. If the app cannot transfer the file, give the actual local path and mark delivery pending. Keep the chosen delivery route.
4. Report each file, the row count, destination, and any exclusions or limits. For a repeatable export, return the saved report name to `refresh-data`.
