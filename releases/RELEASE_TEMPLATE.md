# Report & Dashboard Studio v{{VERSION}}

<!-- Replace {{VERSION}} with MAJOR.MINOR.PATCH. Copy the relevant entries from CHANGELOG.md. Include only the verified target bundles for this version. Remove this comment and the example section before publishing. -->

## What's changed

- {{USER_FACING_CHANGE}}

## Downloads

| Platform | Release asset |
|---|---|
| Windows x64 | `dashboard-builder-{{VERSION}}-windows.mcpb` |
| macOS Apple Silicon | `dashboard-builder-{{VERSION}}-mac-arm.mcpb` |
| macOS Intel | `dashboard-builder-{{VERSION}}-mac-intel.mcpb` |
| Linux x86-64 | `dashboard-builder-{{VERSION}}-linux.mcpb` |

Download the bundle for your platform and compare its SHA-256 hash with `SHA256SUMS.txt` in the release assets.
Review `SECURITY-SCAN.json` and the bundle's `.sbom.cdx.json`. Verify build provenance with
`gh attestation verify <bundle-file> --repo dineshaiacademy/claude-dashboard-builder`.

## Install or upgrade

In Claude Desktop, open **Settings → Desktop app → Manage** next to **Extensions**. Under **Advanced settings**,
select **Install Extension** and choose the `.mcpb` file for your machine. This version supports Python 3.11–3.14.

## Verification

- {{BUNDLE_CHECKS_COMPLETED}}
- {{PLATFORMS_RUN_AND_LIMITATIONS}}

<details>
<summary>Worked examples from v1.0.0</summary>

**What's changed**

- Build HTML dashboards or printable reports from saved specs. Reports can combine KPI comparisons, charts, and
  tables. A single report can use a different named database connection for each section.
- Export up to 50,000 query rows as Excel, CSV, HTML, or JSON. Interactive queries return up to 200 rows to Claude.

**Install or upgrade**

- If your marketplace still uses the old `server` plugin ID, install `dashboard-builder@dinesh-ai-academy`.
  In Claude Desktop, choose the new `.mcpb` and check the database and publishing settings before refreshing a report.
  Settings migration from the previous Desktop extension ID remains unverified.

**Verification**

- All four bundles passed checksum, archive integrity, and architecture checks. The Windows x64 launcher returned
  all 24 MCP tools. Verification on macOS and Linux covered the archives. Installation through the Claude Desktop UI
  remains unverified.

</details>
