---
name: automate-report
description: Orchestrate an end-to-end reporting pipeline that extracts read-only SQL data, adapts an HTML template, delivers the dashboard and data files, and sets up a verified daily refresh. Use for first-time setup or a complete recurring report workflow.
---

# Automate a reporting workflow

Start from the user's business question. If needed, confirm the named database connection, template, required exports, exact destination, audience, and daily run time with timezone. Reuse the existing connection. Default to a local draft until the delivery route and audience are approved.

Invoke the relevant skills with the Skill tool under the `dashboard-builder` namespace. If unavailable, read the sibling `SKILL.md` files from `${CLAUDE_SKILL_DIR}/..` and follow them.

1. **Plan the datasets.** Use `extract-data` for schema discovery, SQL checks and supported output formats. Use `excel-dashboard` for native Excel visuals or `link-template` when an HTML template drives dataset discovery. Build the requested outputs from one spec. Export intermediate data only when requested.
2. **Build and save one specification.** Use the same report name, prepared template, dataset keys, formats and delivery route throughout. Check for an existing report or `index.html` before replacing it. Validate the first render and data files locally before sending them.
3. **Deliver and test.** Use the selected local or synced folder, approved Graph destination, or connected app. Preserve `index.html` and its `data/` folder. Verify links, the live JSON, and the optional workbook or CSV files at the destination where possible.
4. **Enable refresh.** Use `refresh-data` to test a rerun, verify host credentials, and configure the authorized daily schedule. If publishing can only run in a connector session, finish the interactive delivery and clearly mark any later uploads as manual.

Finish with the saved report name, output and destination paths, validated datasets and row counts, a verified refresh status with time and timezone, and the exact pending action for any incomplete step. Distinguish a prepared schedule from a registered job and a registered job from a successful first run.
