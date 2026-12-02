# Security Policy

## Reporting a vulnerability

Please **do not** open a public issue for security problems.

Report vulnerabilities privately using GitHub's
**[Report a vulnerability](../../security/advisories/new)** button (Security tab),
or email **support@dineshaiacademy.com** with the subject `SECURITY: Report & Dashboard Studio`.

Please include:

- a description of the issue and its impact
- steps to reproduce
- the plugin/extension version, the database type, and your Claude app version / OS

We aim to acknowledge reports within **3 business days** and to share a fix
timeline after assessment.

## Supported versions

Only the **latest release** receives security fixes. Please keep the plugin updated.

## Intel Mac v1.0.0

The Intel Mac bundle includes `cryptography` 48.0.1, which is affected by
[CVE-2026-69247](https://github.com/advisories/GHSA-g6cj-pr64-35w5),
[CVE-2026-69248](https://github.com/advisories/GHSA-m2h6-j472-rp4c), and
[CVE-2026-69249](https://github.com/advisories/GHSA-jwv3-5hgf-82ww). Extension-level impact has not been verified.
Wait for a verified patched Intel build. Windows x64, Apple Silicon, and Linux x86-64 are the current release targets.

## Verify a download

Download bundles from the [official GitHub releases](https://github.com/dineshaiacademy/claude-dashboard-builder/releases)
and compare SHA-256 hashes with `SHA256SUMS.txt`. For releases built by the **Verified release build** workflow,
use `gh attestation verify <bundle-file> --repo dineshaiacademy/claude-dashboard-builder` to verify build provenance.
Read `SECURITY-SCAN.json` for the scan date, covered bundle hashes, and its scope. Each bundle also has a
`.sbom.cdx.json` file listing the Python package versions it contains.

## Handling of credentials

- Database and Microsoft 365 credentials are entered in Claude Desktop's extension settings or environment
  variables and stay on your machine. Nothing is sent to Dinesh AI Academy.
- Claude Desktop can display resolved environment variables in plaintext under **Advanced options**, including
  values marked sensitive. Use an external credential store when available, and clear the saved password field
  once the replacement connection is verified. Rotate credentials exposed in a screenshot or screen share.
  For SAP HANA, see the [SAP HANA user-store setup](plugins/server/docs/runtime-requirements.md#keep-a-hana-password-out-of-claude-desktop).
  [MCPB issue #244](https://github.com/modelcontextprotocol/mcpb/issues/244)
- The scheduled refresh reads `refresh.env` in your working folder. Keep it readable only by your user account, and
  never commit it (it is in `.gitignore`).
- Keep passwords out of `connections.json`: use `password_env` to reference an environment variable.
- Use a dedicated, least-privilege, read-only database user, and `Sites.Selected` for the Microsoft Graph app.
- Never post credentials, hostnames, SharePoint URLs or report output containing sensitive data in issues or
  discussions.
