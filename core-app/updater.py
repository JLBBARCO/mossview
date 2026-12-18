import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Callable, Optional
from urllib.request import Request, urlopen

from packaging.version import InvalidVersion, Version

try:
    from .logger import get_logger
except ImportError:
    from logger import get_logger


REPOSITORY = "jlbbarco/mossview"
REQUEST_TIMEOUT = 4
logger = get_logger(__name__)


def _parse_version(version: str) -> Version:
    cleaned = version.strip().lstrip("vV")
    try:
        return Version(cleaned)
    except InvalidVersion:
        # Older MossView beta tags appended a timestamp after the beta serial.
        match = re.fullmatch(
            r"(\d+\.\d+\.\d+)-(alpha|beta|rc)-(\d+(?:\.\d+)*)",
            cleaned,
            re.IGNORECASE,
        )
        if not match:
            raise
        base, channel, serial = match.groups()
        parts = serial.split(".")
        prefix = {"alpha": "a", "beta": "b", "rc": "rc"}[channel.lower()]
        normalized = f"{base}{prefix}{parts[0]}"
        if len(parts) > 1:
            normalized += "+" + ".".join(parts[1:])
        return Version(normalized)


def is_prerelease_version(version: str) -> bool:
    """Detecta o canal pela versão PEP 440."""
    return _parse_version(version).is_prerelease


def find_latest_update(
    current_version: str,
    timeout: float = REQUEST_TIMEOUT,
) -> Optional[dict]:
    """Consulta GitHub Releases e retorna a atualização mais recente compatível com o canal."""
    current = _parse_version(current_version)
    installed_beta = current.is_prerelease
    channel = "Beta" if installed_beta else "Estável"
    logger.info(
        "Verificando atualizações: versão local=%s, canal=%s",
        current_version,
        channel,
    )
    request = Request(
        f"https://api.github.com/repos/{REPOSITORY}/releases?per_page=100",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "MossView"},
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            releases = json.load(response)
    except (OSError, TimeoutError, ValueError):
        logger.exception("Falha na verificação de atualizações do GitHub")
        raise
    if not isinstance(releases, list):
        raise ValueError("Invalid GitHub releases response")

    available = []
    for release in releases:
        if not isinstance(release, dict) or release.get("draft"):
            continue
        if not installed_beta and release.get("prerelease"):
            continue
        tag = release.get("tag_name")
        if not isinstance(tag, str):
            continue
        try:
            _parse_version(tag)
        except InvalidVersion:
            continue
        available.append(release)

    if not available:
        logger.info("Nenhuma atualização compatível encontrada")
        return None

    latest = max(available, key=lambda release: _parse_version(release["tag_name"]))
    latest_version = _parse_version(latest["tag_name"])
    version = latest["tag_name"]
    if version.lower().startswith("v"):
        version = version[1:]
    logger.info(
        "Versão remota encontrada=%s, canal=%s",
        version,
        "Beta" if latest.get("prerelease") else "Estável",
    )
    if latest_version <= current:
        logger.info("Nenhuma versão remota mais recente encontrada")
        return None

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


def select_windows_asset(assets: list[dict]) -> Optional[dict]:
    """Localiza o instalador Windows publicado na release."""
    return next(
        (
            asset
            for asset in assets
            if str(asset.get("name", "")).lower().startswith("instalador_mossview")
            and str(asset.get("name", "")).lower().endswith(".exe")
        ),
        None,
    )


def download_update_asset(
    url: str,
    filename: str,
    dest_dir: Optional[Path] = None,
    progress_callback: Optional[Callable[[int, int], None]] = None,
    timeout: float = 15.0,
) -> Path:
    """Baixa o ativo da release para a pasta temporária do sistema com progresso em bytes."""
    target_dir = dest_dir or Path(tempfile.gettempdir())
    target_dir.mkdir(parents=True, exist_ok=True)
    final_path = target_dir / filename
    part_path = target_dir / f"{filename}.part"

    request = Request(url, headers={"User-Agent": "MossView"})
    logger.info("Iniciando download da atualização: %s", url)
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
    logger.info("Download concluído: %s", final_path)
    return final_path


def apply_update(downloaded_path: Path) -> bool:
    """Inicia o instalador silencioso e encerra o processo instalado."""
    if not getattr(sys, "frozen", False):
        logger.warning("Instalação ignorada em modo de desenvolvimento")
        return False
    if sys.platform != "win32":
        logger.warning("Instalação automática indisponível nesta plataforma")
        return False

    installer_path = downloaded_path.resolve()
    logger.info("Disparando instalador silencioso: %s", installer_path)
    subprocess.Popen(
        [
            str(installer_path),
            "/VERYSILENT",
            "/SUPPRESSMSGBOXES",
            "/NORESTART",
        ]
    )
    logger.info("Encerrando MossView para liberar os arquivos ao instalador")
    os._exit(0)
