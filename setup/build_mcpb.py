# /// script
# requires-python = ">=3.11,<3.15"
# dependencies = []
# ///
"""Build and archive the Claude Desktop extension (.mcpb) from any supported build host.

Run from the project root:
  uv run setup/build_mcpb.py                   all release targets
  uv run setup/build_mcpb.py windows mac-arm   only those
Outputs are archived by version in dist/<version>/ alongside SHA256SUMS.txt.

How it works
  * uv downloads each target OS's compiled packages (--python-platform), so no Mac or Linux machine is needed.
  * One bundle works on every Python in PY_VERSIONS. The packages are fetched for each version; a package that is
    identical for all of them is stored once in server/lib, the others in server/lib-3.X. server/launch.py picks the
    folders that match the user's Python, so nobody has to install one exact version.
  * The tool list in the manifest is read from the server itself, so it can never drift from the code.
  * Every build is checked before it is archived (required files, icon size, no secrets, every Python version present).
    An existing bundle for the same version and target is reused after its checksum is verified.

Python packages from requirements.txt and the linked-dashboard browser assets go into the bundle. Other database drivers
(psycopg, pymssql, oracledb, and SAP's hdbcli + sqlalchemy-hana) are installed by the server on first use of that
database type. SAP's hdbcli is under the SAP Developer License Agreement, so each user fetches it themselves.

No .env and no passwords go into a bundle: each user types their own settings into Desktop's install form, and every
field is optional, so Install is never blocked: the server walks the user through anything that is missing.
"""
import hashlib
import importlib.metadata as md
import json
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SERVER_PLUGIN = ROOT / "plugins" / "server"
SERVER = SERVER_PLUGIN / "server" / "rds_mcp_server.py"
EXT = ROOT / "extension"
DIST = ROOT / "dist"
REQUIREMENTS = SERVER_PLUGIN / "requirements.txt"
PY_VERSIONS = ["3.11", "3.12", "3.13", "3.14"]  # 3.10 is end of life

# target -> (manifest platform, uv --python-platform, the Python command Desktop runs)
TARGETS = {
    "windows": ("win32", "x86_64-pc-windows-msvc", "python"),
    "mac-arm": ("darwin", "aarch64-apple-darwin", "python3"),
    "mac-intel": ("darwin", "x86_64-apple-darwin", "python3"),
    "linux": ("linux", "x86_64-manylinux2014", "python3"),
}
RELEASE_TARGETS = ("windows", "mac-arm", "linux")

# Brand and contact (public, from https://dineshaiacademy.com)
HOMEPAGE = "https://dineshaiacademy.com"
SUPPORT = "mailto:support@dineshaiacademy.com"
COFFEE_URL = "https://www.paypal.com/ncp/payment/BY5NCR57JDUTC"
PRIVACY = "https://dineshaiacademy.com/privacy-policy.html"
REPO = "https://github.com/dineshaiacademy/claude-dashboard-builder"
CONFIGURE_GUIDE = f"{REPO}/blob/main/extension/CONFIGURE.md"
CREDENTIAL_GUIDE = f"{REPO}/blob/main/plugins/server/docs/runtime-requirements.md#passwords-and-secrets"
USER_ENV = {"RDS_DB_TYPE": "db_type", "RDS_DB_HOST": "host", "RDS_DB_PORT": "port", "RDS_DB_NAME": "database",
            "RDS_DB_USER": "user", "RDS_DB_PASSWORD": "password", "RDS_DB_SCHEMA": "schema",
            "RDS_DB_ENCRYPT": "encrypt", "RDS_CONNECTIONS_FILE": "connections_file", "RDS_HOME": "home",
            "RDS_PUBLISH_TO": "publish_to", "RDS_M365_TENANT_ID": "m365_tenant_id",
            "RDS_M365_CLIENT_ID": "m365_client_id", "RDS_M365_CLIENT_SECRET": "m365_client_secret"}
AUTHOR = {"name": "Dinesh AI Academy", "email": "support@dineshaiacademy.com", "url": HOMEPAGE}
KEYWORDS = ["dashboard", "report", "sql", "sap-hana", "postgres", "sql-server", "mysql", "oracle", "onedrive",
            "sharepoint", "excel", "read-only", "mcp"]
FIXED_TIME = (2026, 1, 1, 0, 0, 0)  # zip timestamp: makes builds reproducible
SECRET_NAMES = (".env", "secrets", ".pem", ".key", "password")
SHEETJS_SHA256 = "0cb353f830d7288385492c83d277b058ddeac664ca51cf1393aa1fd3e2b70939"

m = re.search(r'^_VERSION[ \t]*=[ \t]*"(\d+\.\d+\.\d+)"', SERVER.read_text(encoding="utf-8"), re.M)
VERSION = m.group(1) if m else sys.exit("Cannot find _VERSION in rds_mcp_server.py")


def die(msg: str) -> None:
    sys.exit(f"BUILD STOPPED: {msg}")


def read_tools(uv: str) -> list[dict]:
    """Ask the server which tools it has (name + first line of the description)."""
    code = ("import asyncio, json, sys; sys.path.insert(0, sys.argv[1]); import rds_mcp_server as s; "
            "print(json.dumps([{'name': t.name, 'description': (t.description or '').strip().splitlines()[0]} "
            "for t in asyncio.run(s.mcp.list_tools())]))")
    out = subprocess.run(
        [uv, "run", "--no-project", "--python", sys.executable, "--with-requirements", str(REQUIREMENTS),
         "python", "-c", code, str(SERVER.parent)],
        capture_output=True, text=True, encoding="utf-8",
    )
    if out.returncode:
        die(f"could not read the tool list from the server:\n{out.stderr[-600:]}")
    tools = json.loads(out.stdout.strip().splitlines()[-1])
    if not tools:
        die("the server reports no tools")
    return tools


def field(kind: str, title: str, desc: str, **kw) -> dict:
    """Every field is optional: Install is never blocked, and the server guides the user if something is missing."""
    return {"type": kind, "title": title, "description": desc, "required": False, **kw}


def manifest(platform: str, command: str, tools: list[dict]) -> dict:
    env = {key: f"${{user_config.{name}}}" for key, name in USER_ENV.items()}
    return {
        "manifest_version": "0.3",
        "name": "dashboard-builder",
        "display_name": "Naya · Report & Dashboard Studio",
        "version": VERSION,
        "description": f"Build native Excel dashboards, linked HTML reports, and SQL exports with Naya. "
                       f"Optional OneDrive and SharePoint delivery. {len(tools)} tools. Ask 'Naya, how do I start?'",
        "long_description": (
            "**Naya**, the Report & Dashboard Studio assistant from Dinesh AI Academy, turns your database into "
            "finished reports: native Excel dashboards, linked HTML dashboards, charts, tables and CSV extracts. "
            "HTML dashboards come in seven ready-made themes (executive, sales, finance, "
            "operations, HR, minimal, dark) or use your own HTML template.\n\n"
            "## How to start\n\nOpen a new Claude Desktop chat and ask `Naya, what can you do? Show me an example "
            "prompt for an Excel dashboard from SAP HANA.` In Claude Code, run `/dashboard-builder:naya` for the "
            "skill menu or `/dashboard-builder:prompt-library` for copy-ready prompts.\n\n"
            f"## Configuration help\n\n[Open the Desktop setup guide]({CONFIGURE_GUIDE}) for field examples, "
            "credential options, and OneDrive or SharePoint setup. The bundle also includes CONFIGURE.md.\n\n"
            "**Any SQL database.** SAP HANA, PostgreSQL, SQL Server / Azure SQL, MySQL / MariaDB, Oracle and SQLite, "
            "or any SQLAlchemy URL. Add several named connections and mix them in one dashboard.\n\n"
            "**Read-only by design.** The server accepts a single SELECT or WITH statement, runs it in a read-only "
            "transaction where the database supports one, and rejects everything else. Use a read-only login.\n\n"
            "**Publish and refresh daily.** Save a report once; it re-runs on a schedule (Windows Task Scheduler, "
            "cron) and lands in a SharePoint library or OneDrive folder, through Microsoft Graph or your synced "
            "OneDrive folder.\n\n"
            "**Passwords and secrets.** You can enter a database password in Configure. Claude Desktop may show saved "
            "values as plain text under Advanced options → Environment variables. For SAP HANA, use the secure user "
            "store with `hdbuserstore -i SET HANA_REPORTS HOST:PORT USER` in PowerShell. For other databases, use "
            f"a connection file with `password_env` supplied by your secret manager. [Credential setup]({CREDENTIAL_GUIDE}).\n\n"
            "Needs Python 3.11 to 3.14 with pip. The first use of PostgreSQL, SQL Server, Oracle or SAP HANA "
            "downloads that driver once (SAP's hdbcli is under the SAP Developer License Agreement).\n\n"
            "Built by Dinesh AI Academy. MIT licensed: free for personal and commercial use.\n\n"
            f"If Report & Dashboard Studio saved you time, you can [buy us a coffee via PayPal]({COFFEE_URL}). "
            "Your support helps us fix bugs and test new releases."),
        "author": AUTHOR,
        "homepage": HOMEPAGE,
        "documentation": CONFIGURE_GUIDE,
        "support": SUPPORT,
        "privacy_policies": [PRIVACY],
        "license": "MIT",
        "keywords": KEYWORDS,
        "icon": "icon.png",
        "server": {
            "type": "python",
            "entry_point": "server/launch.py",
            "mcp_config": {"command": command, "args": ["${__dirname}/server/launch.py"], "env": env},
        },
        "tools": tools,
        "tools_generated": False,
        "user_config": {
            "db_type": field("string", "Database type",
                             "Start here. Enter one value: hana, postgres, sqlserver, mysql, mariadb, oracle or sqlite. "
                             f"Desktop setup guide: {CONFIGURE_GUIDE}"),
            "host": field("string", "Database host",
                          "Enter the hostname or IP address, such as db.company.com. Leave blank for SQLite."),
            "port": field("string", "Port", "Enter your server's SQL port if it differs from the default. "
                          "For Docker or an on-premises HANA system, use the SQL port reachable from this computer. "
                          "Leave blank for SQLite."),
            "database": field("string", "Database / service name",
                              "Enter the database name if needed, the Oracle service name, or the full path to the existing SQLite file."),
            "user": field("string", "Read-only user", "A login that can only SELECT. Never an admin user."),
            "password": field("string", "Database password",
                              "Optional. Claude Desktop may display this value as plain text under Advanced options "
                              "→ Environment variables. To keep it out of that panel, use More connections and leave "
                              "this blank. Ask Claude for steps for your database. For SAP HANA only, the PowerShell "
                              "command is hdbuserstore -i SET HANA_REPORTS HOST:PORT USER.", sensitive=True),
            "schema": field("string", "Default schema", "Optional, e.g. public, dbo, SALES."),
            "encrypt": field("boolean", "Use TLS encryption", "Keep on for cloud databases.", default=True),
            "connections_file": field("file", "More connections (connections.json)",
                                      "Choose a password-free connection file. Use a secure user-store alias for SAP "
                                      "HANA or password_env supplied by your secret manager for database login. "
                                      "See Passwords and secrets in the documentation."),
            "home": field("directory", "Working folder",
                          "Where report specs and output files are kept. Default: ReportDashboardStudio in your home."),
            "publish_to": field("string", "Default publish destination",
                                "Optional. Enter a local or synced OneDrive/SharePoint folder path. For direct Graph "
                                "delivery, enter a SharePoint library folder URL and complete the Microsoft 365 fields below. "
                                "Leave blank to keep reports in the working folder."),
            "m365_tenant_id": field("string", "Microsoft 365 tenant ID", "Only for upload through Microsoft Graph."),
            "m365_client_id": field("string", "Entra app (client) ID", "Only for upload through Microsoft Graph."),
            "m365_client_secret": field("string", "Entra app client secret",
                                        "Only for direct Microsoft Graph publishing. Claude Desktop may display this "
                                        "value as plain text under Advanced options → Environment variables. Use a "
                                        "OneDrive-synced folder to publish without entering a client secret.",
                                        sensitive=True),
        },
        "compatibility": {"platforms": [platform], "runtimes": {"python": ">=3.11"}},
    }


def notices(lib_dirs: list[Path]) -> str:
    """THIRD-PARTY-NOTICES.txt for the bundle: every package inside it, its version and license."""
    found = {}
    for d in md.distributions(path=[str(p) for p in lib_dirs]):
        meta = d.metadata
        lic = meta.get("License-Expression") or (meta.get("License") or "").splitlines()[0:1] or [""]
        lic = lic if isinstance(lic, str) else lic[0]
        if not lic or len(lic) > 60:  # long License fields hold the whole text: use the classifier instead
            lic = next((c.split("::")[-1].strip() for c in meta.get_all("Classifier", []) if "License ::" in c),
                       "see the package's own license file")
        found[(meta["Name"].lower(), meta["Version"])] = f"{meta['Name']:<28} {meta['Version']:<12} {lic}"
    head = ("Third-party software in this extension\n"
            "======================================\n"
            "Each package keeps its own license; its license file is in server/lib*/<package>.dist-info/.\n"
            "The extension's own code is MIT licensed (see LICENSE).\n\n")
    tail = ("\nDatabase drivers other than PyMySQL are NOT part of this file. They are downloaded from PyPI on first\n"
            "use: psycopg (LGPL-3.0), pymssql (LGPL-2.1), oracledb (Apache-2.0 / UPL), and SAP's hdbcli under the SAP\n"
            "Developer License Agreement with sqlalchemy-hana (Apache-2.0). SAP and SAP HANA are trademarks of SAP SE;\n"
            "this extension is not affiliated with SAP SE, Microsoft or Anthropic.\n")
    browser = "\nSheetJS CE                   0.20.3       Apache-2.0 (server/browser/LICENSE-sheetjs.txt)\n"
    return head + "\n".join(found[k] for k in sorted(found)) + browser + tail


def png_size(path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        die(f"{path.name} is not a PNG")
    return struct.unpack(">II", data[16:24])


def check(work: Path, mf: dict) -> None:
    """Refuse to ship a bundle that is incomplete or contains something it must not."""
    for need in ("manifest.json", "LICENSE", "README.md", "CONFIGURE.md", "THIRD-PARTY-NOTICES.txt", "icon.png",
                 "server/rds_mcp_server.py", "server/launch.py", "server/browser/dashboard-data.js",
                 "server/browser/xlsx.mini.min.js", "server/browser/LICENSE-sheetjs.txt"):
        if not (work / need).exists():
            die(f"{need} is missing from the bundle")
    if hashlib.sha256((work / "server/browser/xlsx.mini.min.js").read_bytes()).hexdigest() != SHEETJS_SHA256:
        die("SheetJS bytes differ from the pinned official browser build")
    for v in PY_VERSIONS:
        if not (work / "server" / f"lib-{v}").is_dir():
            die(f"server/lib-{v} is missing: Python {v} would not start")
    if png_size(work / "icon.png") != (512, 512):
        die("icon.png must be 512x512")
    for key in ("name", "version", "description", "author", "license", "icon", "tools", "user_config",
                "privacy_policies"):
        if not mf.get(key):
            die(f"manifest field '{key}' is empty")
    for secret in ("password", "m365_client_secret"):
        if not mf["user_config"][secret].get("sensitive"):
            die(f"the {secret} field must be marked sensitive")
    if any(f.get("required") for f in mf["user_config"].values()):
        die("a user_config field is required: that disables the Install button until it is filled in")
    for f in work.rglob("*"):
        low = f.relative_to(work).as_posix().lower()
        if f.is_file() and "/lib" not in low and any(s in low for s in SECRET_NAMES):
            die(f"{low} looks like a secret and must not be in the bundle")
    if any((work / "server").rglob("pyhdbcli*")):
        die("SAP's hdbcli must not be in the bundle (SAP license): the server installs it on first use")


def tree_hash(path: Path) -> str:
    h = hashlib.sha256()
    for f in ([path] if path.is_file() else sorted(p for p in path.rglob("*") if p.is_file())):
        h.update(f.relative_to(path.parent).as_posix().encode())
        h.update(f.read_bytes())
    return h.hexdigest()


def split_libs(per_version: dict[str, Path], server: Path) -> None:
    """Top-level packages identical for every Python version go once into server/lib; the rest (the compiled ones)
    go into server/lib-<version>. Splitting is per package, never inside one, so imports stay intact."""
    (server / "lib").mkdir()
    for v in per_version:
        (server / f"lib-{v}").mkdir()
    names = sorted({e.name for d in per_version.values() for e in d.iterdir()})
    for name in names:
        have = {v: d / name for v, d in per_version.items() if (d / name).exists()}
        same = len(have) == len(per_version) and len({tree_hash(p) for p in have.values()}) == 1
        for v, src in (have if not same else {"common": next(iter(have.values()))}).items():
            dst = server / ("lib" if v == "common" else f"lib-{v}") / name
            shutil.copytree(src, dst) if src.is_dir() else shutil.copy2(src, dst)


def build(uv: str, target: str, tools: list[dict], stage: Path, out: Path) -> None:
    platform, uv_platform, command = TARGETS[target]
    work = stage / target
    (work / "server").mkdir(parents=True)
    shutil.copy2(SERVER, work / "server" / SERVER.name)
    shutil.copytree(SERVER.parent / "browser", work / "server" / "browser")
    shutil.copytree(EXT / "screenshots", work / "screenshots")
    shutil.copy2(EXT / "launch.py", work / "server" / "launch.py")
    for src, dst in ((SERVER_PLUGIN / "LICENSE", "LICENSE"), (EXT / "README.md", "README.md"),
                     (EXT / "CONFIGURE.md", "CONFIGURE.md"),
                     (SERVER_PLUGIN / ".claude-plugin" / "icon.png", "icon.png")):
        shutil.copy2(src, work / dst)

    reqs = [ln.strip() for ln in REQUIREMENTS.read_text(encoding="utf-8").splitlines()
            if ln.strip() and not ln.startswith("#")]
    req_file = work / "requirements.bundle.txt"
    req_file.write_text("\n".join(reqs) + "\n", encoding="utf-8")
    per_version = {}
    for v in PY_VERSIONS:
        target_dir = work / f"_pkgs-{v}"
        subprocess.run([uv, "pip", "install", "--quiet", "--no-compile", "--only-binary", ":all:",
                        "--python-platform", uv_platform, "--python-version", v,
                        "-r", str(req_file), "--target", str(target_dir)], check=True)
        per_version[v] = target_dir
    req_file.unlink()
    split_libs(per_version, work / "server")
    for d in per_version.values():
        shutil.rmtree(d)

    mf = manifest(platform, command, tools)
    (work / "manifest.json").write_text(json.dumps(mf, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    lib_dirs = [work / "server" / n for n in ["lib", *(f"lib-{v}" for v in PY_VERSIONS)]]
    (work / "THIRD-PARTY-NOTICES.txt").write_text(notices(lib_dirs), encoding="utf-8")
    check(work, mf)

    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for f in sorted(work.rglob("*")):
            if f.is_file() and "__pycache__" not in f.parts:
                info = zipfile.ZipInfo(f.relative_to(work).as_posix(), FIXED_TIME)
                info.compress_type, info.external_attr = zipfile.ZIP_DEFLATED, 0o644 << 16
                z.writestr(info, f.read_bytes())
    shutil.rmtree(work)


def archive_checksums(release: Path) -> dict[str, str]:
    """Verify previously archived bundles before reusing or adding to a release."""
    index = release / "SHA256SUMS.txt"
    actual = {}
    for bundle in sorted(release.glob("*.mcpb")):
        with bundle.open("rb") as contents:
            actual[bundle.name] = hashlib.file_digest(contents, "sha256").hexdigest()
    expected = [f"{digest}  {name}" for name, digest in actual.items()]
    if (index.exists() or actual) and (not index.is_file() or index.read_text(encoding="utf-8").splitlines() != expected):
        die(f"archive does not match {index}. Restore the original bundles and checksums before rebuilding.")
    return actual


def build_release(uv: str, release: Path, wanted: list[str]) -> None:
    checksums = archive_checksums(release)
    planned = {target: f"dashboard-builder-{VERSION}-{target}.mcpb" for target in wanted}
    missing = {target: name for target, name in planned.items() if name not in checksums}
    for name in planned.values():
        if name in checksums:
            print(f"Already archived and verified: {release / name}")
    if not missing:
        return

    tools = read_tools(uv)
    print(f"Building version {VERSION} with {len(tools)} tools for Python {', '.join(PY_VERSIONS)}")
    failures = []
    with tempfile.TemporaryDirectory(prefix=".build-", dir=release) as directory:
        stage = Path(directory)
        for target, name in missing.items():
            print(f"Building {target} ...", flush=True)
            out = stage / name
            try:
                build(uv, target, tools, stage, out)
            except subprocess.CalledProcessError:
                failures.append(target)
                continue
            with out.open("rb") as contents:
                checksums[name] = hashlib.file_digest(contents, "sha256").hexdigest()
            index = stage / "SHA256SUMS.txt"
            index.write_text("".join(f"{checksums[key]}  {key}\n" for key in sorted(checksums)), encoding="utf-8")
            archived = release / name
            out.replace(archived)
            try:
                index.replace(release / index.name)
            except OSError:
                archived.replace(out)
                raise
            print(f"Archived {release / name}", flush=True)
    if failures:
        die(f"could not build {', '.join(failures)}")


def main(uv: str) -> None:
    wanted = sys.argv[1:] or list(RELEASE_TARGETS)
    unknown = [t for t in wanted if t not in TARGETS]
    if unknown:
        sys.exit(f"Unknown: {', '.join(unknown)}. Targets: {', '.join(TARGETS)}")
    release = DIST / VERSION
    release.mkdir(parents=True, exist_ok=True)
    lock = release / ".build.lock"
    try:
        lock.touch(exist_ok=False)
    except FileExistsError:
        die(f"a build already holds {lock}. Remove the lock only if that build has stopped.")
    try:
        build_release(uv, release, wanted)
    finally:
        lock.unlink()


if __name__ == "__main__":
    uv_executable = shutil.which("uv") or sys.exit("Install uv: https://docs.astral.sh/uv/getting-started/installation/")
    main(uv_executable)
