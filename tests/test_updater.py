import importlib.util
import io
import json
from pathlib import Path

from unittest.mock import patch


SPEC = importlib.util.spec_from_file_location(
    "mossview_updater", Path(__file__).parents[1] / "core-app" / "updater.py"
)
updater = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(updater)


def test_finds_latest_release_for_matching_channel():
    releases = [
        {
            "tag_name": "v1.4.0",
            "prerelease": False,
            "draft": False,
            "html_url": "https://github.com/JLBBARCO/mossview/releases/tag/v1.4.0",
        },
        {
            "tag_name": "v1.5.0b2",
            "prerelease": True,
            "draft": False,
            "html_url": "https://github.com/JLBBARCO/mossview/releases/tag/v1.5.0b2",
        },
        {
            "tag_name": "v1.5.0b1",
            "prerelease": True,
            "draft": False,
            "html_url": "https://github.com/JLBBARCO/mossview/releases/tag/v1.5.0b1",
        },
    ]
    response = io.BytesIO(json.dumps(releases).encode())

    with patch.object(updater, "urlopen", return_value=response):
        assert updater.find_latest_update("1.4.0", beta=True) == {
            "version": "1.5.0b2",
            "url": releases[1]["html_url"],
        }

    response = io.BytesIO(json.dumps(releases).encode())
    with patch.object(updater, "urlopen", return_value=response):
        assert updater.find_latest_update("1.3.0", beta=False) == {
            "version": "1.4.0",
            "url": releases[0]["html_url"],
        }


def test_does_not_offer_same_or_newer_version():
    releases = [
        {
            "tag_name": "v1.5.0",
            "prerelease": False,
            "draft": False,
            "html_url": "https://github.com/JLBBARCO/mossview/releases/tag/v1.5.0",
        }
    ]
    response = io.BytesIO(json.dumps(releases).encode())

    with patch.object(updater, "urlopen", return_value=response):
        assert updater.find_latest_update("1.5.0", beta=False) is None

    response = io.BytesIO(json.dumps(releases).encode())
    with patch.object(updater, "urlopen", return_value=response):
        assert updater.find_latest_update("1.6.0", beta=False) is None


def test_beta_alias_matches_published_beta_tag():
    releases = [
        {
            "tag_name": "v2.0.2-beta",
            "prerelease": True,
            "draft": False,
            "html_url": "https://github.com/JLBBARCO/mossview/releases/tag/v2.0.2-beta",
        }
    ]
    response = io.BytesIO(json.dumps(releases).encode())

    with patch.object(updater, "urlopen", return_value=response):
        assert updater.find_latest_update("2.0.2-beta", beta=True) is None
