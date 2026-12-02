"""Inventory and audit the actual Python packages in the release bundles."""

import argparse
import datetime as dt
from email.parser import BytesParser
import json
from pathlib import Path
import re
import sys
from urllib import request
from zipfile import ZipFile

from build_mcpb import RELEASE_TARGETS, TARGETS, VERSION, archive_checksums

OSV_URL = "https://api.osv.dev/v1/querybatch"


def inventory(path: Path, platform: str) -> list[tuple[str, str]]:
    packages = set()
    with ZipFile(path) as bundle:
        manifest = json.loads(bundle.read("manifest.json"))
        if manifest["version"] != VERSION or manifest["compatibility"]["platforms"] != [platform]:
            raise ValueError(f"Manifest version or platform does not match {path.name}")
        damaged = bundle.testzip()
        if damaged:
            raise ValueError(f"Invalid archive entry in {path.name}: {damaged}")
        for entry in bundle.namelist():
            if entry.endswith(".dist-info/METADATA"):
                fields = BytesParser().parsebytes(bundle.read(entry), headersonly=True)
                name = re.sub(r"[-_.]+", "-", fields["Name"].lower())
                packages.add((name, fields["Version"]))
    if not packages:
        raise ValueError(f"No Python package metadata in {path.name}")
    return sorted(packages)


def scan(packages: list[tuple[str, str]]) -> list[dict]:
    queries = [{"package": {"ecosystem": "PyPI", "name": name}, "version": version}
               for name, version in packages]
    req = request.Request(OSV_URL, data=json.dumps({"queries": queries}).encode(),
                          headers={"Content-Type": "application/json"})
    with request.urlopen(req, timeout=45) as response:
        results = json.load(response)["results"]
    if len(results) != len(packages):
        raise ValueError("OSV did not return a result for every package")
    return [{"name": name, "version": version, "advisories": [item["id"] for item in result["vulns"]]}
            for (name, version), result in zip(packages, results, strict=True) if result.get("vulns")]


def write_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def audit(release: Path, targets: list[str]) -> int:
    checksums = archive_checksums(release)
    expected = {f"dashboard-builder-{VERSION}-{target}.mcpb": TARGETS[target][0] for target in targets}
    if checksums.keys() != expected.keys():
        raise ValueError(f"Unexpected bundle set in {release}")
    inventories = {name: inventory(release / name, platform) for name, platform in expected.items()}
    packages = sorted({pair for items in inventories.values() for pair in items})
    findings = scan(packages)
    timestamp = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    for file, items in inventories.items():
        write_json(release / f"{Path(file).stem}.sbom.cdx.json", {
            "bomFormat": "CycloneDX", "specVersion": "1.6", "version": 1,
            "metadata": {"timestamp": timestamp, "component": {
                "type": "application", "name": file, "version": VERSION,
                "hashes": [{"alg": "SHA-256", "content": checksums[file]}],
            }},
            "components": [{"type": "library", "name": name, "version": version,
                            "purl": f"pkg:pypi/{name}@{version}"} for name, version in items],
        })
    write_json(release / "SECURITY-SCAN.json", {
        "scanned_at_utc": timestamp, "release": VERSION, "advisory_source": OSV_URL,
        "scope": "Python package versions present in the MCPB archives. Runtime-installed drivers, native libraries "
                 "inside wheels, browser assets, and first-party code are outside this package-version scan.",
        "distinct_package_versions_checked": len(packages),
        "bundles": [{"file": file, "sha256": checksums[file], "package_versions": len(items)}
                    for file, items in inventories.items()],
        "findings": findings,
    })
    if findings:
        for finding in findings:
            print(f"{finding['name']} {finding['version']}: {', '.join(finding['advisories'])}", file=sys.stderr)
        return 1
    print(f"OSV returned no advisory matches for {len(packages)} bundled Python package versions across {len(targets)} targets.")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", type=Path)
    parser.add_argument("targets", nargs="*", metavar="TARGET")
    args = parser.parse_args()
    if set(args.targets) - TARGETS.keys():
        parser.error(f"Targets must be one of: {', '.join(TARGETS)}")
    try:
        sys.exit(audit(args.release, args.targets or list(RELEASE_TARGETS)))
    except (OSError, ValueError, KeyError) as error:
        sys.exit(f"Release audit failed: {error}")
