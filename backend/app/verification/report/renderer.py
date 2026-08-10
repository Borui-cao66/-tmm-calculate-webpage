"""V5 PDF 渲染（v5-report.md V5.4）。

基于 WeasyPrint：HTML + CSS 渲染为 PDF（复用业务报告 pdf_engine 的
平台库注册与字体回退策略）。图表以 base64 data URI 内嵌于 HTML。

字体回退：正常渲染抛异常时，捕获后以 SimSun 单一字体栈重新渲染一次；
仍失败则向上抛出（由 CLI/runner 统一处理）。
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING

from app.config import VERIFICATION_REPORTS_DIR, register_platform_libraries
from app.report.fonts import FONT_STACK_FALLBACK
from app.verification.report.template import render_verification_html

if TYPE_CHECKING:
    from app.verification.report.context import VerificationReportContext


def render_pdf(ctx: VerificationReportContext, *, font_stack: str | None = None) -> bytes:
    """渲染验证报告为 PDF 字节流。

    font_stack 覆盖 CSS 字体栈（默认 sans-serif）；SimSun 回退逻辑内部处理。
    """
    return _html_to_pdf(ctx, font_stack)


def report_path(timestamp: datetime | None = None) -> Path:
    """验证报告默认输出路径：data/verification_reports/verification_YYYYMMDD_HHMMSS.pdf。"""
    ts = timestamp or datetime.now()
    return VERIFICATION_REPORTS_DIR / f"verification_{ts:%Y%m%d_%H%M%S}.pdf"


def write_pdf(
    ctx: VerificationReportContext,
    *,
    output_path: Path | str | None = None,
) -> Path:
    """渲染 PDF 并落盘，返回输出路径。"""
    content = render_pdf(ctx)
    path = Path(output_path) if output_path else report_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return path


def _html_to_pdf(ctx: VerificationReportContext, font_stack: str | None) -> bytes:
    html = render_verification_html(ctx, css_font_stack=font_stack)
    try:
        return _write_pdf(html)
    except Exception:
        # 字体回退：以宋体单一字体栈重渲染一次；再失败则抛出
        if font_stack == FONT_STACK_FALLBACK:
            raise
        fallback_html = render_verification_html(
            ctx, css_font_stack=FONT_STACK_FALLBACK
        )
        return _write_pdf(fallback_html)


def _write_pdf(html: str) -> bytes:
    """注册 GTK 搜索路径后，用 WeasyPrint 渲染 PDF。"""
    register_platform_libraries()
    from weasyprint import HTML  # type: ignore[import-untyped]  # 延迟导入：须先注册 DLL 搜索路径

    return HTML(string=html).write_pdf()  # type: ignore[no-any-return]
