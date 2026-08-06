"""报告 HTML 模板（M7/T7.1+T7.3）。

按 ReportContext 渲染 7 部分 HTML（含内嵌 CSS），供 WeasyPrint 转 PDF。
图表以 base64 data URI 内嵌；所有用户输入（方案名/材料名/来源/AI 文本）
一律 HTML 转义，避免破坏排版。CSS 遵循 T7.5 字体规则。
"""

from __future__ import annotations

import html as _html
from typing import TYPE_CHECKING, Any

from app.report.fonts import font_stack as resolve_font_stack
from app.report.i18n import tr

if TYPE_CHECKING:
    from app.report.context import ReportContext


def _esc(value: Any) -> str:
    """转义任意值为 HTML 安全文本。"""
    return _html.escape(str(value))


def _num(value: Any, digits: int = 2, lang: str = "zh") -> str:
    """数值格式化；None/非法 → 占位说明。"""
    if value is None:
        return _esc(tr(lang, "placeholder_missing"))
    try:
        return f"{float(value):.{digits}f}"
    except (TypeError, ValueError):
        return _esc(tr(lang, "placeholder_missing"))


def _numg(value: Any, lang: str = "zh") -> str:
    """紧凑数值格式化（%g）；None/非法 → 占位说明。"""
    if value is None:
        return _esc(tr(lang, "placeholder_missing"))
    try:
        return f"{float(value):g}"
    except (TypeError, ValueError):
        return _esc(tr(lang, "placeholder_missing"))


def _row(label: str, value: str) -> str:
    return f"<tr><th>{label}</th><td>{value}</td></tr>"


def _band_text(low: Any, high: Any, lang: str) -> str:
    """波长区间文本（nm）。"""
    return f"{_numg(low, lang)} – {_numg(high, lang)} nm"


def render_report_html(
    ctx: ReportContext, *, css_font_stack: str | None = None
) -> str:
    """渲染报告 HTML。css_font_stack 可覆盖（T7.5 回退重渲染）。"""
    lang = ctx.language
    stack = css_font_stack or resolve_font_stack(lang)
    t = lambda key, **fmt: _esc(tr(lang, key, **fmt))  # noqa: E731  # 模板内取词简写

    parts = [
        _cover(ctx, t),
        _section_scheme(ctx, t),
        _section_results(ctx, t),
        _section_charts(ctx, t),
        _section_match(ctx, t),
        _section_ai(ctx, t),
        _section_sources(ctx, t),
    ]

    css = f"""
@page {{
  size: A4;
  margin: 2cm 1.8cm;
  @bottom-center {{ content: counter(page); font-size: 9pt; color: #666; }}
}}
* {{ box-sizing: border-box; }}
body {{
  font-family: {stack};
  font-size: 10.5pt;
  line-height: 1.65;
  color: #222;
}}
h1 {{ font-size: 20pt; margin: 0 0 8pt 0; }}
h2 {{ font-size: 13.5pt; margin: 18pt 0 8pt 0; padding-bottom: 4pt;
     border-bottom: 1.5px solid #4a7ea8; color: #1f3b57; }}
h3 {{ font-size: 11pt; margin: 12pt 0 5pt 0; color: #333; }}
table {{ width: 100%; border-collapse: collapse; margin: 6pt 0 10pt 0; }}
th, td {{ border: 1px solid #bbb; padding: 4pt 7pt; text-align: left; }}
th {{ background: #eef3f8; font-weight: 600; }}
.cover {{
  text-align: center;
  page-break-after: always;
  padding-top: 34%;
}}
.cover h1 {{ color: #1f3b57; }}
.cover .subtitle {{ color: #4a7ea8; font-size: 12pt; margin-bottom: 40pt; }}
.cover table {{ width: 60%; margin: 0 auto; }}
img.chart {{ max-width: 100%; height: auto; }}
figure {{ margin: 10pt 0; text-align: center; }}
figcaption {{ font-size: 9.5pt; color: #555; margin-top: 3pt; }}
.missing {{ color: #888; font-style: italic; }}
.ai-block {{ margin: 6pt 0 12pt 0; }}
.ai-q {{ font-weight: 600; margin-bottom: 2pt; }}
.ai-a {{ white-space: pre-wrap; font-size: 10pt; }}
.small {{ font-size: 9pt; color: #666; }}
"""

    return (
        '<!DOCTYPE html><html lang="' + lang + '"><head><meta charset="utf-8">'
        f"<title>{_esc(ctx.scheme_name)}</title><style>{css}</style></head><body>"
        + "\n".join(parts)
        + "</body></html>"
    )


def _cover(ctx: ReportContext, t: Any) -> str:
    lang = ctx.language
    return f"""
<section class="cover">
  <h1>{t('report_title')}</h1>
  <div class="subtitle">{t('report_subtitle')}</div>
  <table>
    {_row(_esc(tr(lang, 'scheme')), _esc(ctx.scheme_name))}
    {_row(_esc(tr(lang, 'cover_generated_at')), _esc(ctx.created_at))}
  </table>
</section>"""


def _section_scheme(ctx: ReportContext, t: Any) -> str:
    lang = ctx.language
    layer_rows = [
        "<tr>"
        f"<td>{_esc(layer.material_name)}</td>"
        f"<td>{_num(layer.thickness_um, 4, lang)} {_esc(tr(lang, 'unit_um'))}</td>"
        f"<td>{_esc(layer.source or tr(lang, 'placeholder_missing'))}</td>"
        "</tr>"
        for layer in ctx.layers
    ]
    layers_table = (
        f"<h3>{t('layers')}</h3>"
        f"<table><tr><th>{t('material')}</th><th>{t('thickness')}</th>"
        f"<th>{t('source')}</th></tr>{''.join(layer_rows)}</table>"
        if layer_rows
        else f"<p class='missing'>{t('placeholder_missing')}</p>"
    )

    cfg = ctx.config
    grid_label = tr(lang, "grid_log") if cfg.get("grid_type") == "log" else tr(lang, "grid_linear")
    config_table = f"""
<h3>{t('config')}</h3>
<table>
  {_row(_esc(tr(lang, 'wavelength_range')),
        _band_text(cfg.get('wavelength_min_nm'), cfg.get('wavelength_max_nm'), lang))}
  {_row(_esc(tr(lang, 'sample_points')), _numg(cfg.get('sample_points'), lang))}
  {_row(_esc(tr(lang, 'grid_type')), _esc(grid_label))}
  {_row(_esc(tr(lang, 'incidence_angle')),
        f"{_numg(cfg.get('angle_incidence_deg'), lang)}°")}
  {_row(_esc(tr(lang, 'lw_band')),
        _band_text(cfg.get('lw_band_min_nm'), cfg.get('lw_band_max_nm'), lang))}
  {_row(_esc(tr(lang, 'blackbody_temp')), f"{_numg(cfg.get('blackbody_temp_k'), lang)} K")}
</table>"""
    return f"<h2>{t('section_scheme')}</h2>{layers_table}{config_table}"


def _section_results(ctx: ReportContext, t: Any) -> str:
    lang = ctx.language
    thermal = ctx.thermal

    thermal_rows = (
        "<tr>"
        f"<td>{_esc(tr(lang, 'total_thickness'))}</td>"
        f"<td>{_num(thermal.get('total_thickness_um'), 4, lang)} {_esc(tr(lang, 'unit_um'))}</td>"
        "</tr>"
        "<tr>"
        f"<td>{_esc(tr(lang, 'density'))}</td>"
        f"<td>{_num(thermal.get('density'), 1, lang)} {_esc(tr(lang, 'unit_kg_m3'))}</td>"
        "</tr>"
        "<tr>"
        f"<td>{_esc(tr(lang, 'specific_heat'))}</td>"
        f"<td>{_num(thermal.get('specific_heat'), 1, lang)} {_esc(tr(lang, 'unit_j_kgk'))}</td>"
        "</tr>"
        "<tr>"
        f"<td>{_esc(tr(lang, 'thermal_conductivity'))}</td>"
        f"<td>{_num(thermal.get('thermal_conductivity'), 3, lang)} "
        f"{_esc(tr(lang, 'unit_w_mk'))}</td>"
        "</tr>"
    )

    longwave_html = ""
    if ctx.longwave:
        longwave_html = f"""
<h3>{t('longwave')}</h3>
<table>
  {_row(_esc(tr(lang, 'emissivity')), _num(ctx.longwave.get('emissivity'), 3, lang))}
  {_row(_esc(tr(lang, 'absorptivity')), _num(ctx.longwave.get('absorptivity'), 3, lang))}
  {_row(_esc(tr(lang, 'lw_band')),
        _band_text(ctx.longwave.get('band_min_nm'), ctx.longwave.get('band_max_nm'), lang))}
  {_row(_esc(tr(lang, 'blackbody_temp')), f"{_numg(ctx.longwave.get('blackbody_temp_k'), lang)} K")}
</table>"""

    par_html = ""
    if ctx.par:
        par_html = f"""
<h3>{t('par')}</h3>
<table>
  {_row(_esc(tr(lang, 'par_t')), _num(ctx.par.get('t_par'), 3, lang))}
  {_row(_esc(tr(lang, 'par_t_w')), _num(ctx.par.get('t_par_w'), 3, lang))}
</table>"""

    spec = ctx.spectral_summary
    bands = (
        ("uv", spec.get("uv_mean_t")),
        ("visible", spec.get("visible_mean_t")),
        ("nir", spec.get("nir_mean_t")),
        ("lw", spec.get("longwave_mean_t")),
    )
    band_rows = "".join(
        f"<tr><td>{_esc(tr(lang, key))}</td><td>{_num(value, 3, lang)}</td></tr>"
        for key, value in bands
    )
    spectral_html = f"<h3>{t('spectral_summary')}</h3><table>{band_rows}</table>"

    degraded = ctx.degraded
    if degraded.get("triggered"):
        event_rows = []
        for event in degraded.get("events") or []:
            if not isinstance(event, dict):
                continue
            event_rows.append(
                "<tr>"
                f"<td>{_esc(event.get('algorithm', '?'))}</td>"
                f"<td>{_esc(str(event.get('reason', '')))}</td>"
                f"<td>{_numg(event.get('wavelength_min_nm'), lang)} – "
                f"{_numg(event.get('wavelength_max_nm'), lang)} nm</td>"
                "</tr>"
            )
        degraded_html = (
            f"<h3>{t('degraded')}</h3>"
            "<table><tr>"
            f"<th>{t('degraded_algorithm')}</th><th>{t('degraded_reason')}</th>"
            f"<th>{t('degraded_range')}</th>"
            f"</tr>{''.join(event_rows)}</table>"
        )
    else:
        degraded_html = f"<h3>{t('degraded')}</h3><p>{t('degraded_none')}</p>"

    return (
        f"<h2>{t('section_results')}</h2>"
        f"<h3>{t('thermal')}</h3><table>{thermal_rows}</table>"
        f"{longwave_html}{par_html}{spectral_html}{degraded_html}"
    )


def _section_charts(ctx: ReportContext, t: Any) -> str:
    lang = ctx.language
    figures = []
    for index, image in enumerate(ctx.images, start=1):
        caption = f"{tr(lang, 'figure_number', n=index)}　{image.caption}"
        if image.data_uri:
            figures.append(
                "<figure>"
                f"<img class='chart' src='{_esc(image.data_uri)}' alt='{_esc(caption)}'>"
                f"<figcaption>{_esc(caption)}</figcaption>"
                "</figure>"
            )
        else:
            figures.append(
                f"<p class='missing'>{_esc(caption)} — {t('placeholder_chart')}</p>"
            )
    body = "".join(figures) if figures else f"<p class='missing'>{t('placeholder_missing')}</p>"
    return f"<h2>{t('section_charts')}</h2>{body}"


def _section_match(ctx: ReportContext, t: Any) -> str:
    lang = ctx.language
    lines = []
    if ctx.match_weights:
        lines.append(
            _row(
                _esc(tr(lang, "match_weights")),
                f"{t('spectral_weight')} {_num(ctx.match_weights.get('spectral'), 2, lang)} / "
                f"{t('env_weight')} {_num(ctx.match_weights.get('env'), 2, lang)}",
            )
        )
    if ctx.best_match:
        best = ctx.best_match
        lines.append(
            _row(
                _esc(tr(lang, "best_match")),
                f"{_esc(best.get('crop', '?'))}（{_num(best.get('score'), 2, lang)}）",
            )
        )
    weight_block = f"<table>{''.join(lines)}</table>" if lines else ""

    if ctx.match_results:
        rows = []
        for index, item in enumerate(ctx.match_results, start=1):
            evaluated = (
                "、".join(_esc(part) for part in item.evaluated)
                if item.evaluated
                else _esc(tr(lang, "match_no_data"))
            )
            rows.append(
                "<tr>"
                f"<td>{index}</td>"
                f"<td>{_esc(item.name)}</td>"
                f"<td>{_num(item.spectral, 2, lang)}</td>"
                f"<td>{_num(item.env, 2, lang)}</td>"
                f"<td>{_num(item.total, 2, lang)}</td>"
                f"<td>{evaluated}</td>"
                "</tr>"
            )
        table = (
            "<table><tr>"
            f"<th>{t('match_rank')}</th><th>{t('match_name')}</th>"
            f"<th>{t('match_spectral')}</th><th>{t('match_env')}</th>"
            f"<th>{t('match_total')}</th><th>{t('match_evaluated')}</th>"
            f"</tr>{''.join(rows)}</table>"
        )
    else:
        table = f"<p class='missing'>{t('match_none')}</p>"
    return f"<h2>{t('section_match')}</h2>{weight_block}{table}"


def _section_ai(ctx: ReportContext, t: Any) -> str:
    if not ctx.ai_entries:
        return (
            f"<h2>{t('section_ai')}</h2>"
            f"<p class='missing'>{t('ai_none')}</p>"
        )
    blocks = []
    for entry in ctx.ai_entries:
        parts = ["<div class='ai-block'>"]
        if entry.question:
            parts.append(
                f"<div class='ai-q'>{t('ai_question')}: {_esc(entry.question)}</div>"
            )
        parts.append(f"<div class='ai-a'>{_esc(entry.answer)}</div>")
        if entry.created_at:
            parts.append(f"<div class='small'>{_esc(entry.created_at)}</div>")
        parts.append("</div>")
        blocks.append("".join(parts))
    return f"<h2>{t('section_ai')}</h2>{''.join(blocks)}"


def _section_sources(ctx: ReportContext, t: Any) -> str:
    def source_list(items: list[Any]) -> str:
        rows = [
            "<tr>"
            f"<td>{_esc(item.label)}</td><td>{_esc(item.source)}</td>"
            "</tr>"
            for item in items
        ]
        if rows:
            return f"<table>{''.join(rows)}</table>"
        return f"<p class='missing'>{t('placeholder_missing')}</p>"

    ref_rows = [
        f"<li>{_esc(citation)} <span class='small'>（{_esc(note)}）</span></li>"
        for citation, note in ctx.references
    ]
    disclaimer_items = "".join(f"<li>{_esc(item)}</li>" for item in ctx.disclaimers)

    return f"""
<h2>{t('section_sources')}</h2>
<h3>{t('material_sources')}</h3>{source_list(ctx.material_sources)}
<h3>{t('crop_sources')}</h3>{source_list(ctx.crop_sources)}
<h3>{t('references')}</h3>
<ol>{''.join(ref_rows)}</ol>
<h3>{t('disclaimers')}</h3>
<ul>{disclaimer_items}</ul>"""
