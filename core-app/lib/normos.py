# -*- coding: utf-8 -*-
"""
Núcleo em Python puro para leitura, validação, correção geométrica,
dobra triangular, reamostragem linear e exportação .RES compatível com NORMOS.
Implementado estritamente segundo ./legado/SPEC_REVERSA.md.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from math import floor, isfinite, pi, sin
import re
from typing import Optional

import numpy as np

try:
    from ..logger import get_logger
except ImportError:
    from logger import get_logger

logger = get_logger(__name__)


_FLOAT_RE = re.compile(r"[-+]?\d+(?:\.\d*)?(?:[Ee][-+]?\d+)?")
_ASSIGN_RE = re.compile(
    r"([A-Za-z_][A-Za-z0-9_]*)(?:\(\d+\))?\s*=\s*('[^']*'|\.[A-Za-z]+\.|[^,\s]+)"
)


@dataclass
class JobParams:
    nd: int = 1024
    vormat: str = "(1X,1F11.0)"
    triang: bool = True
    zrofit: bool = False
    pltdat: bool = True
    vmax: float = 10.0
    nltext: int = 1
    title: str = ""
    imethod: int = 1
    distri: int = 1
    bhf: float = 0.0
    nsb: int = 0
    lambda_val: float = 0.0
    wid: float = 0.0
    iso: float = 0.0
    isofit: bool = False
    qua: float = 0.0
    quafit: bool = False
    dtb: float = 0.0
    nxls: int = 0
    nxll: int = 0
    arx: float = 0.0
    arxfit: bool = False
    isx: float = 0.0
    isxfit: bool = False
    wix: float = 0.0
    wixfit: bool = False
    qux: float = 0.0
    quxfit: bool = False


@dataclass
class MosData:
    channels: list[float]
    total_records: int
    excess_records: int
    header_lines: list[str]
    xml_incomplete: bool
    meta: dict[str, str] = field(default_factory=dict)


@dataclass
class PltData:
    title: str
    velocity: list[float]
    experimental: list[float]
    theoretical: list[float]
    sub_dist: list[float]
    sub_crys: list[float]
    bhf: list[float]
    p_bhf: list[float]
    residual: list[float]
    from_file: bool = False


@dataclass
class ProcessedSpectrum:
    job: JobParams
    mos: MosData
    raw_velocity: list[float]
    raw_counts: list[float]
    velocity: list[float]
    corrected_counts: list[float]
    normalized: list[float]
    pfp: float
    geometry_effect: float
    background: float
    delv: float
    diagnostics: list[str]
    needs_correction: bool
    plt_data: Optional[PltData] = None


def _parse_fortran_bool(val: str) -> bool:
    u = val.strip().upper()
    if u in (".T.", ".TRUE.", "T", "TRUE"):
        return True
    if u in (".F.", ".FALSE.", "F", "FALSE"):
        return False
    raise ValueError(f"Booleano Fortran inválido: {val!r}")


def _extract_namelist_blocks(texto_job: str) -> tuple[str, str, str]:
    """Extrai blocos &DATA, &PARAM e título entre eles; ignora relatório após &PARAM."""
    lines = texto_job.splitlines()
    data_lines: list[str] = []
    param_lines: list[str] = []
    title_lines: list[str] = []
    state = "before"

    for line in lines:
        stripped = line.strip()
        upper = stripped.upper()
        if state == "before":
            if upper.startswith("&DATA"):
                state = "data"
                rest = stripped[5:].strip()
                if rest:
                    data_lines.append(rest)
        elif state == "data":
            if upper.startswith("&END") or upper == "/":
                state = "between"
            else:
                data_lines.append(stripped)
        elif state == "between":
            if upper.startswith("&PARAM"):
                state = "param"
                rest = stripped[6:].strip()
                if rest:
                    param_lines.append(rest)
            elif stripped.startswith("*") and not set(stripped) <= {"*", " "}:
                clean = stripped.strip("* ").strip()
                if clean:
                    title_lines.append(clean)
        elif state == "param":
            if upper.startswith("&END") or upper == "/":
                break
            param_lines.append(stripped)

    return " ".join(data_lines), " ".join(param_lines), " | ".join(title_lines)


def parse_job(texto_job: str) -> JobParams:
    """Lê blocos &DATA e &PARAM de um arquivo .JOB Fortran namelist."""
    data_text, param_text, title = _extract_namelist_blocks(texto_job)
    if not data_text and not param_text:
        raise ValueError("Blocos &DATA / &PARAM não encontrados no arquivo .JOB")

    params = JobParams(title=title)
    for block_text in (data_text, param_text):
        for key_raw, val_raw in _ASSIGN_RE.findall(block_text):
            key = key_raw.upper()
            val = val_raw.strip()
            if val.startswith("'") and val.endswith("'"):
                str_val = val[1:-1]
                if key == "VORMAT":
                    params.vormat = str_val
                continue
            if val.startswith(".") and val.endswith("."):
                bval = _parse_fortran_bool(val)
                attr = key.lower()
                if hasattr(params, attr):
                    setattr(params, attr, bval)
                continue
            if key == "LAMBDA":
                params.lambda_val = float(val)
            elif key in ("ND", "NLTEXT", "IMETHOD", "DISTRI", "NSB", "NXLS", "NXLL"):
                setattr(params, key.lower(), int(float(val)))
            elif hasattr(params, key.lower()):
                setattr(params, key.lower(), float(val))
    return params


def parse_mos(texto_mos: str, *, nd: int, nltext: int) -> MosData:
    """
    Lê arquivo .MOS ignorando `nltext` linhas iniciais de cabeçalho/XML,
    validando `nd` canais numéricos e descartando excedentes.
    """
    if nd <= 0 or nd % 2:
        raise ValueError("ND precisa ser positivo e par")
    if nltext < 0:
        raise ValueError("NLTEXT não pode ser negativo")

    all_lines = texto_mos.splitlines()
    header_lines = all_lines[:nltext]
    header_joined = "\n".join(header_lines)
    xml_incomplete = ("<?xml" in header_joined or "<wissoft" in header_joined) and (
        "</wissoft>" not in texto_mos
    )

    meta: dict[str, str] = {}
    for attr in ("device", "firmware", "mode", "wissoft", "time", "channels"):
        m = re.search(rf'{attr}="([^"]*)"', header_joined)
        if m:
            meta[attr] = m.group(1)

    registros: list[float] = []
    for linha in all_lines[nltext:]:
        linha = linha.strip()
        if not linha:
            continue
        try:
            valor = float(linha)
        except ValueError as exc:
            raise ValueError(f"Registro MOS não numérico: {linha!r}") from exc
        if not isfinite(valor):
            raise ValueError("Registro MOS precisa ser finito")
        registros.append(valor)

    total = len(registros)
    if total < nd:
        raise ValueError(f"Esperava ao menos {nd} canais; encontrei {total}")

    return MosData(
        channels=registros[:nd],
        total_records=total,
        excess_records=total - nd,
        header_lines=header_lines,
        xml_incomplete=xml_incomplete,
        meta=meta,
    )


def linear_resample(y0: float, y1: float, f: float) -> float:
    """Interpolação linear x87 do NORMOS: y0 + (y1 - y0) * f."""
    return y0 + (y1 - y0) * f


def estimate_pfp(channels: list[float], nd: int) -> float:
    """Estima o ponto de dobra (PFP) minimizando a assimetria triangular."""
    half = nd // 2

    def asymmetry_error(pfp: float) -> float:
        centro = pfp - half
        err = 0.0
        for j in range(1, half + 1):
            l_idx = centro - j + 1.0
            r_idx = centro + j
            if 1.0 <= l_idx <= nd - 1 and 1.0 <= r_idx <= nd - 1:
                li = int(floor(l_idx)) - 1
                ri = int(floor(r_idx)) - 1
                lv = linear_resample(channels[li], channels[li + 1], l_idx - floor(l_idx))
                rv = linear_resample(channels[ri], channels[ri + 1], r_idx - floor(r_idx))
                diff = lv - rv
                err += diff * diff
        return err

    lo_search = max(float(nd) - 8.0, nd * 0.9)
    hi_search = float(nd) + 2.0
    steps = max(20, int((hi_search - lo_search) * 10))
    best_pfp = min(
        (lo_search + i * (hi_search - lo_search) / steps for i in range(steps + 1)),
        key=asymmetry_error,
    )

    lo = best_pfp - 0.5
    hi = best_pfp + 0.5
    for _ in range(40):
        m1 = lo + (hi - lo) / 3.0
        m2 = hi - (hi - lo) / 3.0
        if asymmetry_error(m1) < asymmetry_error(m2):
            hi = m2
        else:
            lo = m1
    return (lo + hi) / 2.0


def corrigir_e_processar_espectro(
    texto_mos: str,
    *,
    nd: int,
    nltext: int,
    pfp: float,
    background: float,
) -> tuple[list[float], float]:
    """
    Função de referência de ./legado/SPEC_REVERSA.md:
    Ignora `nltext` linhas, consome `nd` canais, calcula efeito geométrico G,
    aplica Ccorr(i) = C(i) + G * sin(2*pi*(i-PFP)/ND), dobra e normaliza por BKG.
    """
    if nd <= 0 or nd % 2:
        raise ValueError("ND precisa ser positivo e par")
    if nltext < 0:
        raise ValueError("NLTEXT não pode ser negativo")
    if not isfinite(pfp) or not isfinite(background) or background <= 0:
        raise ValueError("PFP e background precisam ser finitos; background > 0")

    mos = parse_mos(texto_mos, nd=nd, nltext=nltext)
    canais = mos.channels

    centro = pfp - nd / 2
    fatores = [sin(2 * pi * (i - pfp) / nd) for i in range(1, nd + 1)]
    numerador = 0.0
    denominador = 0.0
    for i, fator in enumerate(fatores, start=1):
        refletido = round(2 * centro - i)
        if 1 <= refletido <= nd:
            numerador += (canais[i - 1] - canais[refletido - 1]) * fator
            denominador += 2 * fator * fator
    if denominador == 0:
        raise ValueError("Não foi possível estimar o efeito geométrico")

    efeito = -numerador / denominador
    corrigidos = [valor + efeito * fator for valor, fator in zip(canais, fatores)]
    k = floor(pfp - nd / 2)
    dobrado = []
    for j in range(nd // 2):
        esquerda = (k - j - 1) % nd
        direita = (k + j) % nd
        dobrado.append((corrigidos[esquerda] + corrigidos[direita]) / background)
    return dobrado, efeito


def calculate_velocity_axis(np_count: int, vmax: float) -> list[float]:
    """Calcula eixo de velocidade crescente V(1) < 0 até +|VMAX|."""
    if np_count <= 1:
        return [0.0]
    v1 = -abs(vmax)
    vnp = abs(vmax)
    delv = (vnp - v1) / (np_count - 1)
    return [v1 + i * delv for i in range(np_count)]


def _calculate_raw_velocity_axis(nd: int, vmax: float, triang: bool) -> list[float]:
    """Eixo de velocidade para os ND canais brutos antes da dobra."""
    if not triang or nd < 4:
        return calculate_velocity_axis(nd, vmax)
    half = nd // 2
    v_up = calculate_velocity_axis(half, vmax)
    v_down = list(reversed(v_up))
    return v_up + v_down


def _estimate_background(counts: list[float]) -> float:
    """Estima o fundo (BKG) pela média dos canais externos de borda."""
    edge = max(5, len(counts) // 20)
    if len(counts) <= 2 * edge:
        return sum(counts) / len(counts)
    return (sum(counts[:edge]) + sum(counts[-edge:])) / (2 * edge)


def _lorentzian(v: np.ndarray, center: float, fwhm: float) -> np.ndarray:
    half_gamma = max(fwhm, 1e-3) * 0.5
    diff = (v - center) / half_gamma
    return 1.0 / (1.0 + diff * diff)


def _sextet_profile(
    v: np.ndarray, bhf: float, iso: float, qua: float, wid: float
) -> np.ndarray:
    """Perfil de sexteto 57Fe normalizado para campo hiperfino `bhf` (Tesla)."""
    g0 = 0.11884
    g1 = 0.06788
    s1 = (0.5 * g0 + 1.5 * g1) * bhf
    s2 = (0.5 * g0 + 0.5 * g1) * bhf
    s3 = (0.5 * g0 - 0.5 * g1) * bhf
    centers = (
        iso - s1 + qua,
        iso - s2 - qua,
        iso - s3 - qua,
        iso + s3 - qua,
        iso + s2 - qua,
        iso + s1 + qua,
    )
    weights = (3.0 / 12.0, 2.0 / 12.0, 1.0 / 12.0, 1.0 / 12.0, 2.0 / 12.0, 3.0 / 12.0)
    prof = np.zeros_like(v, dtype=float)
    for c, w in zip(centers, weights):
        prof += w * _lorentzian(v, c, wid)
    return prof


def _crystalline_profile(v: np.ndarray, job: JobParams) -> Optional[np.ndarray]:
    """Perfil do subespectro cristalino (1 ou 2 linhas) a partir do .JOB."""
    if job.nxls <= 0 or job.nxll <= 0:
        return None
    wix = job.wix if job.wix > 0 else (job.wid if job.wid > 0 else 0.28)
    # No .JOB, ISX/WIX/QUX podem vir escalados ou diretos; se < 0.15 para WIX, usa mínimo razoável
    if job.nxll == 1:
        return _lorentzian(v, job.isx, wix)
    half_q = abs(job.qux) * 0.5
    return 0.5 * (
        _lorentzian(v, job.isx - half_q, wix) + _lorentzian(v, job.isx + half_q, wix)
    )


def solve_mossbauer_fit(
    velocity: list[float],
    experimental: list[float],
    job: JobParams,
    *,
    title: str = "",
) -> PltData:
    """
    Calcula ajuste Mössbauer em Python/NumPy quando não há .PLT pré-existente:
    distribuição de campos hiperfinos P(B) com regularização de 2ª diferença (LAMBDA)
    + componente cristalino opcional, gerando T, subespectros O e resíduo.
    """
    v = np.asarray(velocity, dtype=float)
    e = np.asarray(experimental, dtype=float)
    y = 1.0 - e

    nsb = job.nsb if job.nsb > 0 else 38
    bhf0 = job.bhf if job.bhf > 0 else 9.0
    dtb = job.dtb if job.dtb > 0 else 0.9
    bhf_grid = [bhf0 + k * dtb for k in range(nsb)]
    wid = job.wid if job.wid > 0 else 0.2895

    cols = [_sextet_profile(v, b, job.iso, job.qua, wid) for b in bhf_grid]
    crys_prof = _crystalline_profile(v, job)
    has_crys = crys_prof is not None
    if crys_prof is not None:
        cols.append(crys_prof)

    M = np.column_stack(cols)
    n_cols = M.shape[1]

    # Regularização de suavidade de 2ª diferença sobre os NSB canais de P(B)
    lam = max(0.05, job.lambda_val if job.lambda_val > 0 else 2.2) * 0.1
    D2 = np.zeros((max(0, nsb - 2), n_cols), dtype=float)
    for r in range(nsb - 2):
        D2[r, r] = 1.0
        D2[r, r + 1] = -2.0
        D2[r, r + 2] = 1.0

    # Active-set simples para garantir pesos não-negativos (w >= 0)
    active = np.ones(n_cols, dtype=bool)
    w = np.zeros(n_cols, dtype=float)
    MtM = M.T @ M + lam * (D2.T @ D2)
    Mty = M.T @ y

    for _ in range(20):
        idx = np.flatnonzero(active)
        if len(idx) == 0:
            break
        w_sub = np.linalg.lstsq(MtM[np.ix_(idx, idx)], Mty[idx], rcond=None)[0]
        w_new = np.zeros(n_cols, dtype=float)
        w_new[idx] = w_sub
        neg = w_new < 0.0
        if not np.any(neg):
            w = w_new
            break
        active[neg] = False
        w = np.maximum(w_new, 0.0)

    y_mag = M[:, :nsb] @ w[:nsb]
    y_crys = M[:, nsb] * w[nsb] if has_crys else np.zeros_like(v)

    theoretical = 1.0 - (y_mag + y_crys)
    sub_dist = 1.0 - y_mag
    sub_crys = 1.0 - y_crys
    residual = e - theoretical

    return PltData(
        title=title or job.title,
        velocity=list(velocity),
        experimental=list(experimental),
        theoretical=theoretical.tolist(),
        sub_dist=sub_dist.tolist(),
        sub_crys=sub_crys.tolist(),
        bhf=bhf_grid,
        p_bhf=w[:nsb].tolist(),
        residual=residual.tolist(),
        from_file=False,
    )


def parse_plt(texto_plt: str, np_count: int = 512) -> PltData:
    """
    Lê arquivo .PLT do NORMOS (2 linhas de cabeçalho, 5 vetores de NP pontos
    [V, E, T, O_dist, O_crys], repetição do cabeçalho, vetor BHF e vetor P(BHF)).
    """
    lines = texto_plt.splitlines()
    if len(lines) < 5:
        raise ValueError("Arquivo .PLT vazio ou incompleto")

    title = lines[0].strip("* ").strip()
    main_nums: list[float] = []
    dist_nums: list[float] = []
    in_dist = False

    for line in lines[2:]:
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("*"):
            if main_nums:
                in_dist = True
            continue
        vals = [float(x) for x in _FLOAT_RE.findall(stripped)]
        if not vals:
            continue
        if in_dist:
            dist_nums.extend(vals)
        else:
            main_nums.extend(vals)

    if len(main_nums) < 3 * np_count:
        raise ValueError(
            f"Arquivo .PLT com poucos pontos principais ({len(main_nums)} < {3 * np_count})"
        )

    vel = main_nums[0:np_count]
    exp = main_nums[np_count : 2 * np_count]
    theo = main_nums[2 * np_count : 3 * np_count]
    if len(main_nums) >= 4 * np_count:
        sub_dist = main_nums[3 * np_count : 4 * np_count]
    else:
        sub_dist = list(theo)
    if len(main_nums) >= 5 * np_count:
        sub_crys = main_nums[4 * np_count : 5 * np_count]
    else:
        sub_crys = [1.0 + t - o for t, o in zip(theo, sub_dist)]

    half_d = len(dist_nums) // 2
    bhf = dist_nums[:half_d] if half_d > 0 else []
    p_bhf = dist_nums[half_d : 2 * half_d] if half_d > 0 else []
    residual = [ev - tv for ev, tv in zip(exp, theo)]

    return PltData(
        title=title,
        velocity=vel,
        experimental=exp,
        theoretical=theo,
        sub_dist=sub_dist,
        sub_crys=sub_crys,
        bhf=bhf,
        p_bhf=p_bhf,
        residual=residual,
        from_file=True,
    )


def analyze_and_process(
    mos_text: str,
    job_text: str,
    *,
    pfp: Optional[float] = None,
    background: Optional[float] = None,
    plt_text: Optional[str] = None,
) -> ProcessedSpectrum:
    """Executa leitura, diagnósticos, correção geométrica, dobra e normalização."""
    job = parse_job(job_text)
    mos = parse_mos(mos_text, nd=job.nd, nltext=job.nltext)

    raw_velocity = _calculate_raw_velocity_axis(job.nd, job.vmax, job.triang)
    raw_counts = list(mos.channels)

    pfp_val = pfp if pfp is not None else estimate_pfp(mos.channels, job.nd)

    centro = pfp_val - job.nd / 2
    fatores = [sin(2 * pi * (i - pfp_val) / job.nd) for i in range(1, job.nd + 1)]
    numerador = 0.0
    denominador = 0.0
    for i, fator in enumerate(fatores, start=1):
        refletido = round(2 * centro - i)
        if 1 <= refletido <= job.nd:
            numerador += (mos.channels[i - 1] - mos.channels[refletido - 1]) * fator
            denominador += 2 * fator * fator
    if denominador == 0:
        raise ValueError("Não foi possível estimar o efeito geométrico")

    efeito = -numerador / denominador
    corrigidos = [v + efeito * f for v, f in zip(mos.channels, fatores)]

    if job.triang:
        k = floor(pfp_val - job.nd / 2)
        folded_counts = [
            corrigidos[(k - j - 1) % job.nd] + corrigidos[(k + j) % job.nd]
            for j in range(job.nd // 2)
        ]
    else:
        folded_counts = corrigidos

    bkg = background if background is not None else _estimate_background(folded_counts)
    if bkg <= 0:
        raise ValueError("Background estimado inválido (<= 0)")

    normalized = [c / bkg for c in folded_counts]
    np_count = len(normalized)
    velocity = calculate_velocity_axis(np_count, job.vmax)
    delv = (velocity[-1] - velocity[0]) / (np_count - 1) if np_count > 1 else 0.0

    diagnostics: list[str] = []
    if mos.excess_records > 0:
        diagnostics.append(
            f"Canais excedentes no .MOS: {mos.total_records} registros encontrados para ND={job.nd} ({mos.excess_records} descartado(s))."
        )
    if mos.xml_incomplete:
        diagnostics.append(
            f"Cabeçalho XML incompleto no .MOS (ignorado com NLTEXT={job.nltext})."
        )
    if abs(efeito) > 1.0 or abs(efeito / bkg) > 1e-4:
        diagnostics.append(
            f"Efeito geométrico significativo detectado: G = {efeito:.2f} (G/BKG = {efeito / bkg:.6f})."
        )
    if job.triang:
        diagnostics.append(
            f"Espectro bruto não dobrado (TRIANG=.TRUE.): requer dobra triangular para NP={np_count} canais."
        )
    if job.vmax < 0:
        diagnostics.append(
            f"Sinal de VMAX negativo ({job.vmax}): eixo ajustado para V(1)={velocity[0]:.4f} a V({np_count})={velocity[-1]:.4f} mm/s."
        )

    if plt_text:
        try:
            plt_data = parse_plt(plt_text, np_count=np_count)
        except ValueError:
            plt_data = solve_mossbauer_fit(velocity, normalized, job)
    else:
        plt_data = solve_mossbauer_fit(velocity, normalized, job)

    result = ProcessedSpectrum(
        job=job,
        mos=mos,
        raw_velocity=raw_velocity,
        raw_counts=raw_counts,
        velocity=velocity,
        corrected_counts=folded_counts,
        normalized=normalized,
        pfp=pfp_val,
        geometry_effect=efeito,
        background=bkg,
        delv=delv,
        diagnostics=diagnostics,
        needs_correction=bool(diagnostics),
        plt_data=plt_data,
    )
    logger.info(
        "Cálculo concluído: PFP=%.5f, G=%.5f, BKG=%.5f",
        result.pfp,
        result.geometry_effect,
        result.background,
    )
    return result


def _folding_asymmetry(channels: list[float], nd: int, pfp: float) -> float:
    half = nd // 2
    centro = pfp - half
    err = 0.0
    for j in range(1, half + 1):
        l_idx = centro - j + 1.0
        r_idx = centro + j
        if 1.0 <= l_idx <= nd - 1 and 1.0 <= r_idx <= nd - 1:
            li = int(floor(l_idx)) - 1
            ri = int(floor(r_idx)) - 1
            lv = linear_resample(channels[li], channels[li + 1], l_idx - floor(l_idx))
            rv = linear_resample(channels[ri], channels[ri + 1], r_idx - floor(r_idx))
            diff = lv - rv
            err += diff * diff
    return err


def _format_folding_graph(result: ProcessedSpectrum) -> list[str]:
    base = round(result.pfp * 2.0) / 2.0 - 5.5
    pts = [base + 0.5 * i for i in range(25)]
    errs = [_folding_asymmetry(result.mos.channels, result.job.nd, p) for p in pts]
    emin, emax = min(errs), max(errs)
    span = emax - emin if emax > emin else 1.0
    width = 50
    lines = [
        " MS  Fold channel   Graph for finding the minimum for folding",
        "           " + "-" * (width + 2),
    ]
    for idx, (ch, err) in enumerate(zip(pts, errs), start=1):
        pos = int(round(((err - emin) / span) * (width - 1)))
        pos = max(0, min(width - 1, pos))
        bar = [" "] * width
        bar[pos] = "*"
        lines.append(f" {idx:2d} {ch:6.1f} I{''.join(bar)}I")
    lines.append("           " + "-" * (width + 2))
    return lines


def _format_distribution_section(
    result: ProcessedSpectrum, delv: float
) -> tuple[list[str], float, float]:
    plt_d = result.plt_data
    bhf = plt_d.bhf if plt_d and plt_d.bhf else []
    raw_p = plt_d.p_bhf if plt_d and plt_d.p_bhf else []
    theo = plt_d.theoretical if plt_d and plt_d.theoretical else result.normalized
    sub_dist = plt_d.sub_dist if plt_d and plt_d.sub_dist else theo
    sub_crys = plt_d.sub_crys if plt_d and plt_d.sub_crys else [1.0] * len(theo)

    dist_area = sum(max(0.0, 1.0 - v) for v in sub_dist) * abs(delv)
    crys_area = sum(max(0.0, 1.0 - v) for v in sub_crys) * abs(delv)
    tot_area = dist_area + crys_area
    dist_pct = (dist_area / tot_area * 100.0) if tot_area > 0 else 100.0
    crys_pct = (crys_area / tot_area * 100.0) if tot_area > 0 else 0.0

    p_sum = sum(raw_p)
    p_norm = [(p / p_sum * 100.0) if p_sum > 0 else 0.0 for p in raw_p]

    lines: list[str] = [
        " ..............................................................................",
        "            Results on the statistical averages over the distribution ",
        "",
        f" Total distribution area               ={dist_area:7.4f}     mm/s        ",
        f"                                       ={dist_pct:7.2f}     % of spectrum",
        " ..............................................................................",
    ]

    if bhf and p_norm and p_sum > 0:
        w = np.asarray(p_norm, dtype=float) / 100.0
        b = np.asarray(bhf, dtype=float)
        avg_b = float(np.sum(w * b))
        rms_b = float(np.sqrt(np.sum(w * (b ** 2))))
        var_b = float(np.sum(w * ((b - avg_b) ** 2)))
        std_b = float(np.sqrt(max(0.0, var_b)))
        cdf = np.cumsum(w)
        med_b = float(np.interp(0.5, cdf, b))
        skew_b = float(np.sum(w * (((b - avg_b) / std_b) ** 3))) if std_b > 0 else 0.0
        kurt_b = float(np.sum(w * (((b - avg_b) / std_b) ** 4)) - 3.0) if std_b > 0 else 0.0
        lines.extend([
            " Averages of BHF    over the distribution: ",
            f" Average value of BHF                  ={avg_b:8.2f}     +-{0.0:7.4f}     Tesla",
            f" Median value                          ={med_b:8.2f}     Tesla",
            f" RMS average value                     ={rms_b:8.2f}     Tesla",
            f" Standard deviation                    ={std_b:8.2f}     +-{0.0:7.4f}     Tesla",
            f" Skew of distribution                  ={skew_b:8.3f}    ",
            f" Kurtosis of distribution              ={kurt_b:11.4E}",
            f" Average value of ISO                  ={result.job.iso:8.4f}     mm/s        ",
            f" Standard deviation of ISO             ={0.0:11.4E} mm/s        ",
        ])

    lines.extend([
        " ..............................................................................",
        " Table of relative areas",
        " #    BHF(Tesla)  P(BHF)   D(BHF)(%)   IS(mm/s        )     Distribution plot",
    ])
    p_max = max(p_norm) if p_norm else 1.0
    if p_max <= 0:
        p_max = 1.0
    cum = 0.0
    plot_w = 32
    for idx, (b_val, p_val) in enumerate(zip(bhf, p_norm), start=1):
        cum += p_val
        star_pos = int(round((p_val / p_max) * (plot_w - 2)))
        bar = [" "] * plot_w
        bar[0] = "I" if p_val > 0.5 else "*"
        if p_val > 0.5:
            bar[min(plot_w - 1, max(1, star_pos))] = "*"
        lines.append(
            f" {idx:3d}   {b_val:7.3f}   {p_val:7.3f}   {cum:7.3f}   {result.job.iso:7.3f} {''.join(bar)}"
        )

    lines.append(" ..............................................................................")
    if result.job.nxls > 0:
        lines.extend([
            f" Crystalline subspectra           AREA  ={crys_area:11.4E} mm/s        ",
            f"                         RELATIVE AREA  ={crys_pct:7.4f}     %",
            " Sub. #Lines   Area (mm/s        )        Relative Area % crys.  Relative Area % total",
            f"  1  {result.job.nxll:2d}      {crys_area:11.4E}               100.00                  {crys_pct:7.4f}    ",
        ])
    return lines, dist_area, crys_area


def _format_ascii_spectrum(result: ProcessedSpectrum) -> list[str]:
    plt_d = result.plt_data
    vel = plt_d.velocity if plt_d else result.velocity
    exp = plt_d.experimental if plt_d else result.normalized
    theo = plt_d.theoretical if plt_d else result.normalized
    res = plt_d.residual if plt_d else [0.0] * len(exp)

    y_vals = list(exp) + list(theo) + [1.0]
    y_min, y_max = min(y_vals), max(y_vals)
    y_span = y_max - y_min if y_max > y_min else 0.01

    res_max = max((abs(r) for r in res), default=0.01)
    if res_max <= 0:
        res_max = 0.01

    spec_w = 88
    diff_w = 18
    total_w = spec_w + 2 + diff_w

    lines = [
        " ------------------------------------------------------------------------------",
        " * = Experimental, T = Theoretical spectrum, O = Overlap (E = T)",
        " A, B, .. = Distribution blocks, 1, 2, ... = Crystalline subspectra",
        " I = background, & = Difference between E and T spectra",
        " ------------------------------------------------------------------------------",
    ]
    bkg_col = int(round(((1.0 - y_min) / y_span) * (spec_w - 1)))
    bkg_col = max(0, min(spec_w - 1, bkg_col))
    diff_center = spec_w + 2 + diff_w // 2

    for idx, (v_val, e_val, t_val, r_val) in enumerate(zip(vel, exp, theo, res), start=1):
        row = [" "] * total_w
        row[bkg_col] = "I"
        e_col = max(0, min(spec_w - 1, int(round(((e_val - y_min) / y_span) * (spec_w - 1)))))
        t_col = max(0, min(spec_w - 1, int(round(((t_val - y_min) / y_span) * (spec_w - 1)))))
        if e_col == t_col:
            row[e_col] = "O"
        else:
            row[t_col] = "T"
            row[e_col] = "*"
        d_offset = int(round((r_val / res_max) * (diff_w // 2 - 1)))
        d_col = max(spec_w + 2, min(total_w - 1, diff_center + d_offset))
        row[d_col] = "&"
        lines.append(f" {idx:3d} {v_val:7.3f} {''.join(row)}")

    lines.extend([
        "                    End of calculations.",
        " ------------------------------------------------------------------------------",
    ])
    return lines


def format_res_report(
    result: ProcessedSpectrum, mos_name: str, job_name: str
) -> str:
    """Gera relatório .RES com a mesma estrutura do NORMOS legado (B025ADI.RES)."""
    np_count = len(result.normalized)
    plt_d = result.plt_data
    exp = plt_d.experimental if plt_d else result.normalized
    theo = plt_d.theoretical if plt_d else result.normalized
    res = plt_d.residual if plt_d else [0.0] * np_count

    sigma_sq = sum(max(1.0 / max(result.background, 1.0), 1e-9) for _ in exp) / max(1, np_count)
    chi2 = sum(r * r for r in res) / max(1e-12, np_count * sigma_sq)
    obs_dev = abs(chi2 - 1.0) * ((max(1, np_count) / 2.0) ** 0.5)
    conf_95 = 2.0 * ((2.0 / max(1, np_count)) ** 0.5)

    spec_area_bkg = sum(max(0.0, 1.0 - v) for v in result.normalized) * abs(result.delv)
    header_preview = result.mos.header_lines[0][:78] if result.mos.header_lines else ""
    plt_name = f"{job_name.rsplit('.', 1)[0]}.PLT" if "." in job_name else f"{job_name}.PLT"
    title_banner = result.job.title or mos_name

    lines = [
        "           Normos Mossbauer Fitting Program",
        "           Version:  19.02.1995         ",
        "           Sold by: WissEl GmbH",
        "           To:",
        "           MossView Python Core",
        " ------------------------------------------------------------------------------",
        "                     Normos Mossbauer Fit Program (Version: 1995). ",
        " ------------------------------------------------------------------------------",
        "                      Folding (Version 08.05.1995)",
        "",
        f" Spectrum    1 used,  assuming TRIANG  =   {'T' if result.job.triang else 'F'}",
        f" using the spectrum format      VORMAT = {result.job.vormat}",
        " ------------------------------------------------------------------------------",
        " Text found in spectrum file:",
        f" {header_preview}",
        "",
        " Information on the folding point:",
        f" Folding point at first cycle          = {result.pfp:.5f}",
        f" Final folding point                   = {result.pfp:.5f}",
        "",
        "",
    ]
    lines.extend(_format_folding_graph(result))
    lines.extend([
        f" Geometry effect                       = {result.geometry_effect:.4E}",
        f" Geometry effect/Background            = {result.geometry_effect / result.background:.4E}",
        " ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++",
        f" Final folding point                   =       {result.pfp:8.2f}    ",
        f" Spectrum contains NP                  =     {np_count:4d} channels",
        " Velocity units                        =         mm/s        ",
        f" Zero velocity near channel            =       {np_count / 2.0 + 0.5:8.3f}    ",
        f" Maximum velocity input       VMAX     =      {result.job.vmax:9.4f}     vel. units",
        f" Velocity channel #1          V1       =      {result.velocity[0]:9.4f}     vel. units",
        f" Velocity channel #NP                  =      {result.velocity[-1]:9.4f}     vel. units",
        f" Calibration constant         DELV     =       {result.delv:.6E}",
        f" Estimated Bkg                         =       {result.background:8.0f}.     counts",
        f" Spectrum Area / Bkg                   =   {spec_area_bkg:.4f}    +-{0.0:.4E} vel. units",
        " ------------------------------------------------------------------------------",
        " ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++",
        "                     Normos Dist    (Version: 1995). ",
        " Mossbauer spectrum calculated assuming 57FE  transition",
        " ..............................................................................",
        " Distribution block               IBLK  =    1",
        f" Number of subspectra               NSB =  {result.job.nsb:3d}",
        f" Method for the line form       IMETHOD =   {result.job.imethod:2d}",
        f" Distribution form               DISTRI =   {result.job.distri:2d}",
        " ..............................................................................",
        f" Distribution starting value        BHF =   {result.job.bhf:6.3f}     Tesla       ",
        f" Step value                         DTB =   {result.job.dtb:6.4f}     Tesla       ",
        f" Linewidth (FWHM)                   WID =   {result.job.wid:6.4f}    mm/s        ",
        "",
        f"                                 LAMBDA =   {result.job.lambda_val:5.3f}    ",
        "                                  BETA1 =  0.0000E+00",
        "                                  BETA2 =  0.0000E+00",
        " Area ratio, lines 1&6 to 3&4       A13 =    3.000    ",
        " ..............................................................................",
        " Index and starting values of the parameters",
        " Only non-zero or those with ...fit = .TRUE.",
        " Index   Fit-var                  Name     Value     Units",
        f"   1       1                 BKG(1)     = {result.background:10.4E} Counts      ",
        " Distribution block #    1",
        "   6                         A23        =   2.000     Rel. #      ",
        f"   7       2                 ISO        = {result.job.iso:10.4E} mm/s        ",
        f"  10       3                 QUA        = {result.job.qua:10.4E} mm/s        ",
        f"  12                         BHF        =   {result.job.bhf:6.3f}     Tesla       ",
        f"  13                         DTB        =  {result.job.dtb:6.4f}     Tesla       ",
    ])
    if result.job.nxls > 0:
        lines.extend([
            f" Crystalline site #  1 with  NXLL       =  {result.job.nxll:2d}         lines",
            " Variable resonant area",
            f"  40                         ISX        =   {result.job.isx:6.3f}     mm/s        ",
            f"  41                         WIX        = {result.job.wix:10.4E} mm/s        ",
            "  42                         A2X        =   1.000     Relative nr.",
            f"  43                         QUX        =   {result.job.qux:6.3f}     mm/s        ",
        ])

    lines.extend([
        " Number of fit variables                =    3",
        " ..............................................................................",
        " *************************************                                          ",
        f" * {title_banner} *                              ",
        "",
        f" Job file: {job_name:<64}",
        f" Spectrum: {mos_name:<64}",
        f" Plt file: {plt_name:<64}",
        "",
        " Values of the fit-variables",
        " Index Name      Initial                Final                Error (1*STD)",
        f"   1 BKG(1)       {result.background:10.1f}             {result.background:10.1f}  +-       0.0000    ",
        f"   7 ISO         {result.job.iso:11.6E}          {result.job.iso:11.6E} +-      0.00000    ",
        f"  10 QUA         {result.job.qua:11.6E}          {result.job.qua:11.6E} +-      0.00000    ",
        " ..............................................................................",
        " Final results for the Chi-2 fitting parameter",
        f" Chi-square (normalized)               =    {chi2:6.2f}    ",
        f" Observed deviation                    =    {obs_dev:6.1f}     std. deviations",
        f" 95% confidence interval (2*std. dev.) = 1 +-   {conf_95:6.3f}    ",
    ])

    dist_lines, _, _ = _format_distribution_section(result, result.delv)
    lines.extend(dist_lines)
    lines.extend(_format_ascii_spectrum(result))

    lines.extend([
        " Dados da leitura e diagnosticos:",
        f"   ND (raw channels)  = {result.job.nd} (lidos: {result.mos.total_records}, descartados: {result.mos.excess_records})",
        f"   NLTEXT             = {result.job.nltext}",
        f"   XML incomplete     = {result.mos.xml_incomplete}",
    ])
    for k, v in result.mos.meta.items():
        lines.append(f"   MOS meta [{k}]     = {v}")
    for d in result.diagnostics:
        lines.append(f"   * {d}")

    lines.extend([
        " ------------------------------------------------------------------------------",
        " Dados discretos por canal:",
        "   Ch   Velocity (mm/s)      Corrected Counts     Normalized (E)    Theoretical (T)     Residual (E-T)",
    ])
    for idx, (vel, cnt, norm, th, rs) in enumerate(
        zip(result.velocity, result.corrected_counts, result.normalized, theo, res),
        start=1,
    ):
        lines.append(
            f" {idx:4d}   {vel:14.6f}   {cnt:20.4f}   {norm:14.6f}   {th:14.6f}   {rs:14.6f}"
        )

    return "\n".join(lines) + "\n"
