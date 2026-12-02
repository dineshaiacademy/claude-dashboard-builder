r"""Offline tests (no database server needed; a temporary SQLite database is used). Run from the project root:

    uv run --no-project --with-requirements plugins/server/requirements.txt python -m unittest discover -s tests -v

They cover what must never break: the read-only SQL guard, building dashboards and reports end to end, destination
parsing for OneDrive / SharePoint, the tool list, the plugin files and the extension manifest.
"""
import asyncio
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "plugins" / "server"
EXAMPLES = PLUGIN / "examples"
TMP = Path(tempfile.mkdtemp(prefix="rds-test-"))
DB = TMP / "sample.sqlite"
subprocess.run([sys.executable, str(EXAMPLES / "make_sample_db.py"), str(DB)], check=True,
               capture_output=True)
os.environ.update({"RDS_HOME": str(TMP / "home"), "RDS_DB_TYPE": "sqlite", "RDS_DB_NAME": str(DB)})
for key in ("RDS_DB_URL", "RDS_CONNECTIONS_FILE", "RDS_PUBLISH_TO", "RDS_M365_TENANT_ID"):
    os.environ.pop(key, None)
sys.path.insert(0, str(PLUGIN / "server"))
sys.path.insert(0, str(ROOT / "setup"))

import build_mcpb  # noqa: E402
import audit_release  # noqa: E402
import rds_mcp_server as server  # noqa: E402
from mcp.server.mcpserver.exceptions import ToolError  # noqa: E402

SPEC = json.loads((EXAMPLES / "daily-sales-dashboard.json").read_text(encoding="utf-8"))
SPEC.pop("publish_to")


class ReadOnlyGuard(unittest.TestCase):
    def test_accepts_read_only_queries(self):
        for sql in ("SELECT 1", "select * from t;", "WITH a AS (SELECT 1) SELECT * FROM a",
                    "/* note */ SELECT 1", "-- note\nSELECT 1", "SELECT REPLACE(name, 'a', 'b') FROM t",
                    "SELECT 'DELETE; DROP' AS txt", 'SELECT "update_date" FROM t', "SELECT updated_at FROM t"):
            with self.subTest(sql=sql):
                self.assertIn(server._read_only_sql(sql).split()[0].upper(), ("SELECT", "WITH"))

    def test_rejects_everything_else(self):
        for sql in ("", "DELETE FROM t", "UPDATE t SET a = 1", "INSERT INTO t VALUES (1)", "DROP TABLE t",
                    "CREATE TABLE t (a INT)", "CALL p()", "EXEC sp_who", "TRUNCATE TABLE t", "SELECT 1; DROP TABLE t",
                    "SELECT 1;SELECT 2", "/* x */ DELETE FROM t", "SELECT * INTO t2 FROM t",
                    "SELECT * FROM t FOR UPDATE", "WITH d AS (DELETE FROM t RETURNING *) SELECT * FROM d",
                    "PRAGMA writable_schema = 1"):
            with self.subTest(sql=sql), self.assertRaises(ToolError):
                server._read_only_sql(sql)

    def test_database_rejects_writes_even_past_the_guard(self):
        engine, _ = server._engine("default")
        with engine.connect() as conn:
            conn.exec_driver_sql("PRAGMA query_only = ON")
            with self.assertRaises(Exception):
                conn.exec_driver_sql("DELETE FROM orders")


class Queries(unittest.TestCase):
    def test_connection_and_explore(self):
        self.assertTrue(server.test_connection()["ok"])
        self.assertIn("orders", server.list_tables()["tables"])
        cols = [c["name"] for c in server.describe_table("orders")["columns"]]
        self.assertIn("amount", cols)
        self.assertEqual(server.get_sample_data("orders", rows=3)["row_count"], 3)
        self.assertTrue(any(m["column"] == "amount" for m in server.search_columns("amo")["matches"]))

    def test_row_cap(self):
        out = server.run_query("SELECT * FROM orders", limit=10_000)
        self.assertEqual(out["row_count"], server.MAX_ROWS)
        self.assertTrue(out["truncated"])

    def test_export_formats(self):
        for fmt in ("xlsx", "csv", "html", "json"):
            with self.subTest(fmt=fmt):
                out = server.export_query("SELECT * FROM customers", "Customer list", fmt)
                self.assertTrue(Path(out["file"]).is_file())
                self.assertEqual(out["rows"], 120)

    def test_unknown_connection(self):
        with self.assertRaises(ToolError):
            server.run_query("SELECT 1", connection="nope")


class Dashboards(unittest.TestCase):
    def test_build_save_refresh(self):
        result = server.build_dashboard(SPEC, save=True)
        self.assertEqual(result["errors"], [])
        page = Path(result["files"][0]).read_text(encoding="utf-8")
        self.assertIn("<title>Daily Sales Dashboard</title>", page)
        self.assertIn(server.CHART_JS, page)
        self.assertEqual(page.count("<canvas"), 4)
        self.assertTrue(any(f.endswith(".xlsx") for f in result["files"]))
        self.assertIn("daily-sales-dashboard", [r["name"] for r in server.list_reports()["reports"]])
        self.assertEqual(server.refresh_report("daily-sales-dashboard", publish=False)["errors"], [])

    def test_html_is_escaped(self):
        spec = {"title": "<script>alert(1)</script>", "sections": [
            {"type": "table", "title": "t", "sql": "SELECT '<b>x</b>' AS v, '</script>' AS w"}]}
        page = Path(server.build_dashboard(spec, save=False)["files"][0]).read_text(encoding="utf-8")
        self.assertNotIn("<script>alert(1)</script>", page)
        self.assertNotIn("<b>x</b>", page)

    def test_every_theme_and_report_layout(self):
        for theme in server.THEMES:
            with self.subTest(theme=theme):
                spec = {"title": f"T {theme}", "theme": theme, "layout": "report", "sections": [
                    {"type": "kpi", "title": "n", "sql": "SELECT COUNT(*) FROM orders"},
                    {"type": "chart", "chart": "pie", "title": "s", "sql": "SELECT status, COUNT(*) FROM orders GROUP BY 1"}]}
                self.assertEqual(server.build_dashboard(spec, save=False)["errors"], [])

    def test_bad_specs_are_explained(self):
        for spec in ({}, {"title": "x", "sections": []}, {"title": "x", "sections": [{"type": "pivot"}]},
                     {"title": "x", "sections": [{"type": "kpi"}]},
                     {"title": "x", "sections": [{"type": "kpi", "sql": "DELETE FROM orders"}]},
                     {"title": "x", "theme": "neon", "sections": [{"type": "text", "text": "hi"}]}):
            with self.subTest(spec=spec), self.assertRaises(ToolError):
                server.preview_dashboard_spec(spec)

    def test_failing_section_does_not_stop_the_report(self):
        spec = {"title": "Partial", "sections": [{"type": "kpi", "title": "ok", "sql": "SELECT 1"},
                                                 {"type": "table", "title": "bad", "sql": "SELECT * FROM missing"}]}
        result = server.build_dashboard(spec, save=False)
        self.assertEqual(len(result["errors"]), 1)

    def test_custom_template(self):
        (server._home() / "templates" / "brand.html").write_text(
            (EXAMPLES / "custom-template.html").read_text(encoding="utf-8"), encoding="utf-8")
        spec = {"title": "Custom", "template": "brand", "sections": [{"type": "text", "text": "hello"}]}
        page = Path(server.build_dashboard(spec, save=False)["files"][0]).read_text(encoding="utf-8")
        self.assertIn("Your Company", page)
        self.assertNotIn("{{", page)


class Publishing(unittest.TestCase):
    def test_destinations(self):
        sp = server._parse_destination("https://contoso.sharepoint.com/sites/Finance/Shared%20Documents/Reports/Daily")
        self.assertEqual((sp["kind"], sp["site"], sp["library"], sp["folder"]),
                         ("sharepoint", "sites/Finance", "Shared Documents", "Reports/Daily"))
        od = server._parse_destination("https://contoso-my.sharepoint.com/personal/anu_contoso_com/Documents/R")
        self.assertEqual((od["site"], od["library"]), ("personal/anu_contoso_com", "Documents"))
        self.assertEqual(server._parse_destination("onedrive:anu@contoso.com/Reports/Daily"),
                         {"kind": "onedrive", "user": "anu@contoso.com", "folder": "Reports/Daily"})
        self.assertEqual(server._parse_destination(str(TMP / "sync"))["kind"], "folder")
        for bad in ("https://example.com/x", "https://contoso.sharepoint.com/", "onedrive:noone/Reports", ""):
            with self.subTest(bad=bad), self.assertRaises(ToolError):
                server._parse_destination(bad)

    def test_publish_to_synced_folder(self):
        out = server.export_query("SELECT 1 AS one", "tiny", "csv")
        res = server.publish_file(out["file"], str(TMP / "sync"))
        self.assertTrue(Path(res["copied_to"]).is_file())

    def test_graph_needs_settings(self):
        with self.assertRaises(ToolError):
            server._graph_token()

    def test_schedule(self):
        s = server.get_refresh_schedule("07:30", "daily sales")
        self.assertIn("/ST 07:30", s["windows"])
        self.assertIn("--refresh daily-sales", s["windows"])
        self.assertTrue(s["mac_linux_cron"].startswith("30 7 * * *"))
        with self.assertRaises(ToolError):
            server.get_refresh_schedule("25:00")

    def test_refresh_env_has_no_secrets(self):
        os.environ["RDS_DB_PASSWORD"] = "s3cret!"
        try:
            path = Path(server.write_refresh_env_template()["created"])
            self.assertNotIn("s3cret!", path.read_text(encoding="utf-8"))
        finally:
            os.environ.pop("RDS_DB_PASSWORD")


class Packaging(unittest.TestCase):
    def test_credential_setup_matches_database_type(self):
        examples = {"SAP HANA": "hdbuserstore -i SET", "PostgreSQL": "POSTGRES_REPORTS_PASSWORD",
                    "SQL Server": "SQLSERVER_REPORTS_PASSWORD", "mysql": "MYSQL_REPORTS_PASSWORD",
                    "mariadb": "MARIADB_REPORTS_PASSWORD", "oracle": "ORACLE_REPORTS_PASSWORD",
                    "sqlite": "local SQLite file path"}
        with patch.dict(os.environ, {"RDS_DB_PASSWORD": "test-credential-value"}):
            for database_type, expected in examples.items():
                with self.subTest(database_type=database_type):
                    summary = server.show_config(database_type)
                    self.assertIn(expected, " ".join(summary["credential_setup"]["steps"]))
                    self.assertNotIn("test-credential-value", json.dumps(summary))

    def test_credential_setup_uses_the_configured_connection(self):
        with patch.object(server, "_connections", return_value={
            "default": {"url": "hana://userkey=HANA_REPORTS"},
        }):
            summary = server.show_config()
        self.assertEqual(summary["credential_setup"]["database_type"], "hana")
        self.assertNotIn("hana://userkey=", json.dumps(summary["default_connection"]))

    def test_release_audit_reports_matches_and_blocks_release(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            name = f"dashboard-builder-{build_mcpb.VERSION}-windows.mcpb"
            with ZipFile(folder / name, "w") as bundle:
                bundle.writestr("manifest.json", json.dumps({"version": build_mcpb.VERSION,
                                                             "compatibility": {"platforms": ["win32"]}}))
                bundle.writestr("server/lib/example-1.0.dist-info/METADATA", "Name: Example\nVersion: 1.0\n")
            with patch.object(audit_release, "archive_checksums", return_value={name: "f" * 64}), \
                    patch.object(audit_release, "scan", return_value=[{"name": "example", "version": "1.0",
                                                                      "advisories": ["test-advisory"]}]) as scan:
                self.assertEqual(audit_release.audit(folder, ["windows"]), 1)
            scan.assert_called_once_with([("example", "1.0")])
            report = json.loads((folder / "SECURITY-SCAN.json").read_text(encoding="utf-8"))
            self.assertEqual(report["findings"][0]["advisories"], ["test-advisory"])

    def test_tool_list(self):
        names = [t.name for t in asyncio.run(server.mcp.list_tools())]
        self.assertEqual(len(names), 24)
        self.assertEqual(len(names), len(set(names)))
        doc_count = int(re.search(r"(\d+) tools", server.__doc__).group(1))
        self.assertEqual(doc_count, len(names))

    def test_versions_agree(self):
        plugin = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
        entry = next(entry for entry in market["plugins"] if entry["name"] == plugin["name"])
        self.assertEqual((ROOT / entry["source"]).resolve(), PLUGIN)
        self.assertEqual({build_mcpb.VERSION, server._VERSION, plugin["version"], entry["version"]},
                         {build_mcpb.VERSION})
        self.assertIn(f"## {build_mcpb.VERSION}", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"))

    def test_driver_pins_match_requirements(self):
        pins = {p for _, _, _, ps in server.DRIVERS.values() for p in ps}
        listed = {ln.strip() for ln in (PLUGIN / "requirements-drivers.txt").read_text(encoding="utf-8").splitlines()
                  if ln.strip() and not ln.startswith("#")}
        self.assertEqual(pins, listed)

    def test_skills_have_front_matter(self):
        skills = sorted((PLUGIN / "skills").glob("*/SKILL.md"))
        self.assertEqual(len(skills), 4)
        for s in skills:
            text = s.read_text(encoding="utf-8")
            self.assertTrue(text.startswith(f"---\nname: {s.parent.name}\ndescription: "), s)

    def test_plugin_mcp_config(self):
        cfg = json.loads((PLUGIN / ".mcp.json").read_text(encoding="utf-8"))["mcpServers"]["server"]
        self.assertIn("${CLAUDE_PLUGIN_ROOT}/server/rds_mcp_server.py", cfg["args"])
        self.assertEqual(set(cfg["env"]), set(build_mcpb.USER_ENV) | {"RDS_DB_URL"})

    def test_manifest(self):
        tools = [{"name": "t", "description": "d"}]
        mf = build_mcpb.manifest("win32", "python", tools)
        plugin = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(mf["name"], plugin["name"])
        self.assertTrue(mf["user_config"]["password"]["sensitive"])
        self.assertTrue(mf["user_config"]["m365_client_secret"]["sensitive"])
        for key in ("password", "m365_client_secret"):
            help_text = mf["user_config"][key]["description"]
            self.assertIn("plain text", help_text)
            self.assertIn("Environment variables", help_text)
        self.assertIn("hdbuserstore -i SET", mf["user_config"]["password"]["description"])
        self.assertIn(build_mcpb.CREDENTIAL_GUIDE, mf["long_description"])
        self.assertFalse(any(f["required"] for f in mf["user_config"].values()))
        env = mf["server"]["mcp_config"]["env"]
        self.assertTrue(all(v.startswith("${user_config.") for v in env.values()))
        self.assertEqual(set(env), set(server._ENV_KEYS) - {"RDS_DB_URL"})
        self.assertIn(build_mcpb.COFFEE_URL, mf["long_description"])

    def test_coffee_link_everywhere(self):
        for f in ("README.md", "extension/README.md", ".github/FUNDING.yml"):
            self.assertIn(build_mcpb.COFFEE_URL, (ROOT / f).read_text(encoding="utf-8"), f)  # Desktop: fields, not a URL


if __name__ == "__main__":
    unittest.main()
