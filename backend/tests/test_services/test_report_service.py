"""报告服务测试（M7/T7.8 单元）。

覆盖：上下文组装（七部分）与缺失占位、文件名清洗（T7.6）、i18n 键对等
（T7.2）、PDF/Word 渲染（T7.3/T7.4）、字体回退（T7.5）、图表自动补生成
（T7.7）。文件系统通过 tmp_path 隔离。
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from docx import Document

from app import models
from app.charts import storage as chart_storage
from app.report import pdf_engine
from app.report.context import ReportContext, build_context
from app.report.filenames import clean_filename, report_filename
from app.report.i18n import STRINGS
from app.report.pdf_engine import render_pdf
from app.schemas import (
    CalculationRequest,
    LayerIn,
    RecordSaveIn,
    ReportRequest,
)
from app.services import record_service
from app.services.calculation_service import calculate
from app.services.report_service import (
    _ensure_chart_images,
    generate_report,
)
from app.services.seed_service import seed_default_data

if TYPE_CHECKING:
    from pathlib import Path


@pytest.fixture()
def record(db_session):
    """种子材料上保存一条完整计算记录（含匹配结果与 AI 记录）。"""
    seed_default_data(db_session)
    mats = (
        db_session.query(models.Material)
        .filter_by(builtin=True)
        .order_by(models.Material.name)
        .limit(2)
        .all()
    )
    layers = [
        LayerIn(material_id=mats[0].id, thickness=120, unit="um"),
        LayerIn(material_id=mats[1].id, thickness=50, unit="um"),
    ]
    calc = calculate(db_session, CalculationRequest(layers=layers))
    return record_service.save_record(
        db_session,
        RecordSaveIn(
            name="双层PE/EVA试验膜",
            layers=layers,
            thermal=calc.thermal,
            longwave=calc.longwave,
            par=calc.par,
            spectral_summary=calc.spectral_summary,
            degraded=calc.degraded,
            match_scores={
                "weights": {"spectral": 0.5, "env": 0.5},
                "results": [
                    {
                        "name": "番茄",
                        "spectral_score": 85.0,
                        "temperature_score": 90.0,
                        "humidity_score": 80.0,
                        "env_score": 85.0,
                        "total_score": 85.0,
                        "evaluated": ["光谱", "温度", "湿度"],
                    }
                ],
                "best": {"crop": "番茄", "score": 85.0},
            },
            ai_analysis=[
                {
                    "type": "analyze",
                    "language": "zh",
                    "question": None,
                    "answer": "PAR 加权透过率较高，适合喜光作物。",
                    "created_at": "2026-08-06T10:00:00",
                }
            ],
        ),
    )


@pytest.fixture()
def report_paths(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """报告/图表输出目录隔离到临时目录。"""
    charts = tmp_path / "charts"
    reports = tmp_path / "reports"
    monkeypatch.setattr(chart_storage, "CHARTS_DIR", charts)
    monkeypatch.setattr("app.services.report_service.CHARTS_DIR", charts)
    monkeypatch.setattr("app.services.report_service.REPORTS_DIR", reports)
    return reports


# ---- T7.1 上下文组装 ------------------------------------------------------------


def test_build_context_all_sections(db_session, record) -> None:
    """七部分数据齐全：方案/层/配置/热/光/匹配/AI/来源/参考文献。"""
    ctx = build_context(db_session, record, "zh")
    assert isinstance(ctx, ReportContext)
    assert ctx.scheme_name == "双层PE/EVA试验膜"
    assert ctx.layers and ctx.layers[0].material_name and ctx.layers[0].source
    assert ctx.config["wavelength_min_nm"] > 0
    assert ctx.thermal.get("thermal_conductivity") is not None
    assert ctx.longwave is not None and ctx.par is not None
    assert ctx.spectral_summary
    assert ctx.match_results and ctx.best_match == {"crop": "番茄", "score": 85.0}
    assert ctx.ai_entries and ctx.ai_entries[0].answer
    assert ctx.material_sources and ctx.references and ctx.disclaimers
    assert ctx.images == []


def test_build_context_missing_data_placeholder(db_session) -> None:
    """数据缺失时以空值占位，不抛错。"""
    seed_default_data(db_session)
    record = models.CalculationRecord(
        id="empty",
        name="空方案",
        config={},
        thermal_results={},
        optical_summary={},
        degraded={},
        match_scores={},
        ai_analysis=[],
        charts=[],
    )
    db_session.add(record)
    db_session.commit()
    ctx = build_context(db_session, record, "en")
    assert ctx.layers == []
    assert ctx.longwave is None and ctx.par is None
    assert ctx.match_results == [] and ctx.best_match is None
    assert ctx.ai_entries == []
    assert ctx.disclaimers and len(ctx.references) >= 3


# ---- T7.2 i18n 键对等 ----------------------------------------------------------


def test_i18n_keys_match_between_languages() -> None:
    """中英文案键一一对应，无遗漏。"""
    zh_keys = set(STRINGS["zh"])
    en_keys = set(STRINGS["en"])
    assert zh_keys == en_keys
    assert "report_title" in zh_keys
    assert "section_sources" in zh_keys


# ---- T7.6 文件名 ----------------------------------------------------------------


def test_clean_filename_illegal_chars() -> None:
    """Windows 非法字符全部清洗为下划线。"""
    assert clean_filename('a/b\\c:d*e?f"g<h>i|j') == "a_b_c_d_e_f_g_h_i_j"


def test_clean_filename_empty_fallback() -> None:
    """空白/空名回退占位名。"""
    assert clean_filename("   ") == "未命名方案"
    assert clean_filename("") == "未命名方案"


def test_report_filename_pattern() -> None:
    """命名规范：报告_方案名_语言_日期.扩展名。"""
    assert (
        report_filename("双层PE/EVA", "zh", "pdf", date="20260806")
        == "报告_双层PE_EVA_zh_20260806.pdf"
    )
    assert (
        report_filename("Green House", "en", "docx", date="20260806")
        == "报告_Green House_en_20260806.docx"
    )


# ---- T7.3/T7.4 渲染 ------------------------------------------------------------


def test_generate_report_pdf_real(db_session, record, report_paths) -> None:
    """真实渲染 PDF：文件生成、PDF 头正确。"""
    out = generate_report(
        db_session,
        ReportRequest(record_id=record.id, language="zh", format="pdf"),
    )
    path = report_paths / out.filename
    assert path.is_file()
    assert path.read_bytes()[:5] == b"%PDF-"
    assert out.size == path.stat().st_size
    assert "download" in out.url


def test_generate_report_docx_reopen(db_session, record, report_paths) -> None:
    """Word 渲染：python-docx 可重新打开，含表格。"""
    out = generate_report(
        db_session,
        ReportRequest(record_id=record.id, language="zh", format="docx"),
    )
    doc = Document(report_paths / out.filename)
    assert len(doc.tables) >= 3
    assert len(doc.paragraphs) > 10


def test_generate_report_english(db_session, record, report_paths) -> None:
    """英文 PDF 可生成（T7.5 字体栈走英文分支）。"""
    out = generate_report(
        db_session,
        ReportRequest(record_id=record.id, language="en", format="pdf"),
    )
    assert (report_paths / out.filename).read_bytes()[:5] == b"%PDF-"


# ---- T7.5 字体回退 --------------------------------------------------------------


def test_pdf_font_fallback_retries(db_session, record, report_paths, monkeypatch) -> None:
    """首次渲染抛字体错误 → 捕获并以 SimSun 栈重渲染成功。"""
    calls: list[str] = []
    real = pdf_engine._write_pdf  # noqa: SLF001  # 测试回退路径需注入首次失败

    def flaky(html: str) -> bytes:
        calls.append(html)
        if len(calls) == 1:
            raise RuntimeError("font load failed")
        return real(html)

    monkeypatch.setattr(pdf_engine, "_write_pdf", flaky)
    out = generate_report(
        db_session,
        ReportRequest(record_id=record.id, language="zh", format="pdf"),
    )
    assert out.size > 0
    assert len(calls) == 2
    assert "SimSun" in calls[1]  # 回退渲染使用 SimSun 字体栈


def test_render_pdf_fallback_exhausted_raises(record, monkeypatch) -> None:
    """回退渲染仍失败 → 异常上抛（由服务层转业务错误）。"""
    ctx = ReportContext(
        language="zh",
        scheme_name="x",
        created_at="",
        layers=[],
        config={},
        thermal={},
        longwave=None,
        par=None,
        spectral_summary={},
        degraded={},
        images=[],
        match_weights=None,
        match_results=[],
        best_match=None,
        ai_entries=[],
        material_sources=[],
        crop_sources=[],
        references=[],
        disclaimers=[],
    )

    def boom(html: str) -> bytes:
        raise RuntimeError("always fail")

    monkeypatch.setattr(pdf_engine, "_write_pdf", boom)
    with pytest.raises(RuntimeError):
        render_pdf(ctx)


# ---- T7.7 图表自动补生成 --------------------------------------------------------


def test_charts_auto_generated(db_session, record, report_paths) -> None:
    """记录无图表时，报告自动生成光谱/结构/匹配三张图并内嵌。"""
    assert not record.charts
    ctx = build_context(db_session, record, "zh")
    _ensure_chart_images(db_session, record, ctx)
    assert len(ctx.images) == 3
    captions = [image.caption for image in ctx.images]
    assert any("光谱" in cap for cap in captions)
    assert any("结构" in cap for cap in captions)
    assert any("匹配" in cap for cap in captions)
    assert all(image.data_uri.startswith("data:image/png;base64,") for image in ctx.images)
    assert record.charts  # 图表文件已关联记录（M4 联动清理）


def test_charts_skip_match_when_incomplete(db_session, record, report_paths) -> None:
    """匹配数据缺温度/湿度分项（旧记录）→ 不生成匹配图，其余照常。"""
    record.match_scores = {
        "results": [{"name": "番茄", "spectral_score": 85.0, "total_score": 85.0}]
    }
    db_session.commit()
    ctx = build_context(db_session, record, "zh")
    _ensure_chart_images(db_session, record, ctx)
    assert len(ctx.images) == 2
    assert all(image.data_uri.startswith("data:image/png;base64,") for image in ctx.images)


def test_chart_failure_uses_placeholder(db_session, record, report_paths, monkeypatch) -> None:
    """单张图表生成失败 → 占位说明，不阻断其余图表。"""
    from app.services import report_service

    def bad_render(*args, **kwargs):
        raise ValueError("render exploded")

    monkeypatch.setattr(report_service.chart_service, "render_spectrum_chart", bad_render)
    ctx = build_context(db_session, record, "zh")
    _ensure_chart_images(db_session, record, ctx)
    assert len(ctx.images) == 3
    assert not ctx.images[0].data_uri  # 光谱图占位
    assert ctx.images[1].data_uri and ctx.images[2].data_uri
