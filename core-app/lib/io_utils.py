# -*- coding: utf-8 -*-
"""
Utilitários de E/S segura (seleção explícita de arquivos .MOS + .JOB e
salvamento com fallback automático para Downloads em caso de PermissionError/OSError).
"""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys
from typing import Callable, Optional

try:
    from ..logger import get_logger
except ImportError:
    from logger import get_logger

logger = get_logger(__name__)


def get_downloads_dir() -> Path:
    """Retorna a pasta Downloads do usuário."""
    return Path.home() / "Downloads"


def get_app_data_dir() -> Path:
    """Retorna pasta gravável do usuário (%APPDATA%/MossView no Windows)."""
    appdata = os.environ.get("APPDATA")
    base = Path(appdata) if appdata else (Path.home() / ".local" / "share")
    return base / "MossView"


def is_protected_install_dir(target: Path) -> bool:
    """Verifica se `target` está dentro do diretório de instalação do executável."""
    if not getattr(sys, "frozen", False):
        return False
    try:
        install_dir = Path(sys.executable).resolve().parent
        resolved = target.resolve()
        return resolved == install_dir or install_dir in resolved.parents
    except OSError:
        return False


def find_matching_plt(mos_path: Path, job_path: Path) -> Optional[Path]:
    """Procura arquivo .PLT correspondente na pasta do .JOB ou do .MOS."""
    candidates: list[Path] = []
    for base in (job_path, mos_path):
        for ext in (".plt", ".PLT"):
            candidates.append(base.with_suffix(ext))
    for cand in candidates:
        if cand.is_file():
            return cand
    # Busca case-insensitive pelo stem do .job ou .mos na mesma pasta
    stems = {job_path.stem.lower(), mos_path.stem.lower()}
    for folder in {job_path.parent, mos_path.parent}:
        if not folder.is_dir():
            continue
        for entry in folder.iterdir():
            if entry.is_file() and entry.suffix.lower() == ".plt" and entry.stem.lower() in stems:
                return entry
    return None


def save_with_fallback(
    preferred_dir: Path,
    filename: str,
    writer: Callable[[Path], None],
) -> tuple[Path, bool]:
    """
    Tenta salvar `filename` em `preferred_dir`.
    Se `preferred_dir` estiver dentro da pasta de instalação ou ocorrer
    PermissionError/OSError, redireciona para ~/Downloads.
    Retorna (caminho_final, usou_fallback).
    """
    if is_protected_install_dir(preferred_dir):
        fallback_dir = get_downloads_dir()
        fallback_dir.mkdir(parents=True, exist_ok=True)
        fallback = fallback_dir / filename
        try:
            writer(fallback)
        except OSError:
            logger.exception("Falha ao salvar arquivo no fallback Downloads: %s", fallback)
            raise
        logger.warning(
            "Destino protegido; exportação redirecionada para Downloads: %s", fallback
        )
        return fallback, True

    primary = preferred_dir / filename
    try:
        preferred_dir.mkdir(parents=True, exist_ok=True)
        writer(primary)
        logger.info("Arquivo exportado: %s", primary)
        return primary, False
    except (PermissionError, OSError):
        logger.exception("Falha ao salvar %s; usando fallback Downloads", primary)
        fallback_dir = get_downloads_dir()
        fallback_dir.mkdir(parents=True, exist_ok=True)
        fallback = fallback_dir / filename
        try:
            writer(fallback)
        except OSError:
            logger.exception("Falha ao salvar arquivo no fallback Downloads: %s", fallback)
            raise
        logger.info("Arquivo exportado em fallback: %s", fallback)
        return fallback, True


def save_text_with_fallback(
    preferred_dir: Path, filename: str, content: str, encoding: str = "utf-8"
) -> tuple[Path, bool]:
    """Salva texto com fallback automático para ~/Downloads."""
    return save_with_fallback(
        preferred_dir,
        filename,
        lambda p: p.write_text(content, encoding=encoding),
    )


def pair_mos_and_job(paths: list[Path]) -> tuple[Optional[Path], Optional[Path]]:
    """Separa caminhos explícitos em (mos_path, job_path) pela extensão."""
    mos_path: Optional[Path] = None
    job_path: Optional[Path] = None
    for p in paths:
        ext = p.suffix.lower()
        if ext in (".mos", ".mcs") and mos_path is None:
            mos_path = p
        elif ext == ".job" and job_path is None:
            job_path = p
    return mos_path, job_path


def open_files_dialog_native(
    title: str = "Selecionar Arquivos Mössbauer (.MOS e .JOB)",
    initial_dir: Optional[Path] = None,
) -> list[Path]:
    """Abre seletor nativo com seleção múltipla para .MOS e .JOB."""
    import tkinter as tk
    from tkinter import filedialog

    temp_root = None
    try:
        if tk._default_root is None:
            temp_root = tk.Tk()
            temp_root.withdraw()
            temp_root.attributes("-topmost", True)

        default_dir = get_downloads_dir() if is_protected_install_dir(Path.cwd()) else Path.cwd()
        init_dir = str(initial_dir) if initial_dir and initial_dir.exists() else str(default_dir)
        selected = filedialog.askopenfilenames(
            title=title,
            initialdir=init_dir,
            filetypes=[
                ("Arquivos Mössbauer (*.mos;*.job)", "*.mos *.MOS *.job *.JOB *.mcs *.MCS"),
                ("Dados Mössbauer (*.mos;*.mcs)", "*.mos *.MOS *.mcs *.MCS"),
                ("Controle NORMOS (*.job)", "*.job *.JOB"),
                ("Todos os arquivos (*.*)", "*.*"),
            ],
        )
        return [Path(s) for s in selected if s]
    finally:
        if temp_root is not None:
            temp_root.destroy()


def open_single_file_dialog_native(
    title: str,
    filetypes: list[tuple[str, str]],
    initial_dir: Optional[Path] = None,
) -> Optional[Path]:
    """Abre seletor nativo de arquivo único para o arquivo complementar (.MOS ou .JOB)."""
    import tkinter as tk
    from tkinter import filedialog

    temp_root = None
    try:
        if tk._default_root is None:
            temp_root = tk.Tk()
            temp_root.withdraw()
            temp_root.attributes("-topmost", True)

        default_dir = get_downloads_dir() if is_protected_install_dir(Path.cwd()) else Path.cwd()
        init_dir = str(initial_dir) if initial_dir and initial_dir.exists() else str(default_dir)
        selected = filedialog.askopenfilename(
            title=title,
            initialdir=init_dir,
            filetypes=filetypes,
        )
        return Path(selected) if selected else None
    finally:
        if temp_root is not None:
            temp_root.destroy()


def open_in_system_file_manager(target_path: Path) -> None:
    """Abre a pasta do arquivo no gerenciador nativo do SO."""
    folder = target_path if target_path.is_dir() else target_path.parent
    if not folder.exists():
        folder = Path.cwd()
    if sys.platform.startswith("win"):
        if target_path.is_file():
            subprocess.Popen(["explorer", "/select,", str(target_path.resolve())])
        else:
            os.startfile(str(folder.resolve()))  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(folder.resolve())])
    else:
        subprocess.Popen(["xdg-open", str(folder.resolve())])
