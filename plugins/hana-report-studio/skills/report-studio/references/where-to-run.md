# Where the pipeline runs, and how data stays out of the chat

The engine is plain Python. It must run somewhere that can (a) reach the data source and (b) write the outputs.

| Place | Reaches HANA? | Use it for |
|---|---|---|
| **User's Windows PC** (`setup.cmd`, `refresh.cmd`, Task Scheduler) | Yes - same network/VPN as their SAP GUI / HANA Studio | Production runs and the daily refresh. Recommended. |
| **device_bash** (Linux VM on the user's machine, project folder mounted under `$HOME/mnt/`) | Only if the account's network policy allows direct database ports | In-session runs when it works; always fine for Excel/CSV/demo sources |
| **Cloud workspace** (Bash) | No (allow-listed HTTP only) | Prototyping templates and bindings with the demo DB or an attached Excel/CSV; then copy results to the user's folder |

## Decision procedure
1. Project folder lives in a folder the user connected (ideally OneDrive-synced so outputs are shareable).
2. In `device_bash`: `cd "$HOME/mnt/<folder>/<project>" && python3 -m pip install --user -q -r requirements.txt`
   then `python3 engine/hrs_cli.py test-connection report.yaml`.
   - Success → run `extract`/`refresh` there (use `timeout_ms` 180000; for long extracts run in the background with
     `nohup python3 engine/hrs_cli.py refresh report.yaml --quiet > logs/session.log 2>&1 &` and poll
     `logs/last_run.json` / `tail logs/refresh.log`).
   - Network error (name resolution / unreachable) → do not retry other routes. Ask the user to double-click
     `setup.cmd` once, then `refresh.cmd`, and tell you when it finished. Then read `logs/last_run.json` and the
     outputs from the connected folder.
3. Never pull bulk data through the HANA MCP tools (`run_query` + `query_next_page`) or paste rows into the chat.

## What the HANA MCP tools ARE for (SAP_HANA_Analyst / hana-cli)
- Discovery: `list_schemas`, `search_tables`, `search_columns`, `list_calculation_views`, `describe_table`,
  `describe_view`, `get_ddl`, `list_foreign_keys`.
- Sizing: `get_table_stats`, `get_partition_info`, `get_column_stats` → decide the aggregation grain.
- Sampling: `get_sample_data` (≤ 20 rows) to confirm codes, date formats, units.
- Validation: `run_query` for one aggregated control total (e.g. `SELECT SUM(NETWR), COUNT(*) ... WHERE FKDAT >= ...`)
  to reconcile with the extract's numbers, and `explain_plan` for heavy SQL.
If `clearquery:hana-analyst` is available, follow its safety rules for anything you run interactively.

## Credentials (never in report.yaml, never in chat)
- Best: hdbuserstore key (needs the SAP HANA client): `hdbuserstore SET HRSKEY host:port USER` → `source.userstore_key: HRSKEY`.
- Or `.env` next to report.yaml (`HANA_HOST/PORT/USER`), with the password in Windows Credential Manager:
  `.venv\Scripts\python.exe engine\hrs_cli.py set-password <USER>` (prompts; nothing echoed).
- If the user pastes a password into the chat, do not repeat it or write it into any file; tell them to rotate it.
- Use a read-only reporting user with SELECT on the needed views only.
