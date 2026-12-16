import json
import re
import sys
from pathlib import Path
from urllib.request import Request, urlopen


REPOSITORY = "JLBBARCO/mossview"
VERSION_PATTERN = re.compile(
    r"^(\d+)\.(\d+)\.(\d+)(?:(a|b|rc)(\d+)|-beta(\d*))?$"
)


def load_build_info(default_version):
    build_info = Path(getattr(sys, "_MEIPASS", Path(__file__).parent)) / "build_info.json"
    if not build_info.exists():
        return default_version, False

    data = json.loads(build_info.read_text(encoding="utf-8"))
    version = data.get("version")
    beta = data.get("beta")
    if not isinstance(version, str) or not isinstance(beta, bool):
        raise ValueError("Invalid build_info.json")
    return version, beta


def _version_key(version):
    if version.startswith("v"):
        version = version[1:]
    match = VERSION_PATTERN.fullmatch(version)
    if not match:
        raise ValueError(f"Unsupported version: {version}")
    major, minor, patch, prerelease, number, beta_number = match.groups()
    if beta_number is not None:
        prerelease, number = "b", beta_number or "0"
    prerelease_rank = {"a": 0, "b": 1, "rc": 2, None: 3}[prerelease]
    return int(major), int(minor), int(patch), prerelease_rank, int(number or 0)


def find_latest_update(current_version, beta):
    request = Request(
        f"https://api.github.com/repos/{REPOSITORY}/releases?per_page=100",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "MossView"},
    )
    with urlopen(request, timeout=5) as response:
        releases = json.load(response)
    if not isinstance(releases, list):
        raise ValueError("Invalid GitHub releases response")

    available = [
        release
        for release in releases
        if isinstance(release, dict)
        and not release.get("draft")
        and release.get("prerelease") is beta
    ]
    if not available:
        return None

    latest = max(available, key=lambda release: _version_key(release["tag_name"]))
    if _version_key(latest["tag_name"]) <= _version_key(current_version):
        return None
    version = latest["tag_name"]
    if version.startswith("v"):
        version = version[1:]
    return {
        "version": version,
        "url": latest["html_url"],
    }
