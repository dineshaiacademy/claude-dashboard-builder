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

## Handling of credentials

- Database and Microsoft 365 credentials are entered in Claude Desktop's extension settings or environment
  variables and stay on your machine. Nothing is sent to Dinesh AI Academy.
- The scheduled refresh reads `refresh.env` in your working folder. Keep it readable only by your user account, and
  never commit it (it is in `.gitignore`).
- Keep passwords out of `connections.json`: use `password_env` to reference an environment variable.
- Use a dedicated, least-privilege, read-only database user, and `Sites.Selected` for the Microsoft Graph app.
- Never post credentials, hostnames, SharePoint URLs or report output containing sensitive data in issues or
  discussions.
