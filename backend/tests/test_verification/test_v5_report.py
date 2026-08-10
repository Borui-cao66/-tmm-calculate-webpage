"""V5 报告生成测试：HTML 模板 8 章节 + PDF 渲染 + 图表内嵌。"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from app.verification.common import (
    ComparisonSummary,
    SpectrumResult,
)
from app.verification.report.context import (
    CaseComparisonResult,
    ReferenceResult,
    VerificationReportContext,
)
from app.verification.report.renderer import render_pdf, report_path, write_pdf
from app.verification.report.template import render_verification_html

if TYPE_CHECKING:
    from pathlib import Path

# 固定样例数据（构造数据，非真实计算）
_WL = (400.0, 500.0, 600.0)
_SPECTRUM = SpectrumResult(
    wavelengths_nm=_WL,
    transmittance=(0.9, 0.85, 0.8),
    reflectance=(0.1, 0.15, 0.2),
    absorptance=(0.0, 0.0, 0.0),
)
_SUMMARY = ComparisonSummary(
    reference_name="analytic",
    t_pass_ratio=1.0,
    t_max_err=0.0,
    r_pass_ratio=1.0,
    r_max_err=0.0,
    a_pass_ratio=1.0,
    a_max_err=0.0,
    energy_max_dev=0.0,
    pass_=True,
    failures=(),
)


def _context(**overrides: object) -> VerificationReportContext:
    from app.verification.cases.builtin import builtin_cases

    c2 = next(c for c in builtin_cases() if c.case_id == "C2")
    case = CaseComparisonResult(
        case_id="C2",
        case_name=c2.name,
        description=c2.description,
        config=c2.config,
        layers=c2.layers,
        web=_SPECTRUM,
        references=(ReferenceResult(name="analytic", spectrum=_SPECTRUM),),
        summaries=(_SUMMARY,),
        images=(
            "data:image/png;base64,AAAA",
            "data:image/png;base64,BBBB",
        ),
    )
    ctx_kwargs: dict[str, object] = {
        "generated_at": "2026-08-07 10:00:00",
        "overall_pass": True,
    }
    ctx_kwargs.update(overrides)
    if "cases" not in ctx_kwargs:
        ctx_kwargs["cases"] = (case,)
    return VerificationReportContext(**ctx_kwargs)  # type: ignore[arg-type]


def test_template_contains_all_8_sections() -> None:
    """模板渲染含全部 8 章节标题。"""
    html = render_verification_html(_context())
    for title in (
        "1. 概述",
        "2. 配置快照",
        "3. 轨 A 解析对比",
        "4. 轨 B 软件对比",
        "5. 衍生指标验证",
        "6. 降级链验证",
        "7. 结论",
        "8. 附录",
    ):
        assert title in html


def test_template_escapes_user_text() -> None:
    """用户文本一律 HTML 转义（< > & 等）。"""
    ctx = _context(
        cases=(
            CaseComparisonResult(
                case_id="<script>",
                case_name='A&B"',
                description="<b>描述</b>",
                config=ctx_cfg(),
                layers=(),
                web=_SPECTRUM,
                references=(),
                summaries=(),
            ),
        )
    )
    html = render_verification_html(ctx)
    assert "<script>" not in html
    assert "&lt;script&gt;" in html


def ctx_cfg() -> object:
    from app.verification.common import CaseConfig

    return CaseConfig()


def test_template_missing_reference_does_not_raise() -> None:
    """基准不可用（unavailable）→ 渲染标注原因，不抛错。"""
    ctx = _context(
        cases=(
            CaseComparisonResult(
                case_id="C4",
                case_name="典型棚膜",
                description="材料算例",
                config=ctx_cfg(),
                layers=(),
                web=_SPECTRUM,
                references=(
                    ReferenceResult(
                        name="tmm_lib",
                        spectrum=_SPECTRUM,
                        mark="tmm 库未安装",
                        unavailable=True,
                    ),
                ),
                summaries=(),
            ),
        )
    )
    html = render_verification_html(ctx)
    assert "不可用" in html
    assert "tmm 库未安装" in html


def test_template_empty_cases_ok() -> None:
    """无算例时渲染不抛错，轨 A/轨 B 显示无可用算例。"""
    html = render_verification_html(_context(cases=()))
    assert "该轨无可用算例" in html


def test_template_embeds_images() -> None:
    """图表 data URI 内嵌于模板。"""
    html = render_verification_html(_context())
    assert "data:image/png;base64,AAAA" in html


def test_template_scalar_and_degrade_sections() -> None:
    """衍生指标与降级链数据渲染。"""
    case = CaseComparisonResult(
        case_id="C7",
        case_name="强吸收厚层",
        description="降级验证",
        config=ctx_cfg(),
        layers=(),
        web=_SPECTRUM,
        references=(),
        summaries=(),
        scalar_results=(("长波发射率", True, 1e-4),),
        degrade_note="波长 400~1000 nm 全部走 smatrix 降级链",
    )
    html = render_verification_html(_context(cases=(case,)))
    assert "长波发射率" in html
    assert "smatrix" in html


def test_render_pdf_output_starts_with_pdf_magic() -> None:
    """固定样例数据渲染 PDF 非空且以 %PDF 开头。"""
    content = render_pdf(_context())
    assert content.startswith(b"%PDF")
    assert len(content) > 100


def test_report_path_filename_pattern() -> None:
    """默认输出文件名符合 verification_YYYYMMDD_HHMMSS.pdf。"""
    from datetime import datetime

    path = report_path(datetime(2026, 8, 7, 9, 30, 15))
    assert path.name == "verification_20260807_093015.pdf"
    assert path.suffix == ".pdf"


def test_write_pdf_to_path(tmp_path: Path) -> None:
    """write_pdf 落盘并可读。"""
    target = tmp_path / "out" / "v.pdf"
    out = write_pdf(_context(), output_path=target)
    assert out == target
    assert target.read_bytes().startswith(b"%PDF")


@pytest.mark.parametrize(
    "image,expected",
    [
        ((), False),
        (("data:image/png;base64,AAAA",), True),
    ],
)
def test_report_images_passthrough(image: tuple[str, ...], expected: bool) -> None:
    """images 字段默认空；有值时可渲染。"""
    case = CaseComparisonResult(
        case_id="C2",
        case_name="单层透明膜",
        description="",
        config=ctx_cfg(),
        layers=(),
        web=_SPECTRUM,
        references=(ReferenceResult(name="analytic", spectrum=_SPECTRUM),),
        summaries=(_SUMMARY,),
        images=image,
    )
    html = render_verification_html(_context(cases=(case,)))
    assert ("data:image/png;base64,AAAA" in html) is expected
