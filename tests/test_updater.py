import importlib.util
import io
import json
from pathlib import Path
import sys
from unittest.mock import patch


CORE_APP = Path(__file__).parents[1] / "core-app"
sys.path.insert(0, str(CORE_APP))
SPEC = importlib.util.spec_from_file_location(
    "mossview_updater", CORE_APP / "updater.py"
)
updater = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(updater)


def test_finds_latest_release_for_matching_channel():
    releases = [
        {
            "tag_name": "v1.4.0",
            "prerelease": False,
            "draft": False,
            "html_url": "https://github.com/jlbbarco/mossview/releases/tag/v1.4.0",
            "assets": [],
        },
        {
            "tag_name": "v1.5.0b2",
            "prerelease": True,
            "draft": False,
            "html_url": "https://github.com/jlbbarco/mossview/releases/tag/v1.5.0b2",
            "assets": [],
        },
        {
            "tag_name": "v1.5.0b1",
            "prerelease": True,
            "draft": False,
            "html_url": "https://github.com/jlbbarco/mossview/releases/tag/v1.5.0b1",
            "assets": [],
        },
        {
            "tag_name": "v9.0.0",
            "prerelease": False,
            "draft": True,
            "html_url": "https://github.com/jlbbarco/mossview/releases/tag/v9.0.0",
            "assets": [],
        },
    ]

    response = io.BytesIO(json.dumps(releases).encode())
    with patch.object(updater, "urlopen", return_value=response) as open_url:
        assert updater.find_latest_update("1.3.0") == {
            "version": "1.4.0",
            "url": releases[0]["html_url"],
            "prerelease": False,
            "assets": [],
        }
    request = open_url.call_args.args[0]
    assert request.get_header("Accept") == "application/vnd.github+json"
    assert open_url.call_args.kwargs["timeout"] == 4

    response = io.BytesIO(json.dumps(releases).encode())
    with patch.object(updater, "urlopen", return_value=response):
        assert updater.find_latest_update("1.4.0b1") == {
            "version": "1.5.0b2",
            "url": releases[1]["html_url"],
            "prerelease": True,
            "assets": [],
        }


def test_beta_channel_accepts_beta_and_stable_migration():
    releases = [
        {
            "tag_name": "v2.2.0",
            "prerelease": False,
            "draft": False,
            "html_url": "https://github.com/jlbbarco/mossview/releases/tag/v2.2.0",
        },
        {
            "tag_name": "v2.1.0-beta.2",
            "prerelease": True,
            "draft": False,
            "html_url": "https://github.com/jlbbarco/mossview/releases/tag/v2.1.0-beta.2",
        },
        {
            "tag_name": "v2.1.0-beta.1",
            "prerelease": True,
            "draft": False,
            "html_url": "https://github.com/jlbbarco/mossview/releases/tag/v2.1.0-beta.1",
            "assets": [],
        },
    ]
    response = io.BytesIO(json.dumps(releases).encode())
    with patch.object(updater, "urlopen", return_value=response):
        result = updater.find_latest_update("2.1.0-beta.1")
        assert result is not None
        assert result["version"] == "2.2.0"
        assert result["prerelease"] is False

    response = io.BytesIO(json.dumps(releases[1:]).encode())
    with patch.object(updater, "urlopen", return_value=response):
        result = updater.find_latest_update("2.1.0-beta.1")
        assert result is not None
        assert result["version"] == "2.1.0-beta.2"


def test_does_not_offer_same_or_newer_version():
    releases = [
        {
            "tag_name": "v1.5.0",
            "prerelease": False,
            "draft": False,
            "html_url": "https://github.com/jlbbarco/mossview/releases/tag/v1.5.0",
        }
    ]
    response = io.BytesIO(json.dumps(releases).encode())

    with patch.object(updater, "urlopen", return_value=response):
        assert updater.find_latest_update("1.5.0") is None

    response = io.BytesIO(json.dumps(releases).encode())
    with patch.object(updater, "urlopen", return_value=response):
        assert updater.find_latest_update("1.6.0") is None


def test_beta_alias_and_extended_prerelease_tags():
    releases = [
        {
            "tag_name": "v2.0.2-beta",
            "prerelease": True,
            "draft": False,
            "html_url": "https://github.com/jlbbarco/mossview/releases/tag/v2.0.2-beta",
        }
    ]
    response = io.BytesIO(json.dumps(releases).encode())

    with patch.object(updater, "urlopen", return_value=response):
        assert updater.find_latest_update("2.0.2-beta") is None

    assert updater.is_prerelease_version("2.0.3-beta-26.12.16.14.0") is True
    assert updater.is_prerelease_version("2.0.3-alpha.1") is True
    assert updater.is_prerelease_version("2.0.3-rc1") is True
    assert updater.is_prerelease_version("2.0.3") is False


def test_select_windows_asset_and_download(tmp_path):
    assets = [
        {"name": "MossView-Portable-Windows.exe", "url": "https://example.com/p.exe", "size": 10},
        {"name": "Instalador_MossView-2.0.4.exe", "url": "https://example.com/s.exe", "size": 20},
        {"name": "MossView-Portable-Windows.zip", "url": "https://example.com/p.zip", "size": 15},
    ]
    assert updater.select_windows_asset(assets)["name"] == "Instalador_MossView-2.0.4.exe"

    class _FakeResp(io.BytesIO):
        headers = {"Content-Length": "11"}

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    progress_calls = []
    with patch.object(updater, "urlopen", return_value=_FakeResp(b"hello world")):
        out = updater.download_update_asset(
            "https://example.com/p.zip",
            "p.zip",
            dest_dir=tmp_path,
            progress_callback=lambda d, t: progress_calls.append((d, t)),
        )
    assert out.read_bytes() == b"hello world"
    assert progress_calls == [(11, 11)]


def test_apply_update_uses_silent_installer_and_dev_mode_guard(tmp_path, monkeypatch):
    setup_path = tmp_path / "Instalador_MossView-2.0.4.exe"
    setup_path.write_text("", encoding="utf-8")
    monkeypatch.setattr(updater.sys, "frozen", False, raising=False)
    assert updater.apply_update(setup_path) is False

    calls = []
    monkeypatch.setattr(updater.sys, "frozen", True, raising=False)
    monkeypatch.setattr(updater.sys, "platform", "win32")
    monkeypatch.setattr(updater.subprocess, "Popen", lambda args: calls.append(args))
    monkeypatch.setattr(updater.os, "_exit", lambda code: calls.append(code))

    updater.apply_update(setup_path)
    assert calls == [
        [
            str(setup_path.resolve()),
            "/VERYSILENT",
            "/SUPPRESSMSGBOXES",
            "/NORESTART",
        ],
        0,
    ]
