"""PDF 报告引擎（M7/T7.3 + T7.5）。

基于 WeasyPrint：HTML + CSS 渲染为 PDF。图表以 base64 data URI
内嵌于 HTML（由 ReportContext.images 提供）。WeasyPrint 依赖 GTK
运行时，导入前先注册平台库搜索路径（config.register_platform_libraries）。

字体回退（T7.5）：正常渲染抛异常时，捕获后以 SimSun 单一字体栈
重新渲染一次；仍失败则向上抛出，由服务层转统一业务错误。
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from app.config import register_platform_libraries
from app.report.fonts import FONT_STACK_FALLBACK
from app.report.html_template import render_report_html

if TYPE_CHECKING:
    from app.report.context import ReportContext


def render_pdf(ctx: ReportContext, *, font_stack: str | None = None) -> bytes:
    """渲染报告为 PDF 字节流。

    font_stack 覆盖 CSS 字体栈（默认按语言）；T7.5 回退逻辑内部处理。
    """
    return _html_to_pdf(ctx, font_stack)


def _html_to_pdf(ctx: ReportContext, font_stack: str | None) -> bytes:
    html = render_report_html(ctx, css_font_stack=font_stack)
    try:
        return _write_pdf(html)
    except Exception:
        # T7.5 字体错误回退：以宋体单一字体栈重渲染一次；再失败则抛出
        if font_stack == FONT_STACK_FALLBACK:
            raise
        fallback_html = render_report_html(
            ctx, css_font_stack=FONT_STACK_FALLBACK
        )
        return _write_pdf(fallback_html)


def _write_pdf(html: str) -> bytes:
    """注册 GTK 搜索路径后，用 WeasyPrint 渲染 PDF。"""
    register_platform_libraries()
    from weasyprint import HTML  # type: ignore[import-untyped]  # 延迟导入：须先注册 DLL 搜索路径

    return HTML(string=html).write_pdf()  # type: ignore[no-any-return]
