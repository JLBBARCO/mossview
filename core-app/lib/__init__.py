# -*- coding: utf-8 -*-
"""
MossView Core Library - Núcleo puro-Python compatível com NORMOS.
"""

from .normos import (
    JobParams,
    MosData,
    PltData,
    ProcessedSpectrum,
    parse_job,
    parse_mos,
    parse_plt,
    linear_resample,
    estimate_pfp,
    corrigir_e_processar_espectro,
    calculate_velocity_axis,
    solve_mossbauer_fit,
    analyze_and_process,
    format_res_report,
)
from .io_utils import (
    get_downloads_dir,
    get_app_data_dir,
    is_protected_install_dir,
    find_matching_plt,
    save_with_fallback,
    save_text_with_fallback,
    pair_mos_and_job,
    open_files_dialog_native,
    open_single_file_dialog_native,
    open_in_system_file_manager,
)
from .plotter import plot_spectrum

__all__ = [
    "JobParams",
    "MosData",
    "PltData",
    "ProcessedSpectrum",
    "parse_job",
    "parse_mos",
    "parse_plt",
    "linear_resample",
    "estimate_pfp",
    "corrigir_e_processar_espectro",
    "calculate_velocity_axis",
    "solve_mossbauer_fit",
    "analyze_and_process",
    "format_res_report",
    "get_downloads_dir",
    "get_app_data_dir",
    "is_protected_install_dir",
    "find_matching_plt",
    "save_with_fallback",
    "save_text_with_fallback",
    "pair_mos_and_job",
    "open_files_dialog_native",
    "open_single_file_dialog_native",
    "open_in_system_file_manager",
    "plot_spectrum",
]
