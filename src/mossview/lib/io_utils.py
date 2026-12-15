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


def get_downloads_dir() -> Path:
    """Retorna a pasta Downloads do usuário."""
    return Path.home() / "Downloads"


def save_with_fallback(
    preferred_dir: Path,
    filename: str,
    writer: Callable[[Path], None],
) -> tuple[Path, bool]:
    """
    Tenta salvar `filename` em `preferred_dir`.
    Se ocorrer PermissionError ou OSError, redireciona para ~/Downloads.
    Retorna (caminho_final, usou_fallback).
    """
    primary = preferred_dir / filename
    try:
        preferred_dir.mkdir(parents=True, exist_ok=True)
        writer(primary)
        return primary, False
    except (PermissionError, OSError):
        fallback_dir = get_downloads_dir()
        fallback_dir.mkdir(parents=True, exist_ok=True)
        fallback = fallback_dir / filename
        writer(fallback)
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

        init_dir = str(initial_dir) if initial_dir and initial_dir.exists() else str(Path.cwd())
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

        init_dir = str(initial_dir) if initial_dir and initial_dir.exists() else str(Path.cwd())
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
