# GitHub release guide

Use this guide for each Report & Dashboard Studio release. Run the commands from the repository root in PowerShell.
You’ll need Git, GitHub CLI (`gh`), uv, and permission to publish releases. Run `gh auth status` before you start.

## 1. Pick the version and prepare the changelog

| Change | Version bump | Example |
|---|---|---|
| A fix that preserves existing behavior and interfaces | Patch | `1.0.0` → `1.0.1` |
| A feature that works with existing installs and report specs | Minor | `1.0.0` → `1.1.0` |
| An incompatible change to installation, report specs, tool inputs, or outputs | Major | `1.0.0` → `2.0.0` |

Use `MAJOR.MINOR.PATCH` in the project and `vMAJOR.MINOR.PATCH` for the Git tag. The MCPB builder currently expects
a numeric version. [Semantic Versioning specification](https://semver.org/spec/v2.0.0.html)

Update these three version fields together:

- [`plugins/server/server/rds_mcp_server.py`](../plugins/server/server/rds_mcp_server.py) for the MCP server and bundle builder.
- [`plugins/server/.claude-plugin/plugin.json`](../plugins/server/.claude-plugin/plugin.json) for the Claude plugin.
- [`.claude-plugin/marketplace.json`](../.claude-plugin/marketplace.json) for the `dashboard-builder` entry. HANA Report
  Studio has a separate version and release scope.

Move the relevant entries from **Unreleased** into the new version in [CHANGELOG.md](../CHANGELOG.md). Write the
details someone needs to upgrade and use the release. For a fix, describe the old behavior, what changed, and how it
was tested. For a feature, explain where to find it, what it does, and any configuration it needs. Record changes to
tool behavior, report specs, supported platforms, or credentials along with migration steps, known limitations, and
the exact downloads. Preserve older version entries.

### Examples of completed changelog entries

These are sample entries for future versions. Use the verification wording only after running the stated check.

- **Patch `1.0.1`** — Fixed CSV exports that shifted columns when a text field contained a comma or a line break.
  Exports keep the original field in a single column. Verified by exporting sample rows containing commas, quotes,
  and line breaks, then reading the CSV back and comparing the values.
- **Minor `1.1.0`** — Added an optional `freeze_first_column` setting to Excel report specs so row labels can stay
  visible when scrolling. Set it to `true` and refresh the report to use it. Existing specs keep their current
  behavior. Verified with an older spec and a new spec that enables the setting.
- **Major `2.0.0`** — Renamed the report spec field `publish_to` to `destination`. Before upgrading, rename the key
  in each saved spec and keep its existing value. Refresh one report manually to verify the destination before
  resuming the schedule. Verified with an existing spec converted to the new field and an older spec that receives
  a migration error.

For an actual release record, see [the v1.0.0 changelog entry](../CHANGELOG.md#100). The release template shows how
to pull the highlights, upgrade steps, and verified results from that entry into the GitHub notes.

Run candidate smoke tests before finalizing the changelog so you can record the checks and any limitations.
Prepare the GitHub notes from [RELEASE_TEMPLATE.md](RELEASE_TEMPLATE.md). Fill every placeholder, summarize the
changes users will notice, and link to the detailed version entry in `CHANGELOG.md` at the release tag.

## 2. Build from the exact release commit

Merge the reviewed changes into `main` using the repository's normal workflow. Check out that commit, make sure the
working tree is clean, and record the commit SHA for the tag. GitHub generates source archives from the entire tagged
tree. Review what will be distributed, including the separate HANA Report Studio plugin and its proprietary license
designation, before pushing a release tag. [GitHub source archives](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases)

Set the version you are releasing. Use the same PowerShell session for the remaining examples.

```powershell
$repo = 'dineshaiacademy/claude-dashboard-builder'
$version = '1.0.1'  # Replace with the version being released.
$tag = "v$version"
$dist = "dist/$version"

git fetch origin --tags
if ($LASTEXITCODE -ne 0) { throw 'Could not check remote branches and tags.' }
if (git status --porcelain) { throw 'Start from a clean checkout of the release commit.' }
if (git tag --list $tag) { throw "Tag $tag already exists. Inspect it before continuing." }
$commit = git rev-parse HEAD
git merge-base --is-ancestor $commit origin/main
if ($LASTEXITCODE -ne 0) { throw 'The release commit must be on origin/main.' }

uv run --no-project --with-requirements plugins/server/requirements.txt python -m unittest discover -s tests -v
if ($LASTEXITCODE -ne 0) { throw 'Tests failed.' }
uv run setup/build_mcpb.py
if ($LASTEXITCODE -ne 0) { throw 'The bundle build did not finish successfully.' }
```

The builder verifies and reuses existing files for the same version. Use existing bundles when you can confirm they
came from `$commit`. If that link is unclear for an unpublished version, build from a clean checkout of `$commit`
with an empty `dist/<version>/` output folder. Keep `dist/` outside Git and upload the bundles as release assets.

## 3. Check the files and run a smoke test

Check that the checksum file lists exactly the expected bundle names and that each hash matches its file. Change the
target list only for platforms supported by the release.

```powershell
$bundles = @('windows', 'mac-arm', 'linux') | ForEach-Object {
    "dashboard-builder-$version-$_.mcpb"
}
$checksumFile = Join-Path $dist 'SHA256SUMS.txt'
$checks = @{}
foreach ($line in Get-Content -LiteralPath $checksumFile -ErrorAction Stop) {
    if ($line -notmatch '^([0-9a-f]{64})  ([A-Za-z0-9.-]+\.mcpb)$') {
        throw "Invalid checksum line in $checksumFile"
    }
    $checks.Add($Matches[2], $Matches[1])
}
if (Compare-Object $bundles @($checks.Keys)) { throw 'The bundle list is incomplete or unexpected.' }
foreach ($bundle in $bundles) {
    $path = Join-Path $dist $bundle
    $hash = (Get-FileHash -LiteralPath $path -Algorithm SHA256 -ErrorAction Stop).Hash
    if ($hash -ne $checks[$bundle]) { throw "Checksum mismatch for $bundle" }
}
```

- Inspect each archive's `manifest.json`. Check that the ID is `dashboard-builder`, the version matches `$version`,
  and the platform and tool list are correct. Confirm that each bundle carries the native dependencies for its target.
- Smoke-test installation and upgrade in Claude Desktop on the platforms available to you. Start the extension,
  confirm the expected tools appear, then connect to the sample SQLite data and build an HTML dashboard or Excel
  report. Test live SAP HANA, Microsoft Graph publishing, or a scheduled refresh when the release changes that path
  and an environment is available. Confirm the final results match the changelog. If they differ, update the release
  commit and build and verify from that commit before tagging.

## 4. Push the tag and create a GitHub draft

Save the completed release notes to `dist/<version>/RELEASE_NOTES.md`. Include any platform limitations. An
annotated tag records the release commit. Pushing the tag starts **Verified release build**.

```powershell
$notes = Join-Path $dist 'RELEASE_NOTES.md'
if (!(Test-Path -LiteralPath $notes -PathType Leaf)) { throw 'Complete the release notes first.' }

git tag -a $tag $commit -m "Report & Dashboard Studio $tag"
if ($LASTEXITCODE -ne 0) { throw 'Could not create the tag.' }
git push origin "refs/tags/$tag"
if ($LASTEXITCODE -ne 0) { throw 'Could not push the tag.' }
```

Wait for **Verified release build** to succeed under **Actions**. If the tag push did not queue it, run
`gh workflow run release-build.yml --ref main -f "release_tag=$tag" --repo $repo`. The workflow checks out the tag
and records the exact source commit in its security report. Download the `dashboard-builder-v<version>`
artifact from the run for your tag. Extract it to a fresh folder, and set `$artifactDir` to that folder. Review
`SECURITY-SCAN.json` and the SBOMs. The release files come from that workflow run. `--verify-tag` makes GitHub CLI
require the pushed tag. [GitHub CLI release creation](https://cli.github.com/manual/gh_release_create)

```powershell
$artifactDir = (Resolve-Path -LiteralPath '<extracted workflow artifact folder>').Path
$assets = @($bundles | ForEach-Object { Join-Path $artifactDir $_ })
$assets += @(Get-ChildItem -LiteralPath $artifactDir -Filter '*.sbom.cdx.json' -File).FullName
$assets += (Join-Path $artifactDir 'SECURITY-SCAN.json'), (Join-Path $artifactDir 'SHA256SUMS.txt')
gh release create $tag @assets --repo $repo --verify-tag --draft `
    --title "Report & Dashboard Studio $tag" --notes-file $notes
if ($LASTEXITCODE -ne 0) { throw 'Check GitHub for a partial draft before retrying.' }
gh release view $tag --repo $repo --web
```

You can also use **Releases → Draft a new release** in GitHub. Select the pushed tag, paste the notes, and attach
the bundles, SBOMs, scan report, and `SHA256SUMS.txt`. Save the draft. Review the tag, notes, and assets before you
publish. If an upload was interrupted, resume from the existing draft and verify its assets. [GitHub release guide](https://docs.github.com/en/repositories/releasing-projects-on-github/managing-releases-in-a-repository)

## 5. Publish and verify the download

For a stable release that should become the default download, publish the reviewed draft and mark it **Latest**.
Use **Pre-release** for test builds that users should opt into. Where available, enable **release immutability** in
repository settings before publishing to protect the release tag and assets. [GitHub release immutability](https://docs.github.com/en/code-security/how-tos/secure-your-supply-chain/establish-provenance-and-integrity/prevent-release-changes)

```powershell
gh release edit $tag --repo $repo --draft=false --latest
if ($LASTEXITCODE -ne 0) { throw 'Publishing failed. Check the draft status on GitHub.' }
gh release view $tag --repo $repo --json url,tagName,isDraft,isPrerelease,assets
```

Open the public release page and check the intended tag, notes, and assets. Download a bundle and `SHA256SUMS.txt`
into a fresh folder and compare the hash. With release immutability enabled, `gh release verify <tag>` also checks
the release attestation, and `gh release verify-asset <tag> <file>` checks an individual download. [GitHub release verification](https://docs.github.com/en/code-security/how-tos/secure-your-supply-chain/secure-your-dependencies/verify-release-integrity)

If a published bundle needs a fix, keep the original tag and assets and publish a new patch version with the fix.
Update the old release notes with a link to the replacement and keep the previous known-good version available for
users who need to roll back.
