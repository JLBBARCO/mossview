# -*- coding: utf-8 -*-
"""
Plotagem científica de espectros Mössbauer (bruto e corrigido/dobrado) via Matplotlib.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Optional, Sequence
import matplotlib.pyplot as plt
from mpl_toolkits.axes_grid1.inset_locator import inset_axes

if TYPE_CHECKING:
    from .normos import PltData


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
    plt_data: Optional["PltData"] = None,
    fig: Optional[plt.Figure] = None,
    output_path: Optional[Path] = None,
    show_gui: bool = False,
    dpi: int = 150,
) -> plt.Figure:
    """
    Renderiza espectro Mössbauer (bruto em contagens ou corrigido/normalizado
    no formato completo do NORMOS/p.exe com T, subespectros O, resíduo & e inset P(B)).
    Pode desenhar em `fig` existente (Tkinter Canvas), salvar em `output_path` ou exibir.
    """
    plt.style.use(
        "seaborn-v0_8-whitegrid"
        if "seaborn-v0_8-whitegrid" in plt.style.available
        else "default"
    )

    own_fig = fig is None
    if fig is None:
        fig = plt.figure(figsize=(10.5, 6.2), dpi=dpi)
    else:
        fig.clear()

    ax = fig.add_subplot(1, 1, 1)

    if is_normalized and plt_data is not None:
        v_axis = plt_data.velocity
        exp = plt_data.experimental
        theo = plt_data.theoretical
        sub_dist = plt_data.sub_dist
        sub_crys = plt_data.sub_crys
        residual = plt_data.residual

        # 1. Dados Experimentais (E): pontos discretos sem linha
        ax.plot(
            v_axis,
            exp,
            marker=".",
            linestyle="None",
            color="#1e293b",
            markersize=2.8,
            alpha=0.85,
            label="Experimental (E)",
            zorder=2,
        )

        # 2. Subespectros / Sobreposição (O): verde (distribuição) e magenta (cristalino)
        if sub_dist:
            ax.plot(
                v_axis,
                sub_dist,
                color="#16a34a",
                linestyle="-",
                linewidth=1.15,
                alpha=0.9,
                label="Distribuição Magnética (O1)",
                zorder=3,
            )
        if sub_crys and min(sub_crys) < 0.99999:
            ax.plot(
                v_axis,
                sub_crys,
                color="#d946ef",
                linestyle="-",
                linewidth=1.15,
                alpha=0.9,
                label="Subespectro Cristalino (O2)",
                zorder=3,
            )

        # 3. Curva Teórica Ajustada (T): linha sólida vermelha
        ax.plot(
            v_axis,
            theo,
            color="#dc2626",
            linestyle="-",
            linewidth=1.4,
            label="Teórico (T)",
            zorder=4,
        )

        # Linha de base 1.0
        ax.axhline(1.0, color="gray", linestyle="--", linewidth=0.75, alpha=0.6, zorder=1)

        # 4. Curva de Resíduo / Diferença (&): linha sólida ciano no topo, separada
        y_min = min(min(exp), min(theo), min(sub_dist) if sub_dist else 1.0)
        y_max = max(max(exp), max(theo))
        span = max(y_max - y_min, 0.01)
        res_max_abs = max((abs(r) for r in residual), default=0.005)
        res_base = y_max + 0.18 * span + res_max_abs
        res_shifted = [res_base + r for r in residual]

        ax.axhline(res_base, color="#06b6d4", linestyle=":", linewidth=0.7, alpha=0.65, zorder=1)
        ax.plot(
            v_axis,
            res_shifted,
            color="#06b6d4",
            linestyle="-",
            linewidth=1.0,
            label="Resíduo (&)",
            zorder=4,
        )

        ax.set_ylim(
            y_min - 0.30 * span,
            res_base + max(res_max_abs, 0.06 * span) + 0.08 * span,
        )
        ax.set_ylabel("Transmissão Normalizada", fontsize=11, fontweight="bold", color="#004080")
        ax.legend(loc="lower left", fontsize=8, ncol=2, framealpha=0.9)

        # 5. Subgráfico Embutido (Inset) P(B) vs B (T) no canto inferior direito
        if plt_data.bhf and plt_data.p_bhf:
            ax_ins = inset_axes(ax, width="31%", height="32%", loc="lower right", borderpad=1.5)
            ax_ins.plot(plt_data.bhf, plt_data.p_bhf, color="#16a34a", linewidth=1.25)
            ax_ins.fill_between(plt_data.bhf, plt_data.p_bhf, color="#16a34a", alpha=0.20)
            ax_ins.set_title("Distribuição P(B)", fontsize=8, fontweight="bold", pad=3)
            ax_ins.set_xlabel("B (T)", fontsize=7.5, labelpad=1)
            ax_ins.set_ylabel("P(B)", fontsize=7.5, labelpad=1)
            ax_ins.tick_params(axis="both", labelsize=7)
            ax_ins.set_xlim(min(plt_data.bhf), max(plt_data.bhf))
            ax_ins.set_ylim(bottom=0.0)
            ax_ins.grid(True, linestyle=":", alpha=0.5)

    elif is_normalized:
        y_vals = [v * 100.0 for v in values]
        ax.plot(
            velocity,
            y_vals,
            ".",
            color="#004080",
            markersize=2.8,
            alpha=0.85,
            label="Espectro Corrigido/Dobrado (E)",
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
        ax.legend(loc="lower right", fontsize=9, framealpha=0.9)
    else:
        ax.plot(
            velocity,
            values,
            ".",
            color="#8b0000",
            markersize=2.6,
            alpha=0.85,
            label="Dados Brutos (.MOS)",
        )
        ax.set_ylabel("Contagens", fontsize=11, fontweight="bold", color="#8b0000")
        ax.legend(loc="lower right", fontsize=9, framealpha=0.9)

    ax.set_xlabel("Velocidade (mm/s)", fontsize=11, fontweight="bold")
    ax.set_title(title or f"Espectro Mössbauer - {mos_name}", fontsize=12, fontweight="bold", pad=10)
    ax.grid(True, linestyle=":", alpha=0.6)

    info_lines = [f"MOS: {mos_name}", f"JOB: {job_name}", f"Canais: {len(values)}"]
    if pfp is not None:
        info_lines.append(f"PFP: {pfp:.3f}")
    if geometry_effect is not None:
        info_lines.append(f"G: {geometry_effect:.2f}")
    if background is not None:
        info_lines.append(f"BKG: {background:.1f}")
    if plt_data is not None:
        info_lines.append("Origem: .PLT" if plt_data.from_file else "Ajuste: Python/NumPy")

    text_y = 0.24 if (is_normalized and plt_data is not None) else 0.03
    ax.text(
        0.015,
        text_y,
        "\n".join(info_lines),
        transform=ax.transAxes,
        fontsize=8,
        verticalalignment="bottom",
        bbox=dict(boxstyle="round,pad=0.35", facecolor="white", alpha=0.85, edgecolor="#cccccc"),
    )

    if not (is_normalized and plt_data is not None and plt_data.bhf):
        fig.tight_layout()
    else:
        fig.subplots_adjust(left=0.09, right=0.97, top=0.92, bottom=0.11)

    if output_path is not None:
        fig.savefig(output_path, dpi=dpi, bbox_inches="tight")

    if show_gui:
        plt.show()
    elif own_fig and output_path is not None:
        plt.close(fig)

    return fig
