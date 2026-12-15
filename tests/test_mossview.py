# -*- coding: utf-8 -*-
"""
Testes de regressão SPEC_REVERSA.md e testes unitários/integração do MossView.
"""

from pathlib import Path
import re
import shutil

import pytest

from mossview.cli import main as cli_main
from mossview.lib import (
    analyze_and_process,
    corrigir_e_processar_espectro,
    find_matching_plt,
    linear_resample,
    parse_job,
    parse_mos,
    parse_plt,
    plot_spectrum,
    save_text_with_fallback,
)


def _correlacao(a: list[float], b: list[float]) -> float:
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    num = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    den = (sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b)) ** 0.5
    return num / den


def test_regressao_spec_reversa_plt():
    executables = Path("legado/executables")
    mos_text = (executables / "b025a-26.mos").read_text(encoding="utf-8", errors="replace")
    plt_lines = (executables / "B025ADI.PLT").read_text(encoding="utf-8", errors="replace").splitlines()
    experimental = [
        float(value)
        for line in plt_lines[66:130]
        for value in re.findall(r"[-+]?\d+(?:\.\d*)?(?:[Ee][-+]?\d+)?", line)
    ]

    processado, efeito = corrigir_e_processar_espectro(
        mos_text, nd=1024, nltext=1, pfp=1023.90109, background=247390
    )

    assert len(processado) == 512
    assert abs(efeito - (-461.2)) < 0.1
    assert _correlacao(processado, experimental) > 0.9999
    assert max(abs(x - y) for x, y in zip(processado[:509], experimental[:509])) < 1e-5
    assert max(abs(x - y) for x, y in zip(processado, experimental)) < 0.002


def test_parse_job_e_mos_fixture():
    executables = Path("legado/executables")
    job_text = (executables / "b025adi.job").read_text(encoding="utf-8", errors="replace")
    mos_text = (executables / "b025a-26.mos").read_text(encoding="utf-8", errors="replace")

    job = parse_job(job_text)
    assert job.nd == 1024
    assert job.vormat == "(1X,1F11.0)"
    assert job.triang is True
    assert job.vmax == pytest.approx(-10.9166)
    assert job.nltext == 1
    assert job.bhf == pytest.approx(9.0)
    assert job.dtb == pytest.approx(0.9)
    assert job.wid == pytest.approx(0.2895)
    assert job.iso == pytest.approx(-0.0611878)
    assert job.qua == pytest.approx(0.00219699)

    mos = parse_mos(mos_text, nd=job.nd, nltext=job.nltext)
    assert mos.total_records == 1025
    assert mos.excess_records == 1
    assert len(mos.channels) == 1024
    assert mos.xml_incomplete is True


def test_linear_resample():
    assert linear_resample(10.0, 20.0, 0.25) == pytest.approx(12.5)


def test_analyze_and_process_diagnostics():
    executables = Path("legado/executables")
    job_text = (executables / "b025adi.job").read_text(encoding="utf-8", errors="replace")
    mos_text = (executables / "b025a-26.mos").read_text(encoding="utf-8", errors="replace")

    res = analyze_and_process(mos_text, job_text)
    assert res.needs_correction is True
    assert len(res.normalized) == 512
    assert len(res.raw_counts) == 1024
    assert any("excedentes" in d for d in res.diagnostics)
    assert any("XML" in d for d in res.diagnostics)
    assert any("TRIANG" in d for d in res.diagnostics)


def test_save_fallback_downloads(tmp_path, monkeypatch):
    downloads = tmp_path / "Downloads"
    monkeypatch.setattr("mossview.lib.io_utils.get_downloads_dir", lambda: downloads)

    locked_dir = tmp_path / "locked"
    locked_dir.mkdir()

    orig_write = Path.write_text

    def mock_write(self, data, encoding=None, errors=None, newline=None):
        if self.parent == locked_dir:
            raise PermissionError("Windows Defender block")
        return orig_write(self, data, encoding=encoding, errors=errors, newline=newline)

    monkeypatch.setattr(Path, "write_text", mock_write)

    saved_path, used_fb = save_text_with_fallback(locked_dir, "teste.res", "conteudo")
    assert used_fb is True
    assert saved_path == downloads / "teste.res"
    assert saved_path.read_text(encoding="utf-8") == "conteudo"


def test_cli_end_to_end(tmp_path):
    executables = Path("legado/executables")
    mos_copy = tmp_path / "b025a-26.mos"
    job_copy = tmp_path / "b025adi.job"
    shutil.copy2(executables / "b025a-26.mos", mos_copy)
    shutil.copy2(executables / "b025adi.job", job_copy)

    rc = cli_main([str(mos_copy), str(job_copy)])
    assert rc == 0
    assert (tmp_path / "b025a-26.png").exists()
    assert (tmp_path / "b025a-26.res").exists()
    assert (tmp_path / "b025a-26-correctly.png").exists()


def test_parse_plt_and_full_plot(tmp_path):
    executables = Path("legado/executables")
    plt_text = (executables / "B025ADI.PLT").read_text(encoding="utf-8", errors="replace")
    plt_data = parse_plt(plt_text, np_count=512)

    assert plt_data.from_file is True
    assert len(plt_data.velocity) == 512
    assert len(plt_data.experimental) == 512
    assert len(plt_data.theoretical) == 512
    assert len(plt_data.sub_dist) == 512
    assert len(plt_data.sub_crys) == 512
    assert len(plt_data.bhf) == 38
    assert len(plt_data.p_bhf) == 38
    assert plt_data.bhf[0] == pytest.approx(9.0)
    assert plt_data.bhf[-1] == pytest.approx(42.3)

    out_png = tmp_path / "full_plt.png"
    fig = plot_spectrum(
        plt_data.velocity,
        plt_data.experimental,
        title="Teste PLT Completo",
        mos_name="b025a-26.mos",
        job_name="b025adi.job",
        is_normalized=True,
        plt_data=plt_data,
        output_path=out_png,
    )
    assert out_png.exists()
    assert len(fig.axes) == 2  # Eixo principal + inset P(B)


def test_calculated_fit_without_plt(tmp_path):
    executables = Path("legado/executables")
    job_text = (executables / "b025adi.job").read_text(encoding="utf-8", errors="replace")
    mos_text = (executables / "b025a-26.mos").read_text(encoding="utf-8", errors="replace")

    res = analyze_and_process(mos_text, job_text)
    assert res.plt_data is not None
    assert res.plt_data.from_file is False
    assert len(res.plt_data.theoretical) == 512
    assert len(res.plt_data.sub_dist) == 512
    assert len(res.plt_data.sub_crys) == 512
    assert len(res.plt_data.residual) == 512
    assert len(res.plt_data.bhf) == 38
    assert len(res.plt_data.p_bhf) == 38
    assert max(res.plt_data.p_bhf) > 0.0

    out_png = tmp_path / "calc_fit.png"
    fig = plot_spectrum(
        res.velocity,
        res.normalized,
        title="Ajuste Python",
        mos_name="b025a-26.mos",
        job_name="b025adi.job",
        is_normalized=True,
        plt_data=res.plt_data,
        output_path=out_png,
    )
    assert out_png.exists()
    assert len(fig.axes) == 2


def test_protected_install_dir_redirects_to_downloads(tmp_path, monkeypatch):
    install_dir = tmp_path / "Program Files" / "MossView"
    install_dir.mkdir(parents=True)
    fake_exe = install_dir / "mossview.exe"
    fake_exe.write_text("", encoding="utf-8")

    downloads = tmp_path / "Downloads"
    monkeypatch.setattr("mossview.lib.io_utils.get_downloads_dir", lambda: downloads)
    monkeypatch.setattr("sys.frozen", True, raising=False)
    monkeypatch.setattr("sys.executable", str(fake_exe))

    saved_path, used_fb = save_text_with_fallback(install_dir, "saida.res", "ok")
    assert used_fb is True
    assert saved_path == downloads / "saida.res"
    assert not (install_dir / "saida.res").exists()


def test_find_matching_plt():
    executables = Path("legado/executables")
    found = find_matching_plt(executables / "b025a-26.mos", executables / "b025adi.job")
    assert found is not None
    assert found.name.upper() == "B025ADI.PLT"
