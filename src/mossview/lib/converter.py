# -*- coding: utf-8 -*-
"""
Módulo de conversão, dobragem (folding) e exportação colunar de espectros Mössbauer.
Engenharia reversa e substituto em Python do WCONVERT.EXE.
"""

from pathlib import Path
from typing import Optional, List, Tuple, Union
import numpy as np


def find_folding_point(counts: np.ndarray, target_channels: int = 512, search_window: float = 12.0) -> float:
    """
    Localiza o ponto de dobragem ótimo (PFP - Present Folding Point) minimizando
    a Função de Sobreposição (Overlap Function - OF) do sistema NORMOS (WSITE/WDIST):
    
        OF(C0) = sum_d [ (Y(C0 - d) - Y(C0 + d))^2 / (Y(C0 - d) + Y(C0 + d)) ]
        
    No mínimo global de OF, os dois ramos do espectro (aceleração e desaceleração)
    coincidem perfeitamente, eliminando assimetrias instrumentais e alargamentos de pico.
    """
    n = len(counts)
    nominal_c0 = target_channels - 0.5

    # Se os dados forem puramente lineares ou sem variação estatística, usa o centro nominal
    if n < 2 * target_channels or np.std(np.diff(counts, 2)) < 1e-4:
        return float(nominal_c0)

    x = np.arange(n)
    # Janela de busca em torno do centro nominal com passo sub-canal (0.05 canais)
    candidates = np.linspace(nominal_c0 - search_window, nominal_c0 + search_window, int(search_window * 40) + 1)
    test_d = np.arange(1, min(int(nominal_c0) - 2, 500))

    best_c0 = nominal_c0
    min_of = float('inf')

    for c0 in candidates:
        left = np.interp(c0 - test_d, x, counts)
        right = np.interp(c0 + test_d, x, counts)
        sigma2 = np.maximum(left + right, 1.0)
        of = np.sum((left - right) ** 2 / sigma2)
        if of < min_of:
            min_of = of
            best_c0 = c0

    return float(best_c0)


def fold_spectrum(counts: np.ndarray, target_channels: int = 512,
                  folding_point: Optional[float] = None, auto_align: bool = True,
                  return_branches: bool = False) -> Union[np.ndarray, Tuple[np.ndarray, np.ndarray, np.ndarray, float]]:
    """
    Executa a dobragem (folding) simétrica de um espectro Mössbauer de acionamento
    triangular (TRIANG=.TRUE.) com alinhamento preciso por Overlap Function.
    
    Ajusta os dados de ambos os ramos para que todas as linhas do gráfico passem
    uma por cima da outra perfeitamente antes da soma:
        Folded[i] = Branch1[i] + Branch2[i]
        
    Se return_branches for True, retorna (folded, branch1, branch2, folding_point).
    Caso contrário, retorna apenas folded (compatibilidade retroativa).
    """
    total = len(counts)
    nominal_c0 = target_channels - 0.5

    if total < 2 * target_channels:
        half = total // 2
        c1 = counts[:half]
        c2 = counts[half:2*half][::-1]
        folded = c1 + c2
        if return_branches:
            return folded, c1, c2, float(half - 0.5)
        return folded

    if folding_point is None:
        if auto_align:
            folding_point = find_folding_point(counts, target_channels=target_channels)
        else:
            folding_point = nominal_c0

    delta = folding_point - nominal_c0
    x = np.arange(total)
    i = np.arange(target_channels)

    # Coordenadas alinhadas sub-canal para ambos os ramos
    x1 = i + delta
    x2 = (2 * target_channels - 1 - i) + delta

    branch1 = np.interp(x1, x, counts)
    branch2 = np.interp(x2, x, counts)
    folded = branch1 + branch2

    if return_branches:
        return folded, branch1, branch2, float(folding_point)
    return folded


def export_converted_data(output_path: Path, velocity: np.ndarray, counts: np.ndarray,
                          y_theo: Optional[np.ndarray] = None, subspectra: Optional[List[np.ndarray]] = None,
                          metadata: Optional[dict] = None, fmt: str = 'lst'):
    """
    Substituto interpretado em Python do utilitário WCONVERT.EXE.
    Converte e exporta o espectro para os formatos colunares .LST, .PLT, .DAT ou .CSV.
    """
    baseline = np.max(counts) if y_theo is None else np.max(y_theo)
    rel_trans = (counts / baseline) * 100.0
    err_trans = (np.sqrt(counts) / baseline) * 100.0

    sep = '\t' if fmt.lower() in ('lst', 'plt', 'dat') else ','

    with open(output_path, 'w', encoding='utf-8') as f:
        # Cabeçalho com metadados NORMOS
        f.write(f"# MossView WCONVERT - Espectro Mössbauer Formatado ({fmt.upper()})\n")
        if metadata:
            if metadata.get('title'):
                f.write(f"# Titulo: {metadata['title']}\n")
            if metadata.get('mos_filename'):
                f.write(f"# Arquivo MOS: {metadata['mos_filename']}\n")
            if metadata.get('vmax'):
                f.write(f"# VMAX: {metadata['vmax']} mm/s\n")
            if metadata.get('bkg'):
                f.write(f"# Baseline (BKG): {metadata['bkg']}\n")
            if metadata.get('chi2'):
                f.write(f"# Chi-2 Normalizado: {metadata['chi2']}\n")

        headers = ["Channel", "Velocity_mm_s", "Counts_Exp", "Rel_Trans_pct", "Error_pct"]
        if y_theo is not None:
            headers.append("Theory_Counts")
            headers.append("Theory_Trans_pct")
            headers.append("Residual_sigma")

        if subspectra:
            for i, _ in enumerate(subspectra):
                headers.append(f"Sub_{i+1}_pct")

        f.write(sep.join(headers) + "\n")

        n = len(velocity)
        for i in range(n):
            row = [
                str(i + 1),
                f"{velocity[i]:.6f}",
                f"{counts[i]:.1f}",
                f"{rel_trans[i]:.4f}",
                f"{err_trans[i]:.4f}"
            ]
            if y_theo is not None:
                t_counts = y_theo[i]
                t_trans = (t_counts / baseline) * 100.0
                sigma = np.sqrt(counts[i]) if counts[i] > 0 else 1.0
                resid = (counts[i] - t_counts) / sigma
                row.append(f"{t_counts:.1f}")
                row.append(f"{t_trans:.4f}")
                row.append(f"{resid:.3f}")

            if subspectra:
                for sub in subspectra:
                    sub_val = (sub[i] / baseline) * 100.0
                    row.append(f"{sub_val:.4f}")

            f.write(sep.join(row) + "\n")
