import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Callable, Optional
from urllib.request import Request, urlopen


REPOSITORY = "jlbbarco/mossview"
REQUEST_TIMEOUT = 3
VERSION_PATTERN = re.compile(
    r"^(\d+)\.(\d+)\.(\d+)(?:(a|b|rc)(\d+)|-(alpha|beta|rc)(?:[.-]?([\d.]+))?)?$",
    re.IGNORECASE,
)


def is_prerelease_version(version: str) -> bool:
    """Retorna True se a versão possuir sufixo de pré-lançamento (-alpha, -beta, -rc, a/b/rc)."""
    cleaned = version.lstrip("vV").strip()
    match = VERSION_PATTERN.fullmatch(cleaned)
    if not match:
        return any(tag in cleaned.lower() for tag in ("-alpha", "-beta", "-rc"))
    return bool(match.group(4) or match.group(6))


def load_build_info(default_version: str) -> tuple[str, bool]:
    app_dir = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
    build_info = app_dir / "build_info.json"
    if not build_info.exists():
        version_file = app_dir / "version.txt"
        if not version_file.exists():
            version_file = Path(__file__).resolve().parent.parent / "version.txt"
        if not version_file.exists():
            return default_version, is_prerelease_version(default_version)

        version_key = (
            "pre-release" if is_prerelease_version(default_version) else "release"
        )
        versions = {}
        for line in version_file.read_text(encoding="utf-8").splitlines():
            key, separator, value = line.partition("=")
            if separator and key.strip() in {"release", "pre-release"}:
                versions[key.strip()] = value.strip()
        version = versions.get(version_key, default_version)
        return version, is_prerelease_version(version)

    data = json.loads(build_info.read_text(encoding="utf-8"))
    version = data.get("version")
    beta = data.get("beta")
    if not isinstance(version, str) or not isinstance(beta, bool):
        raise ValueError("Invalid build_info.json")
    return version, (beta or is_prerelease_version(version))


def _version_key(version: str) -> tuple[int, ...]:
    cleaned = version.strip()
    if cleaned.lower().startswith("v"):
        cleaned = cleaned[1:]
    match = VERSION_PATTERN.fullmatch(cleaned)
    if not match:
        raise ValueError(f"Unsupported version: {version}")

    major, minor, patch, pep_pre, pep_num, dash_pre, dash_num = match.groups()
    pre = (pep_pre or dash_pre or "").lower()
    pre_map = {"a": 0, "alpha": 0, "b": 1, "beta": 1, "rc": 2, "": 3}
    rank = pre_map[pre]

    raw_num = pep_num if pep_num is not None else (dash_num or "0")
    num_parts = tuple(int(part) for part in raw_num.split(".") if part.isdigit()) or (0,)
    return (int(major), int(minor), int(patch), rank, *num_parts)


def find_latest_update(
    current_version: str,
    beta: Optional[bool] = None,
    timeout: float = REQUEST_TIMEOUT,
) -> Optional[dict]:
    """Consulta GitHub Releases e retorna a atualização mais recente compatível com o canal."""
    include_prereleases = (
        is_prerelease_version(current_version) if beta is None else bool(beta)
    )
    request = Request(
        f"https://api.github.com/repos/{REPOSITORY}/releases?per_page=100",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "MossView"},
    )
    with urlopen(request, timeout=timeout) as response:
        releases = json.load(response)
    if not isinstance(releases, list):
        raise ValueError("Invalid GitHub releases response")

    available = []
    for release in releases:
        if not isinstance(release, dict) or release.get("draft"):
            continue
        if bool(release.get("prerelease")) != include_prereleases:
            continue
        tag = release.get("tag_name")
        if not isinstance(tag, str):
            continue
        try:
            _version_key(tag)
        except ValueError:
            continue
        available.append(release)

    if not available:
        return None

    latest = max(available, key=lambda release: _version_key(release["tag_name"]))
    if _version_key(latest["tag_name"]) <= _version_key(current_version):
        return None

    version = latest["tag_name"]
    if version.lower().startswith("v"):
        version = version[1:]

    assets = [
        {
            "name": asset.get("name", ""),
            "url": asset.get("browser_download_url", ""),
            "size": int(asset.get("size") or 0),
        }
        for asset in (latest.get("assets") or [])
        if isinstance(asset, dict) and asset.get("browser_download_url")
    ]
    return {
        "version": version,
        "url": latest["html_url"],
        "prerelease": bool(latest.get("prerelease")),
        "assets": assets,
    }


def is_installed_app() -> bool:
    """Detecta se o executável congelado está rodando como instalação (Inno Setup / Program Files)."""
    if not getattr(sys, "frozen", False):
        return False
    exe_dir = Path(sys.executable).resolve().parent
    if (exe_dir / "unins000.exe").exists():
        return True
    return "program files" in str(exe_dir).lower()


def select_windows_asset(
    assets: list[dict], installed: Optional[bool] = None
) -> Optional[dict]:
    """Seleciona o ativo Windows mais adequado (.exe instalador, .zip ou .exe portátil)."""
    if not assets:
        return None
    use_installer = is_installed_app() if installed is None else installed

    def _find(predicate: Callable[[str], bool]) -> Optional[dict]:
        for asset in assets:
            name = str(asset.get("name", "")).lower()
            if predicate(name):
                return asset
        return None

    if use_installer:
        return (
            _find(lambda n: n.endswith(".exe") and "setup" in n)
            or _find(lambda n: n.endswith(".zip") and "win" in n)
            or _find(lambda n: n.endswith(".zip"))
            or _find(lambda n: n.endswith(".exe") and "portable" in n)
        )
    return (
        _find(lambda n: n.endswith(".zip") and "win" in n)
        or _find(lambda n: n.endswith(".zip"))
        or _find(lambda n: n.endswith(".exe") and "portable" in n)
        or _find(lambda n: n.endswith(".exe"))
    )


def download_update_asset(
    url: str,
    filename: str,
    dest_dir: Optional[Path] = None,
    progress_callback: Optional[Callable[[int, int], None]] = None,
    timeout: float = 15.0,
) -> Path:
    """Baixa o ativo da release para a pasta temporária do sistema com progresso em bytes."""
    target_dir = dest_dir or (Path(tempfile.gettempdir()) / "mossview-update")
    target_dir.mkdir(parents=True, exist_ok=True)
    final_path = target_dir / filename
    part_path = target_dir / f"{filename}.part"

    request = Request(url, headers={"User-Agent": "MossView"})
    with urlopen(request, timeout=timeout) as response:
        total = int(response.headers.get("Content-Length") or 0)
        downloaded = 0
        with part_path.open("wb") as handle:
            while True:
                chunk = response.read(65536)
                if not chunk:
                    break
                handle.write(chunk)
                downloaded += len(chunk)
                if progress_callback is not None:
                    progress_callback(downloaded, total)

    part_path.replace(final_path)
    return final_path


def build_windows_update_script(
    downloaded_path: Path,
    exe_path: Path,
    pid: int,
    needs_elevation: bool = False,
) -> str:
    """Gera script .bat que aguarda o encerramento do PID atual e aplica a atualização no Windows."""
    dl = str(downloaded_path)
    exe = str(exe_path)
    install_dir = str(exe_path.parent)
    dl_dir = str(downloaded_path.parent)
    name_lower = downloaded_path.name.lower()

    if name_lower.endswith(".zip"):
        ps_cmd = (
            f"Expand-Archive -LiteralPath '{dl}' -DestinationPath '{install_dir}' -Force"
        )
        if needs_elevation:
            apply_cmd = (
                f'powershell -NoProfile -Command "Start-Process powershell -ArgumentList '
                f'\'-NoProfile -Command {ps_cmd}\' -Verb RunAs -Wait"'
            )
        else:
            apply_cmd = f'powershell -NoProfile -Command "{ps_cmd}"'
    elif "setup" in name_lower:
        if needs_elevation:
            apply_cmd = (
                f'powershell -NoProfile -Command "$p=Start-Process -FilePath \'{dl}\' '
                f'-ArgumentList \'/VERYSILENT\',\'/SUPPRESSMSGBOXES\',\'/NORESTART\' '
                f'-Verb RunAs -Wait -PassThru; exit $p.ExitCode"'
            )
        else:
            apply_cmd = (
                f'start /wait "" "{dl}" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART'
            )
    else:
        if needs_elevation:
            apply_cmd = (
                f'powershell -NoProfile -Command "Start-Process cmd -ArgumentList '
                f'\'/c move /y \\"{dl}\\" \\"{exe}\\"\' -Verb RunAs -Wait"'
            )
        else:
            apply_cmd = f'move /y "{dl}" "{exe}"'

    return "\r\n".join(
        [
            "@echo off",
            "setlocal",
            ":wait_pid",
            f'tasklist /FI "PID eq {pid}" 2>NUL | find /I "{pid}" >NUL',
            'if "%ERRORLEVEL%"=="0" (',
            "    timeout /t 1 /nobreak >NUL",
            "    goto wait_pid",
            ")",
            apply_cmd,
            "if errorlevel 1 goto update_failed",
            f'if not exist "{exe}" goto update_failed',
            f'if exist "{dl}" del /f /q "{dl}" >NUL 2>&1',
            f'rmdir /s /q "{dl_dir}" >NUL 2>&1',
            f'start "" /D "{install_dir}" "{exe}"',
            "goto update_done",
            ":update_failed",
            f'start "" /D "{install_dir}" "{exe}"',
            ":update_done",
            'del /f /q "%~f0" >NUL 2>&1',
            "",
        ]
    )


def apply_update(downloaded_path: Path) -> bool:
    """
    Aplica a atualização no Windows via script auxiliar fora do executável em uso.
    Retorna False em modo desenvolvimento (não frozen) para não sobrescrever o repositório Git.
    """
    if not getattr(sys, "frozen", False):
        return False
    if sys.platform != "win32":
        return False

    exe_path = Path(sys.executable).resolve()
    needs_elevation = "program files" in str(exe_path.parent).lower()
    pid = os.getpid()
    script_text = build_windows_update_script(
        downloaded_path=downloaded_path.resolve(),
        exe_path=exe_path,
        pid=pid,
        needs_elevation=needs_elevation,
    )
    bat_path = Path(tempfile.gettempdir()) / f"mossview-apply-update-{pid}.bat"
    bat_path.write_text(script_text, encoding="utf-8")

    flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(
        subprocess, "CREATE_NO_WINDOW", 0
    )
    subprocess.Popen(
        ["cmd.exe", "/c", str(bat_path)],
        creationflags=flags,
        close_fds=True,
    )
    return True
