import importlib.util
from pathlib import Path

import pytest


SCRIPT = Path(__file__).parents[1] / ".github" / "scripts" / "prepare_release.py"
SPEC = importlib.util.spec_from_file_location("prepare_release", SCRIPT)
prepare_release = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(prepare_release)


@pytest.mark.parametrize("duplicate_source", ["pypi", "tag"])
def test_existing_version_stops_without_updating_files(
    tmp_path, monkeypatch, duplicate_source
):
    version_file = tmp_path / "version.txt"
    pyproject = tmp_path / "pyproject.toml"
    version_file.write_text("release=1.0.2\npre-release=2.0.0-beta\n")
    pyproject.write_text('version = "1.0.2"\n')
    monkeypatch.setattr(
        prepare_release,
        "version_exists_on_pypi",
        lambda *_: duplicate_source == "pypi",
    )
    monkeypatch.setattr(
        prepare_release,
        "version_exists_as_tag",
        lambda *_: duplicate_source == "tag",
    )
    monkeypatch.setattr(
        "sys.argv",
        ["prepare_release.py", "main", str(version_file), str(pyproject)],
    )
    monkeypatch.setenv("GITHUB_OUTPUT", str(tmp_path / "github_output"))

    with pytest.raises(ValueError, match="already exists"):
        prepare_release.main()

    assert version_file.read_text() == "release=1.0.2\npre-release=2.0.0-beta\n"
    assert pyproject.read_text() == 'version = "1.0.2"\n'


def test_invalid_version_stops_before_existence_checks(tmp_path, monkeypatch):
    version_file = tmp_path / "version.txt"
    pyproject = tmp_path / "pyproject.toml"
    version_file.write_text("release=not-a-version\npre-release=2.0.0-beta\n")
    pyproject.write_text('version = "1.0.2"\n')
    monkeypatch.setattr(
        prepare_release,
        "version_exists_on_pypi",
        lambda *_: pytest.fail("must reject invalid versions before checking PyPI"),
    )
    monkeypatch.setattr(
        "sys.argv",
        ["prepare_release.py", "main", str(version_file), str(pyproject)],
    )

    with pytest.raises(ValueError, match="Invalid version"):
        prepare_release.main()


def test_beta_alias_is_normalized_to_a_valid_version(tmp_path, monkeypatch):
    version_file = tmp_path / "version.txt"
    pyproject = tmp_path / "pyproject.toml"
    output = tmp_path / "github_output"
    version_file.write_text("release=1.0.2\npre-release=2.0.0-beta\n")
    pyproject.write_text('version = "1.0.2"\n')
    monkeypatch.setattr(prepare_release, "version_exists_on_pypi", lambda *_: False)
    monkeypatch.setattr(prepare_release, "version_exists_as_tag", lambda *_: False)
    monkeypatch.setattr(
        "sys.argv",
        ["prepare_release.py", "beta", str(version_file), str(pyproject)],
    )
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))

    prepare_release.main()

    assert "pre-release=2.0.0b0" in version_file.read_text()
    assert 'version = "2.0.0b0"' in pyproject.read_text()
    assert "version=2.0.0b0" in output.read_text()
