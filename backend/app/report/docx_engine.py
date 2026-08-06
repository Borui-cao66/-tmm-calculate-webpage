"""Word 报告引擎（M7/T7.4 + T7.5）。

基于 python-docx：标题、表格、图片。字体按 T7.5 规则直接指定：
中文 SimSun，英文 Times New Roman；东亚字符统一落 SimSun。
图表由 ReportContext.images 的 base64 data URI 解码后插入。
"""

from __future__ import annotations

import base64
import io
from typing import TYPE_CHECKING, Any

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Inches, Pt

from app.report.fonts import DOCX_FONT_CN, docx_font
from app.report.i18n import tr

if TYPE_CHECKING:
    from collections.abc import Iterable

    from docx.document import Document as DocxDocument

    from app.report.context import ReportContext

_BODY_FONT_SIZE = Pt(10.5)
_HEADING_SIZE = Pt(13.5)
_COVER_SIZE = Pt(22)


def render_docx(ctx: ReportContext) -> bytes:
    """渲染报告为 docx 字节流。"""
    lang = ctx.language
    doc = Document()
    _setup_styles(doc, lang)
    _cover(doc, ctx)
    _section_scheme(doc, ctx)
    _section_results(doc, ctx)
    _section_charts(doc, ctx)
    _section_match(doc, ctx)
    _section_ai(doc, ctx)
    _section_sources(doc, ctx)
    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()


# ---- 字体与样式 ----------------------------------------------------------------


def _setup_styles(doc: DocxDocument, lang: str) -> None:
    """Normal 样式：字体名 + 东亚字体（SimSun）+ 正文字号。"""
    font_name = docx_font(lang)
    style = doc.styles["Normal"]
    style.font.name = font_name
    style.font.size = _BODY_FONT_SIZE
    style.element.rPr.rFonts.set(qn("w:eastAsia"), DOCX_FONT_CN)


def _set_font(
    run: Any, lang: str, *, size: Pt | None = None, bold: bool = False
) -> None:
    """设置 run 字体：西文按语言，东亚一律 SimSun。"""
    run.font.name = docx_font(lang)
    run.font.bold = bold
    if size is not None:
        run.font.size = size
    run._element.rPr.rFonts.set(qn("w:eastAsia"), DOCX_FONT_CN)  # noqa: SLF001


# ---- 通用辅助 ------------------------------------------------------------------


def _heading(doc: DocxDocument, text: str, lang: str) -> None:
    paragraph = doc.add_paragraph()
    run = paragraph.add_run(text)
    _set_font(run, lang, size=_HEADING_SIZE, bold=True)
    paragraph.paragraph_format.space_before = Pt(14)


def _kv_table(
    doc: DocxDocument, pairs: Iterable[tuple[str, str]], lang: str
) -> None:
    """键值两列表格。"""
    rows = list(pairs)
    if not rows:
        return
    table = doc.add_table(rows=len(rows), cols=2)
    table.style = "Table Grid"
    for index, (label, value) in enumerate(rows):
        cell_label = table.cell(index, 0).paragraphs[0]
        cell_value = table.cell(index, 1).paragraphs[0]
        _set_font(cell_label.add_run(label), lang, bold=True)
        _set_font(cell_value.add_run(value), lang)


def _grid_table(
    doc: DocxDocument,
    headers: list[str],
    rows: Iterable[list[str]],
    lang: str,
) -> None:
    """多列表格（首行为表头）。"""
    data = list(rows)
    if not data:
        return
    table = doc.add_table(rows=len(data) + 1, cols=len(headers))
    table.style = "Table Grid"
    for col, header in enumerate(headers):
        _set_font(table.cell(0, col).paragraphs[0].add_run(header), lang, bold=True)
    for row_index, row in enumerate(data, start=1):
        for col, value in enumerate(row):
            _set_font(
                table.cell(row_index, col).paragraphs[0].add_run(value), lang
            )


def _num(value: Any, digits: int = 2, lang: str = "zh") -> str:
    """数值格式化；None/非法 → 占位说明。"""
    if value is None:
        return tr(lang, "placeholder_missing")
    try:
        return f"{float(value):.{digits}f}"
    except (TypeError, ValueError):
        return tr(lang, "placeholder_missing")


def _numg(value: Any, lang: str = "zh") -> str:
    """紧凑数值格式化（%g）。"""
    if value is None:
        return tr(lang, "placeholder_missing")
    try:
        return f"{float(value):g}"
    except (TypeError, ValueError):
        return tr(lang, "placeholder_missing")


def _add_image(doc: DocxDocument, data_uri: str, lang: str) -> None:
    """解析 data URI 并插入图片。"""
    try:
        _, payload = data_uri.split(",", 1)
        image_bytes = base64.b64decode(payload)
    except (ValueError, TypeError):
        doc.add_paragraph(tr(lang, "placeholder_chart"))
        return
    doc.add_picture(io.BytesIO(image_bytes), width=Inches(6.3))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER


# ---- 章节 ---------------------------------------------------------------------


def _cover(doc: DocxDocument, ctx: ReportContext) -> None:
    lang = ctx.language
    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.paragraph_format.space_before = Pt(180)
    _set_font(title.add_run(tr(lang, "report_title")), lang, size=_COVER_SIZE, bold=True)

    subtitle = doc.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _set_font(subtitle.add_run(tr(lang, "report_subtitle")), lang, size=Pt(12))

    doc.add_paragraph()
    _kv_table(
        doc,
        [
            (tr(lang, "scheme"), ctx.scheme_name),
            (tr(lang, "cover_generated_at"), ctx.created_at),
        ],
        lang,
    )
    doc.add_page_break()  # type: ignore[no-untyped-call]


def _section_scheme(doc: DocxDocument, ctx: ReportContext) -> None:
    lang = ctx.language
    _heading(doc, tr(lang, "section_scheme"), lang)
    _heading(doc, tr(lang, "layers"), lang)
    _grid_table(
        doc,
        [tr(lang, "material"), tr(lang, "thickness"), tr(lang, "source")],
        [
            [
                layer.material_name,
                f"{_num(layer.thickness_um, 4, lang)} {tr(lang, 'unit_um')}",
                layer.source or tr(lang, "placeholder_missing"),
            ]
            for layer in ctx.layers
        ],
        lang,
    )
    cfg = ctx.config
    grid_label = (
        tr(lang, "grid_log") if cfg.get("grid_type") == "log" else tr(lang, "grid_linear")
    )
    _heading(doc, tr(lang, "config"), lang)
    _kv_table(
        doc,
        [
            (
                tr(lang, "wavelength_range"),
                f"{_numg(cfg.get('wavelength_min_nm'), lang)} – "
                f"{_numg(cfg.get('wavelength_max_nm'), lang)} nm",
            ),
            (tr(lang, "sample_points"), _numg(cfg.get("sample_points"), lang)),
            (tr(lang, "grid_type"), grid_label),
            (tr(lang, "incidence_angle"), f"{_numg(cfg.get('angle_incidence_deg'), lang)}°"),
            (
                tr(lang, "lw_band"),
                f"{_numg(cfg.get('lw_band_min_nm'), lang)} – "
                f"{_numg(cfg.get('lw_band_max_nm'), lang)} nm",
            ),
            (tr(lang, "blackbody_temp"), f"{_numg(cfg.get('blackbody_temp_k'), lang)} K"),
        ],
        lang,
    )


def _section_results(doc: DocxDocument, ctx: ReportContext) -> None:
    lang = ctx.language
    _heading(doc, tr(lang, "section_results"), lang)
    thermal = ctx.thermal
    _heading(doc, tr(lang, "thermal"), lang)
    _kv_table(
        doc,
        [
            (
                tr(lang, "total_thickness"),
                f"{_num(thermal.get('total_thickness_um'), 4, lang)} {tr(lang, 'unit_um')}",
            ),
            (
                tr(lang, "density"),
                f"{_num(thermal.get('density'), 1, lang)} {tr(lang, 'unit_kg_m3')}",
            ),
            (
                tr(lang, "specific_heat"),
                f"{_num(thermal.get('specific_heat'), 1, lang)} {tr(lang, 'unit_j_kgk')}",
            ),
            (
                tr(lang, "thermal_conductivity"),
                f"{_num(thermal.get('thermal_conductivity'), 3, lang)} {tr(lang, 'unit_w_mk')}",
            ),
        ],
        lang,
    )
    if ctx.longwave:
        _heading(doc, tr(lang, "longwave"), lang)
        _kv_table(
            doc,
            [
                (tr(lang, "emissivity"), _num(ctx.longwave.get("emissivity"), 3, lang)),
                (tr(lang, "absorptivity"), _num(ctx.longwave.get("absorptivity"), 3, lang)),
                (
                    tr(lang, "lw_band"),
                    f"{_numg(ctx.longwave.get('band_min_nm'), lang)} – "
                    f"{_numg(ctx.longwave.get('band_max_nm'), lang)} nm",
                ),
                (
                    tr(lang, "blackbody_temp"),
                    f"{_numg(ctx.longwave.get('blackbody_temp_k'), lang)} K",
                ),
            ],
            lang,
        )
    if ctx.par:
        _heading(doc, tr(lang, "par"), lang)
        _kv_table(
            doc,
            [
                (tr(lang, "par_t"), _num(ctx.par.get("t_par"), 3, lang)),
                (tr(lang, "par_t_w"), _num(ctx.par.get("t_par_w"), 3, lang)),
            ],
            lang,
        )
    spec = ctx.spectral_summary
    _heading(doc, tr(lang, "spectral_summary"), lang)
    _kv_table(
        doc,
        [
            (tr(lang, "uv"), _num(spec.get("uv_mean_t"), 3, lang)),
            (tr(lang, "visible"), _num(spec.get("visible_mean_t"), 3, lang)),
            (tr(lang, "nir"), _num(spec.get("nir_mean_t"), 3, lang)),
            (tr(lang, "lw"), _num(spec.get("longwave_mean_t"), 3, lang)),
        ],
        lang,
    )
    degraded = ctx.degraded
    _heading(doc, tr(lang, "degraded"), lang)
    if degraded.get("triggered"):
        rows = []
        for event in degraded.get("events") or []:
            if not isinstance(event, dict):
                continue
            rows.append(
                [
                    str(event.get("algorithm", "?")),
                    str(event.get("reason", "")),
                    f"{_numg(event.get('wavelength_min_nm'), lang)} – "
                    f"{_numg(event.get('wavelength_max_nm'), lang)} nm",
                ]
            )
        _grid_table(
            doc,
            [
                tr(lang, "degraded_algorithm"),
                tr(lang, "degraded_reason"),
                tr(lang, "degraded_range"),
            ],
            rows,
            lang,
        )
    else:
        doc.add_paragraph(tr(lang, "degraded_none"))


def _section_charts(doc: DocxDocument, ctx: ReportContext) -> None:
    lang = ctx.language
    _heading(doc, tr(lang, "section_charts"), lang)
    for index, image in enumerate(ctx.images, start=1):
        caption = f"{tr(lang, 'figure_number', n=index)}　{image.caption}"
        caption_paragraph = doc.add_paragraph()
        caption_paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        _set_font(caption_paragraph.add_run(caption), lang, size=Pt(9.5))
        if image.data_uri:
            _add_image(doc, image.data_uri, lang)
        else:
            doc.add_paragraph(tr(lang, "placeholder_chart"))


def _section_match(doc: DocxDocument, ctx: ReportContext) -> None:
    lang = ctx.language
    _heading(doc, tr(lang, "section_match"), lang)
    pairs: list[tuple[str, str]] = []
    if ctx.match_weights:
        weights = ctx.match_weights
        pairs.append(
            (
                tr(lang, "match_weights"),
                f"{tr(lang, 'spectral_weight')} "
                f"{_num(weights.get('spectral'), 2, lang)} / "
                f"{tr(lang, 'env_weight')} {_num(weights.get('env'), 2, lang)}",
            )
        )
    if ctx.best_match:
        best = ctx.best_match
        pairs.append(
            (
                tr(lang, "best_match"),
                f"{best.get('crop', '?')}（{_num(best.get('score'), 2, lang)}）",
            )
        )
    if pairs:
        _kv_table(doc, pairs, lang)
    if ctx.match_results:
        _grid_table(
            doc,
            [
                tr(lang, "match_rank"),
                tr(lang, "match_name"),
                tr(lang, "match_spectral"),
                tr(lang, "match_env"),
                tr(lang, "match_total"),
                tr(lang, "match_evaluated"),
            ],
            [
                [
                    str(index),
                    item.name,
                    _num(item.spectral, 2, lang),
                    _num(item.env, 2, lang),
                    _num(item.total, 2, lang),
                    "、".join(item.evaluated) if item.evaluated else tr(lang, "match_no_data"),
                ]
                for index, item in enumerate(ctx.match_results, start=1)
            ],
            lang,
        )
    else:
        doc.add_paragraph(tr(lang, "match_none"))


def _section_ai(doc: DocxDocument, ctx: ReportContext) -> None:
    lang = ctx.language
    _heading(doc, tr(lang, "section_ai"), lang)
    if not ctx.ai_entries:
        doc.add_paragraph(tr(lang, "ai_none"))
        return
    for entry in ctx.ai_entries:
        if entry.question:
            question = doc.add_paragraph()
            _set_font(
                question.add_run(f"{tr(lang, 'ai_question')}: {entry.question}"),
                lang,
                bold=True,
            )
        answer = doc.add_paragraph()
        _set_font(answer.add_run(entry.answer), lang)


def _section_sources(doc: DocxDocument, ctx: ReportContext) -> None:
    lang = ctx.language
    _heading(doc, tr(lang, "section_sources"), lang)

    def source_table(items: list[Any]) -> None:
        if items:
            _grid_table(doc, [tr(lang, "item_name"), tr(lang, "source")],
                        [[item.label, item.source] for item in items], lang)
        else:
            doc.add_paragraph(tr(lang, "placeholder_missing"))

    _heading(doc, tr(lang, "material_sources"), lang)
    source_table(ctx.material_sources)
    _heading(doc, tr(lang, "crop_sources"), lang)
    source_table(ctx.crop_sources)
    _heading(doc, tr(lang, "references"), lang)
    for index, (citation, note) in enumerate(ctx.references, start=1):
        doc.add_paragraph(f"{index}. {citation}（{note}）")
    _heading(doc, tr(lang, "disclaimers"), lang)
    for item in ctx.disclaimers:
        doc.add_paragraph(f"• {item}")
