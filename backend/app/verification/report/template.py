"""V5 报告 HTML 模板（独立于业务报告模板）。

对应 test.md §7 的 8 章节：
1 概述 / 2 配置快照 / 3 轨 A 解析对比 / 4 轨 B 软件对比 /
5 衍生指标验证 / 6 降级链验证 / 7 结论 / 8 附录。
所有用户数据一律 HTML 转义；图表以 base64 data URI 内嵌。
css_font_stack 可覆盖（PDF 渲染字体回退时使用）。
"""

from __future__ import annotations

import html as _html
from typing import TYPE_CHECKING, Any

from app.verification.common import (
    ENERGY_DEV_THRESHOLD,
    PASS_RATIO_MIN,
    REL_ERR_MAX,
    REL_ERR_THRESHOLD,
)

if TYPE_CHECKING:
    from app.verification.report.context import VerificationReportContext

# 轨 A（解析）与轨 B（参考软件）的基准来源标识
_TRACK_A = ("analytic",)
_TRACK_B = ("tmm_lib", "openfilters")

_PASS_TEXT = "✅ 达标"
_FAIL_TEXT = "❌ 未达标"


def _esc(value: Any) -> str:
    """转义任意值为 HTML 安全文本。"""
    return _html.escape(str(value))


def _ratio(value: float) -> str:
    """达标率百分比显示。"""
    return f"{value * 100:.1f}%"


def _th(td: str) -> str:
    return f"<td>{td}</td>"


def _row_th(label: str) -> str:
    return f"<th>{label}</th>"


def _summary_row(summary: Any) -> str:
    """单基准判定汇总行。"""
    status = _PASS_TEXT if summary.pass_ else _FAIL_TEXT
    return (
        "<tr>"
        + _row_th(summary.reference_name)
        + _th(status)
        + _th(_ratio(summary.t_pass_ratio) + f"（{summary.t_max_err:.2e}）")
        + _th(_ratio(summary.r_pass_ratio) + f"（{summary.r_max_err:.2e}）")
        + _th(_ratio(summary.a_pass_ratio) + f"（{summary.a_max_err:.2e}）")
        + _th(f"{summary.energy_max_dev:.2e}")
        + "</tr>"
    )


def _track_header() -> str:
    """基准判定汇总表头。"""
    return (
        "<tr>"
        "<th>基准</th><th>判定</th>"
        "<th>T 达标率（最大误差）</th><th>R 达标率（最大误差）</th>"
        "<th>A 达标率（最大误差）</th><th>能量偏差 max</th>"
        "</tr>"
    )


def _images_block(images: tuple[str, ...]) -> str:
    """图表 data URI 渲染块（叠图/偏差曲线各一对）。"""
    return "".join(
        f"<figure><img src='{_esc(uri)}' alt='验证图表'></figure>"
        for uri in images
    )


def _layers_snapshot(case: Any) -> str:
    """算例层结构快照文本。"""
    layers = case.layers
    if not layers:
        return "无膜层（裸界面）"
    return "<br>".join(
        f"层 {i + 1}：{_esc(layer.thickness_nm)} nm，"
        f"{_esc(str(layer.n)) if layer.n is not None else _esc(layer.material_name or '-')}"
        for i, layer in enumerate(layers)
    )


def _section_overview(ctx: VerificationReportContext, overall: str) -> str:
    """§1 概述：验证对象、判定标准、总体结论。"""
    return f"""
<h2>1. 概述</h2>
<p>验证对象：网页计算管线（calculation_service.calculate）输出的光学性能与
   基准软件（解析公式 / Python tmm 库 / OpenFilters）的逐点对比。
   判定标准：相对误差 &lt; {REL_ERR_THRESHOLD:g} 达标，达标率 ≥ {PASS_RATIO_MIN:.0%}，
   最大相对误差 &lt; {REL_ERR_MAX:g}，能量守恒偏差 &lt; {ENERGY_DEV_THRESHOLD:.1%}。</p>
<p>生成时间：{_esc(ctx.generated_at)}　算例数：{len(ctx.cases)}</p>
<p>总体结论：<strong>{overall}</strong></p>"""


def _section_config(ctx: VerificationReportContext) -> str:
    """§2 配置快照：全局计算参数 + 各算例结构。"""
    first = ctx.cases[0].config if ctx.cases else None
    if first is not None:
        snapshot = (
            f"入射介质 n0={_esc(first.n0)}，"
            f"出射介质 n_out={_esc(first.n_out)}，"
            f"入射角={_esc(first.angle_deg)}°，"
            f"偏振={_esc(first.polarization)}。"
        )
    else:
        snapshot = "无可用算例。"
    case_blocks = [
        f"<h4>{_esc(case.case_id)}：{_esc(case.case_name)}</h4>"
        f"<p>{_esc(case.description)}</p>"
        f"<p>层结构：{_layers_snapshot(case)}</p>"
        for case in ctx.cases
    ]
    return (
        f"<h2>2. 配置快照</h2><p>{snapshot}</p>"
        + ("".join(case_blocks) if case_blocks else "<p>无算例。</p>")
    )


def _section_track(
    ctx: VerificationReportContext,
    track_keys: tuple[str, ...],
    title: str,
) -> str:
    """§3/§4：单轨对比（汇总表 + 每算例图表）。

    基准不可用（ReferenceUnavailable）的基准来源在算例下标注原因。
    """
    blocks: list[str] = [f"<h2>{title}</h2>"]
    hit = False
    for case in ctx.cases:
        case_refs = [r for r in case.references if r.name in track_keys]
        if not case_refs:
            continue
        hit = True
        blocks.append(f"<h4>{_esc(case.case_id)}：{_esc(case.case_name)}</h4>")

        # 基准不可用标注（缺数据/未安装），不产生判定
        unavailable = [r for r in case_refs if r.unavailable]
        if unavailable:
            blocks.append(
                "<p class='missing'>"
                + "<br>".join(
                    f"基准「{_esc(r.name)}」不可用：{_esc(r.mark)}"
                    for r in unavailable
                )
                + "</p>"
            )

        # 判定汇总（仅可用基准；images 与 summaries 同序，每基准两张图）
        summary_by_name = {s.reference_name: s for s in case.summaries}
        rows = []
        images: list[str] = []
        for i, ref in enumerate(case_refs):
            summary = summary_by_name.get(ref.name)
            if summary is None:
                continue
            rows.append(_summary_row(summary))
            images.extend(case.images[2 * i : 2 * i + 2])
        if rows:
            blocks.append(
                "<table border='1' cellpadding='4' style='border-collapse:collapse'>"
                + _track_header()
                + "".join(rows)
                + "</table>"
            )
        if images:
            blocks.append(_images_block(tuple(images)))

    if not hit:
        blocks.append("<p class='missing'>该轨无可用算例。</p>")
    return "\n".join(blocks)


def _section_scalars(ctx: VerificationReportContext) -> str:
    """§5 衍生指标验证：长波发射率 / PAR / 热性能等标量指标汇总。"""
    rows: list[str] = []
    for case in ctx.cases:
        for label, ok, err in case.scalar_results:
            rows.append(
                "<tr>"
                + _row_th(_esc(case.case_id))
                + _row_th(_esc(label))
                + _th(_PASS_TEXT if ok else _FAIL_TEXT)
                + _th(f"{err:.2e}")
                + "</tr>"
            )
    if rows:
        table = (
            "<table border='1' cellpadding='4' style='border-collapse:collapse'>"
            "<tr><th>算例</th><th>指标</th><th>判定</th><th>相对误差</th></tr>"
            + "".join(rows)
            + "</table>"
        )
    else:
        table = "<p class='missing'>本次验证未执行衍生指标比对（无对应基准数据）。</p>"
    return f"<h2>5. 衍生指标验证</h2>{table}"


def _section_degrade(ctx: VerificationReportContext) -> str:
    """§6 降级链验证：期望/实际触发降级算法的算例说明。"""
    notes = [(case, case.degrade_note) for case in ctx.cases if case.degrade_note]
    if notes:
        blocks = []
        for case, note in notes:
            blocks.append(
                f"<p><strong>{_esc(case.case_id)}：{_esc(case.case_name)}</strong>"
                f"　{_esc(note)}</p>"
            )
        body = "\n".join(blocks)
    else:
        body = "<p class='missing'>本次验证无降级链触发算例。</p>"
    return f"<h2>6. 降级链验证</h2>{body}"


def _section_conclusion(overall: str) -> str:
    """§7 结论。"""
    return f"<h2>7. 结论</h2><p>总体：<strong>{overall}</strong></p>"


def _section_appendix() -> str:
    """§8 附录：复现方式。"""
    return (
        "<h2>8. 附录</h2>"
        "<p>复现方式：python -m app.verification.cli run。</p>"
    )


def render_verification_html(
    ctx: VerificationReportContext,
    *,
    css_font_stack: str | None = None,
) -> str:
    """渲染验证报告 HTML（供 WeasyPrint 转 PDF）。

    css_font_stack 可覆盖默认字体栈（PDF 引擎 SimSun 回退时使用）。
    """
    overall = _PASS_TEXT if ctx.overall_pass else _FAIL_TEXT
    stack = css_font_stack or "sans-serif"
    sections = [
        _section_overview(ctx, overall),
        _section_config(ctx),
        _section_track(ctx, _TRACK_A, "3. 轨 A 解析对比（解析公式基准）"),
        _section_track(ctx, _TRACK_B, "4. 轨 B 软件对比（参考软件基准）"),
        _section_scalars(ctx),
        _section_degrade(ctx),
        _section_conclusion(overall),
        _section_appendix(),
    ]

    skipped_html = (
        "<h3>跳过的算例</h3><ul>"
        + "".join(f"<li>{_esc(reason)}</li>" for reason in ctx.skipped)
        + "</ul>"
        if ctx.skipped
        else ""
    )
    notes_html = (
        "<h3>备注</h3><ul>"
        + "".join(f"<li>{_esc(note)}</li>" for note in ctx.notes)
        + "</ul>"
        if ctx.notes
        else ""
    )
    # 跳过与备注并入 §2（配置快照之后），保持 8 章节编号稳定
    sections[1] += f"{skipped_html}{notes_html}"

    return f"""<!DOCTYPE html>
<html lang="zh">
<head>
<meta charset="utf-8">
<title>验证报告</title>
<style>
  body {{ font-family: {stack}; margin: 2cm; font-size: 12px; line-height: 1.6; }}
  h1 {{ font-size: 20px; border-bottom: 2px solid #333; padding-bottom: 8px; }}
  h2 {{ font-size: 16px; margin-top: 24px; }}
  h3 {{ font-size: 14px; margin-top: 16px; }}
  h4 {{ font-size: 13px; }}
  table {{ border-collapse: collapse; margin: 8px 0; font-size: 11px; }}
  th, td {{ border: 1px solid #999; padding: 4px 8px; text-align: left; }}
  th {{ background: #f0f0f0; }}
  img {{ max-width: 100%; }}
  .missing {{ color: #888; font-style: italic; }}
  figure {{ margin: 8px 0; text-align: center; }}
</style>
</head>
<body>
  <h1>计算结果正确性验证报告</h1>
  {"".join(sections)}
</body>
</html>"""
