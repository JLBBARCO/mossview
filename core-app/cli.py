#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MossView CLI - Interface de Linha de Comando para Análise e Visualização Mössbauer.
Uso: mossview <caminho.mos> <caminho.job>
"""

import argparse
from pathlib import Path
import sys
import threading

# Suporte a execução direta do script (ex: python core-app/cli.py)
if __package__ is None or __package__ == "":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from __init__ import __version__
    from updater import find_latest_update, load_build_info
    from lib import (
        analyze_and_process,
        find_matching_plt,
        format_res_report,
        pair_mos_and_job,
        plot_spectrum,
        save_text_with_fallback,
        save_with_fallback,
    )
else:
    from . import __version__
    from .updater import find_latest_update, load_build_info
    from .lib import (
        analyze_and_process,
        find_matching_plt,
        format_res_report,
        pair_mos_and_job,
        plot_spectrum,
        save_text_with_fallback,
        save_with_fallback,
    )


def run_cli(mos_path: Path, job_path: Path, *, dpi: int = 150) -> int:
    """
    Executa processamento automático não-interativo:
    1. Gera gráfico bruto em <nome-do-mos>.png (com fallback para Downloads).
    2. Se detectar necessidade de correção, gera <nome-do-mos>.res e
       <nome-do-mos>-correctly.png (com fallback para Downloads).
    """
    import matplotlib

    matplotlib.use("Agg")

    if not mos_path.exists():
        raise FileNotFoundError(f"Arquivo .MOS não encontrado: {mos_path}")
    if not job_path.exists():
        raise FileNotFoundError(f"Arquivo .JOB não encontrado: {job_path}")

    mos_text = mos_path.read_text(encoding="utf-8", errors="replace")
    job_text = job_path.read_text(encoding="utf-8", errors="replace")
    plt_path = find_matching_plt(mos_path, job_path)
    plt_text = plt_path.read_text(encoding="utf-8", errors="replace") if plt_path else None

    result = analyze_and_process(mos_text, job_text, plt_text=plt_text)
    out_dir = mos_path.parent
    stem = mos_path.stem

    raw_png_name = f"{stem}.png"
    raw_png_path, raw_fb = save_with_fallback(
        out_dir,
        raw_png_name,
        lambda p: plot_spectrum(
            result.raw_velocity,
            result.raw_counts,
            title=result.job.title or f"Dados Brutos - {mos_path.name}",
            mos_name=mos_path.name,
            job_name=job_path.name,
            is_normalized=False,
            output_path=p,
            show_gui=False,
            dpi=dpi,
        ),
    )
    fb_note = " (fallback Downloads)" if raw_fb else ""
    print(f"[OK] Gráfico bruto salvo em{fb_note}: {raw_png_path}")

    if result.needs_correction:
        print("[DIAGNÓSTICO] Necessidade de correção detectada:")
        for d in result.diagnostics:
            print(f"  - {d}")

        res_name = f"{stem}.res"
        report = format_res_report(result, mos_path.name, job_path.name)
        res_path, res_fb = save_text_with_fallback(out_dir, res_name, report)
        fb_note = " (fallback Downloads)" if res_fb else ""
        print(f"[OK] Arquivo .res corrigido salvo em{fb_note}: {res_path}")

        corr_png_name = f"{stem}-correctly.png"
        corr_png_path, corr_fb = save_with_fallback(
            out_dir,
            corr_png_name,
            lambda p: plot_spectrum(
                result.velocity,
                result.normalized,
                title=result.job.title or f"Espectro Corrigido - {mos_path.name}",
                mos_name=mos_path.name,
                job_name=job_path.name,
                is_normalized=True,
                pfp=result.pfp,
                geometry_effect=result.geometry_effect,
                background=result.background,
                plt_data=result.plt_data,
                output_path=p,
                show_gui=False,
                dpi=dpi,
            ),
        )
        fb_note = " (fallback Downloads)" if corr_fb else ""
        print(f"[OK] Gráfico pós-correção salvo em{fb_note}: {corr_png_path}")
    else:
        print("[OK] Nenhuma correção necessária nos dados originais.")

    return 0


def _start_update_check() -> tuple[threading.Thread, dict]:
    result: dict = {}

    def _worker():
        try:
            version, beta = load_build_info(__version__)
            update = find_latest_update(version, beta)
            if update:
                result["update"] = update
        except (OSError, ValueError, KeyError, TypeError):
            pass

    thread = threading.Thread(target=_worker, daemon=True)
    thread.start()
    return thread, result


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="mossview",
        description="MossView CLI - Processamento e Visualização Mössbauer compatível com NORMOS",
    )
    parser.add_argument("mos_file", help="Caminho do arquivo .MOS")
    parser.add_argument("job_file", help="Caminho do arquivo .JOB")
    parser.add_argument("--dpi", type=int, default=150, help="Resolução DPI dos gráficos (padrão: 150)")

    args = parser.parse_args(argv)
    p1 = Path(args.mos_file)
    p2 = Path(args.job_file)
    mos_path, job_path = pair_mos_and_job([p1, p2])
    if mos_path is None or job_path is None:
        parser.error("Informe explicitamente um arquivo .MOS e um arquivo .JOB.")

    update_thread, update_result = _start_update_check()
    exit_code = run_cli(mos_path, job_path, dpi=args.dpi)

    update_thread.join(timeout=0.25)
    update = update_result.get("update")
    if update:
        channel = "Beta" if update.get("prerelease") else "Estável"
        print(
            f"[AVISO] Nova versão {update['version']} ({channel}) disponível. "
            f"Baixe em: {update['url']}"
        )

    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
