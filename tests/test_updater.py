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
    ]
    response = io.BytesIO(json.dumps(releases).encode())

    with patch.object(updater, "urlopen", return_value=response):
        assert updater.find_latest_update("1.4.0", beta=True) == {
            "version": "1.5.0b2",
            "url": releases[1]["html_url"],
            "prerelease": True,
            "assets": [],
        }

    response = io.BytesIO(json.dumps(releases).encode())
    with patch.object(updater, "urlopen", return_value=response):
        assert updater.find_latest_update("1.3.0", beta=False) == {
            "version": "1.4.0",
            "url": releases[0]["html_url"],
            "prerelease": False,
            "assets": [],
        }


def test_beta_channel_only_checks_prereleases():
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
        assert result["version"] == "2.1.0-beta.2"
        assert result["prerelease"] is True

    response = io.BytesIO(json.dumps(releases[:1]).encode())
    with patch.object(updater, "urlopen", return_value=response):
        assert updater.find_latest_update("2.1.0-beta.1") is None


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
        assert updater.find_latest_update("1.5.0", beta=False) is None

    response = io.BytesIO(json.dumps(releases).encode())
    with patch.object(updater, "urlopen", return_value=response):
        assert updater.find_latest_update("1.6.0", beta=False) is None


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
        assert updater.find_latest_update("2.0.2-beta", beta=True) is None

    assert updater.is_prerelease_version("2.0.3-beta-26.12.16.14.0") is True
    assert updater.is_prerelease_version("2.0.3-alpha.1") is True
    assert updater.is_prerelease_version("2.0.3-rc1") is True
    assert updater.is_prerelease_version("2.0.3") is False


def test_load_build_info_uses_canonical_version_file(tmp_path, monkeypatch):
    (tmp_path / "version.txt").write_text(
        "release=2.1.0\npre-release=2.1.0-beta.1\n", encoding="utf-8"
    )
    monkeypatch.setattr(updater.sys, "_MEIPASS", str(tmp_path), raising=False)

    assert updater.load_build_info("2.0.3") == ("2.1.0", False)
    assert updater.load_build_info("2.0.3-beta") == ("2.1.0-beta.1", True)


def test_select_windows_asset_and_download(tmp_path):
    assets = [
        {"name": "MossView-Portable-Windows.exe", "url": "https://example.com/p.exe", "size": 10},
        {"name": "MossView-Setup-2.0.4.exe", "url": "https://example.com/s.exe", "size": 20},
        {"name": "MossView-Portable-Windows.zip", "url": "https://example.com/p.zip", "size": 15},
    ]
    assert updater.select_windows_asset(assets, installed=True)["name"] == "MossView-Setup-2.0.4.exe"
    assert updater.select_windows_asset(assets, installed=False)["name"] == "MossView-Portable-Windows.zip"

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


def test_build_windows_update_script_and_dev_mode_guard(tmp_path):
    exe_path = Path(r"C:\Program Files\MossView\MossView.exe")
    setup_path = tmp_path / "MossView-Setup-2.0.4.exe"
    script = updater.build_windows_update_script(
        setup_path, exe_path, pid=4321, needs_elevation=True
    )
    assert "4321" in script
    assert "/VERYSILENT" in script
    assert "-Verb RunAs" in script
    assert "-PassThru" in script
    assert f'start "" /D "{exe_path.parent}" "{exe_path}"' in script
    assert "if errorlevel 1 goto update_failed" in script
    assert str(exe_path) in script

    portable_path = tmp_path / "MossView-Portable-Windows.exe"
    portable_script = updater.build_windows_update_script(
        portable_path, exe_path, pid=4321, needs_elevation=False
    )
    assert f'move /y "{portable_path}" "{exe_path}"' in portable_script
    assert f'start "" /D "{exe_path.parent}" "{exe_path}"' in portable_script

    zip_path = tmp_path / "MossView-Portable-Windows.zip"
    zip_script = updater.build_windows_update_script(
        zip_path, Path(r"D:\Portable\mossview.exe"), pid=999, needs_elevation=False
    )
    assert "Expand-Archive" in zip_script
    assert "999" in zip_script

    # Em modo desenvolvimento (não frozen), nunca substitui executáveis
    assert updater.apply_update(setup_path) is False
