"""Prepare and publish workspace crates from the repository root."""

import json
import os
import re
import subprocess
import sys
from datetime import UTC, datetime
from graphlib import TopologicalSorter
from http.client import HTTPResponse
from pathlib import Path
from typing import TypedDict, cast
from urllib.error import HTTPError
from urllib.request import urlopen


class Dependency(TypedDict):
    name: str
    kind: str | None
    path: str | None


class Package(TypedDict):
    name: str
    version: str
    publish: list[str] | None
    manifest_path: str
    dependencies: list[Dependency]


class Release(TypedDict):
    name: str
    version: str
    changelog: str


class Plan(TypedDict):
    source_commit: str
    crates: list[Release]


def semver_key(version: str) -> tuple[tuple[int, ...], bool, list[tuple[bool, int, str]]]:
    # Cargo and the index supply valid SemVer. Build metadata never affects precedence.
    core, separator, pre = version.partition("+")[0].partition("-")
    identifiers = [(False, int(part), "") if part.isdigit() else (True, 0, part) for part in pre.split(".")]
    return tuple(map(int, core.split("."))), not separator, identifiers


def index_versions(name: str) -> list[str]:
    key = name.lower()
    if len(key) < 3:
        prefix = str(len(key))
    elif len(key) == 3:
        prefix = f"3/{key[0]}"
    else:
        prefix = f"{key[:2]}/{key[2:4]}"
    try:
        with cast(HTTPResponse, urlopen(f"https://index.crates.io/{prefix}/{key}", timeout=30)) as response:
            # Yanked versions are still published and cannot be overwritten.
            return [json.loads(line)["vers"] for line in response.read().splitlines()]
    except HTTPError as error:
        if error.code == 404:
            return []
        raise


def select_crates() -> list[Release]:
    metadata = subprocess.check_output(["cargo", "metadata", "--locked", "--format-version=1", "--no-deps"])
    packages = cast(list[Package], json.loads(metadata)["packages"])
    selected: dict[str, Package] = {}
    for package in packages:
        registries = package["publish"]
        if registries is not None and "crates-io" not in registries:
            continue
        name = package["name"]
        versions = index_versions(name)
        if not versions or semver_key(package["version"]) > max(map(semver_key, versions)):
            selected[name] = package

    graph = TopologicalSorter[str]()
    for name, package in selected.items():
        graph.add(
            name,
            *(
                dep["name"]
                for dep in package["dependencies"]
                if dep.get("path") and dep["kind"] != "dev" and dep["name"] in selected
            ),
        )

    releases: list[Release] = []
    for name in graph.static_order():
        package = selected[name]
        manifest = Path(package["manifest_path"]).relative_to(Path.cwd())
        releases.append(
            Release(name=name, version=package["version"], changelog=str(manifest.with_name("CHANGELOG.md")))
        )
    return releases


def release_notes(notes: str, version: str, date: str) -> str:
    heading = "## [Unreleased]"
    if len(re.findall(r"^## \[Unreleased\]$", notes, re.MULTILINE)) != 1:
        raise ValueError(f"Expected exactly one {heading} heading")
    if re.search(rf"^## \[{re.escape(version)}\](?:\s|$)", notes, re.MULTILINE):
        raise ValueError(f"Changelog already contains {version}")
    return re.sub(r"^## \[Unreleased\]$", f"{heading}\n\n## [{version}] - {date}", notes, flags=re.MULTILINE)


def prepare(directory: Path) -> None:
    if subprocess.check_output(["git", "status", "--porcelain"]):
        raise RuntimeError("Release preparation requires a clean checkout")
    releases = select_crates()
    if releases:
        directory.mkdir(parents=True, exist_ok=True)
        date = datetime.now(UTC).date().isoformat()
        paths: list[str] = []
        for release in releases:
            path = Path(release["changelog"])
            _ = path.write_text(release_notes(path.read_text(), release["version"], date))
            paths.append(str(path))
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
        plan = Plan(source_commit=commit, crates=releases)
        _ = (directory / "plan.json").write_text(json.dumps(plan, indent=2) + "\n")
        _ = (directory / "changelogs.patch").write_bytes(subprocess.check_output(["git", "diff", "--binary", "--", *paths]))
    else:
        print("No new crate versions to publish.")
    with Path(os.environ["GITHUB_OUTPUT"]).open("a") as output:
        print(f"selected={str(bool(releases)).lower()}", file=output)


def publish(directory: Path) -> None:
    plan = cast(Plan, json.loads((directory / "plan.json").read_text()))
    with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a") as summary:
        print(f"Publishing from {plan['source_commit']}", file=summary, flush=True)
        for release in plan["crates"]:
            name = release["name"]
            _ = subprocess.run(
                ["cargo", "publish", "--locked", "--allow-dirty", "--registry", "crates-io", "-p", name], check=True
            )
            print(f"- Published {name} {release['version']}", file=summary, flush=True)

    paths = [release["changelog"] for release in plan["crates"]]
    _ = subprocess.run(["git", "add", "--", *paths], check=True)
    _ = subprocess.run(
        [
            "git",
            "-c",
            "user.name=github-actions[bot]",
            "-c",
            "user.email=41898282+github-actions[bot]@users.noreply.github.com",
            "commit",
            "-m",
            "Next cycle",
            "--",
            *paths,
        ],
        check=True,
    )
    _ = subprocess.run(["git", "push", "origin", f"HEAD:{os.environ['GITHUB_REF']}"], check=True)


if __name__ == "__main__":
    directory = Path(os.environ["RUNNER_TEMP"]) / "netseek-release"
    match sys.argv[1:]:
        case ["prepare"]:
            prepare(directory)
        case ["publish"]:
            publish(directory)
        case _:
            sys.exit("Usage: publish.py {prepare|publish}")
