# -*- coding: utf-8 -*-
"""
Plotagem científica de espectros Mössbauer (bruto e corrigido/dobrado) via Matplotlib.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional, Sequence
import matplotlib.pyplot as plt


def plot_spectrum(
    velocity: Sequence[float],
    values: Sequence[float],
    *,
    title: str,
    mos_name: str,
    job_name: str,
    is_normalized: bool = False,
    pfp: Optional[float] = None,
    geometry_effect: Optional[float] = None,
    background: Optional[float] = None,
    fig: Optional[plt.Figure] = None,
    output_path: Optional[Path] = None,
    show_gui: bool = False,
    dpi: int = 150,
) -> plt.Figure:
    """
    Renderiza espectro Mössbauer (bruto em contagens ou corrigido/normalizado).
    Pode desenhar em `fig` existente (Tkinter Canvas), salvar em `output_path` ou exibir.
    """
    plt.style.use(
        "seaborn-v0_8-whitegrid"
        if "seaborn-v0_8-whitegrid" in plt.style.available
        else "default"
    )

    own_fig = fig is None
    if fig is None:
        fig = plt.figure(figsize=(10, 5.8), dpi=dpi)
    else:
        fig.clear()

    ax = fig.add_subplot(1, 1, 1)

    if is_normalized:
        y_vals = [v * 100.0 for v in values]
        ax.plot(
            velocity,
            y_vals,
            "o",
            color="#004080",
            markersize=2.8,
            alpha=0.85,
            label="Espectro Corrigido/Dobrado",
        )
        ax.axhline(
            100.0,
            color="gray",
            linestyle="--",
            linewidth=0.9,
            alpha=0.75,
            label="Linha de Base (100%)",
        )
        ax.set_ylabel("Transmissão Relativa (%)", fontsize=11, fontweight="bold", color="#004080")
    else:
        ax.plot(
            velocity,
            values,
            "o",
            color="#8b0000",
            markersize=2.4,
            alpha=0.8,
            label="Dados Brutos (.MOS)",
        )
        ax.set_ylabel("Contagens", fontsize=11, fontweight="bold", color="#8b0000")

    ax.set_xlabel("Velocidade (mm/s)", fontsize=11, fontweight="bold")
    ax.set_title(title or f"Espectro Mössbauer - {mos_name}", fontsize=12, fontweight="bold", pad=10)
    ax.grid(True, linestyle=":", alpha=0.6)
    ax.legend(loc="lower right", fontsize=9, framealpha=0.9)

    info_lines = [f"MOS: {mos_name}", f"JOB: {job_name}", f"Canais: {len(values)}"]
    if pfp is not None:
        info_lines.append(f"PFP: {pfp:.3f}")
    if geometry_effect is not None:
        info_lines.append(f"G: {geometry_effect:.2f}")
    if background is not None:
        info_lines.append(f"BKG: {background:.1f}")

    ax.text(
        0.015,
        0.03,
        "\n".join(info_lines),
        transform=ax.transAxes,
        fontsize=8.5,
        verticalalignment="bottom",
        bbox=dict(boxstyle="round,pad=0.35", facecolor="white", alpha=0.85, edgecolor="#cccccc"),
    )

    fig.tight_layout()

    if output_path is not None:
        fig.savefig(output_path, dpi=dpi, bbox_inches="tight")

    if show_gui:
        plt.show()
    elif own_fig and output_path is not None:
        plt.close(fig)

    return fig
