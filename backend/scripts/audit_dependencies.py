"""Check installed application dependencies against OSV without sending application data.

Run after installing the project and its development dependencies.
"""
import importlib.metadata as metadata
import json
import sys
import tomllib
import urllib.request
from pathlib import Path

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name


def main() -> int:
    project = Path(__file__).resolve().parents[1] / "pyproject.toml"
    dependencies = tomllib.loads(project.read_text(encoding="utf-8"))["project"]["dependencies"]
    queue = [Requirement(item) for item in dependencies]
    seen = set()
    packages = {}
    while queue:
        requirement = queue.pop()
        name = canonicalize_name(requirement.name)
        key = (name, tuple(sorted(requirement.extras)))
        if key in seen:
            continue
        seen.add(key)
        distribution = metadata.distribution(name)
        if distribution.version not in requirement.specifier:
            raise RuntimeError(f"Installed {name} does not match the project requirements.")
        packages[name] = distribution.version
        for raw in distribution.requires or []:
            child = Requirement(raw)
            if child.marker and not any(
                child.marker.evaluate({"extra": extra}) for extra in ("", *requirement.extras)
            ):
                continue
            queue.append(child)

    items = sorted(packages.items())
    payload = {"queries": [
        {"package": {"name": name, "ecosystem": "PyPI"}, "version": version}
        for name, version in items
    ]}
    request = urllib.request.Request(
        "https://api.osv.dev/v1/querybatch",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        results = json.load(response)["results"]
    if len(results) != len(items):
        raise RuntimeError("Incomplete advisory response.")
    findings = 0
    for (name, version), result in zip(items, results):
        for advisory in result.get("vulns", []):
            print(name, version, advisory["id"])
            findings += 1
    print(f"Checked {len(items)} packages; found {findings} advisories.")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
