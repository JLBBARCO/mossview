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


def analyze_and_process(
    mos_text: str,
    job_text: str,
    *,
    pfp: Optional[float] = None,
    background: Optional[float] = None,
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

    return ProcessedSpectrum(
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
    )


def format_res_report(
    result: ProcessedSpectrum, mos_name: str, job_name: str
) -> str:
    """Gera relatório .RES compatível com o formato legado NORMOS."""
    np_count = len(result.normalized)
    lines = [
        "           Normos Mossbauer Fitting Program (MossView Python)",
        " ------------------------------------------------------------------------------",
        f" Spectrum file      : {mos_name}",
        f" Job control file   : {job_name}",
        f" Title              : {result.job.title or 'N/A'}",
        f" TRIANG             = {'T' if result.job.triang else 'F'}",
        f" VORMAT             = {result.job.vormat}",
        f" ND (raw channels)  = {result.job.nd} (lidos: {result.mos.total_records}, descartados: {result.mos.excess_records})",
        f" NLTEXT             = {result.job.nltext}",
        " ------------------------------------------------------------------------------",
        f" Final folding point                   = {result.pfp:.5f}",
        f" Geometry effect                       = {result.geometry_effect:.4E}",
        f" Geometry effect/Background            = {result.geometry_effect / result.background:.4E}",
        f" Spectrum contains NP                  = {np_count} channels",
        f" Velocity channel #1          V1       = {result.velocity[0]:.4f} mm/s",
        f" Velocity channel #NP         VNP      = {result.velocity[-1]:.4f} mm/s",
        f" Calibration constant         DELV     = {result.delv:.6E}",
        f" Estimated Bkg                         = {result.background:.1f} counts",
        " ------------------------------------------------------------------------------",
        " Parametros do .JOB (&PARAM):",
        f"   BHF = {result.job.bhf:.4f} T | DTB = {result.job.dtb:.4f} T | NSB = {result.job.nsb}",
        f"   WID = {result.job.wid:.4f} mm/s | ISO = {result.job.iso:.6f} mm/s | QUA = {result.job.qua:.6f} mm/s",
    ]
    if result.job.nxls > 0:
        lines.append(
            f"   Crystalline site (NXLL={result.job.nxll}): ISX = {result.job.isx:.5f}, WIX = {result.job.wix:.5f}, QUX = {result.job.qux:.5f}"
        )
    if result.diagnostics:
        lines.append(" ------------------------------------------------------------------------------")
        lines.append(" Diagnosticos e correcoes aplicadas:")
        for d in result.diagnostics:
            lines.append(f"   * {d}")
    lines.extend([
        " ------------------------------------------------------------------------------",
        "   Ch   Velocity (mm/s)      Corrected Counts     Normalized (E)",
    ])
    for idx, (vel, cnt, norm) in enumerate(
        zip(result.velocity, result.corrected_counts, result.normalized), start=1
    ):
        lines.append(f" {idx:4d}   {vel:14.6f}   {cnt:20.4f}   {norm:14.6f}")
    return "\n".join(lines) + "\n"
