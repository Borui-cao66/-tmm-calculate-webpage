"""报告文案 i18n 表（M7/T7.2，zh/en）。

报告 7 个章节（封面/方案信息/计算结果/科研图表/作物匹配/AI 分析/
数据来源与参考文献）的标题、表头、图注、免责声明等键值文案统一由此表
提供；用户输入内容（方案名、材料名等）原样保留，不参与翻译。

键值规则与 app.charts.i18n 一致：中英两表键一一对应，缺省回退中文
再回退键名，支持 `{v}` 数值格式化。
"""

from __future__ import annotations

LANG_ZH = "zh"
LANG_EN = "en"
SUPPORTED_LANGS = (LANG_ZH, LANG_EN)

STRINGS: dict[str, dict[str, str]] = {
    LANG_ZH: {
        # ---- 封面 ----
        "report_title": "复合薄膜性能计算报告",
        "report_subtitle": "农业温室覆盖膜光学与热性能分析",
        "scheme": "方案名称",
        "generated_at": "生成时间",
        "cover_generated_at": "生成日期",
        # ---- 章节标题 ----
        "section_scheme": "一、方案信息",
        "section_results": "二、计算结果",
        "section_charts": "三、科研图表",
        "section_match": "四、作物匹配",
        "section_ai": "五、AI 分析",
        "section_sources": "六、数据来源与参考文献",
        # ---- 方案信息 ----
        "layers": "层结构",
        "material": "材料",
        "thickness": "厚度",
        "source": "数据来源",
        "total_thickness": "总厚度",
        "config": "计算配置",
        "wavelength_range": "波长范围",
        "sample_points": "采样点数",
        "incidence_angle": "入射角",
        "lw_band": "长波波段",
        "blackbody_temp": "黑体温度",
        "grid_type": "波长网格",
        "grid_linear": "线性",
        "grid_log": "对数",
        "config_default": "默认",
        # ---- 计算结果 ----
        "thermal": "热性能",
        "density": "密度",
        "specific_heat": "比热容",
        "thermal_conductivity": "导热系数",
        "layer_details": "各层明细",
        "longwave": "长波光学（基尔霍夫）",
        "emissivity": "发射率",
        "absorptivity": "吸收率",
        "par": "PAR 光合有效辐射",
        "par_t": "PAR 平均透过率",
        "par_t_w": "PAR 加权透过率（McCree RQE）",
        "spectral_summary": "分段平均透过率",
        "uv": "紫外 (300–400nm)",
        "visible": "可见 (400–700nm)",
        "nir": "近红外 (700–2500nm)",
        "lw": "长波 (8000–14000nm)",
        "degraded": "算法降级说明",
        "degraded_none": "未触发降级（全程采用首选 TMM 算法）",
        "degraded_algorithm": "采用算法",
        "degraded_reason": "原因",
        "degraded_range": "波长范围",
        # ---- 科研图表 ----
        "chart_spectrum": "光谱透过率 / 反射率 / 吸收率曲线",
        "chart_structure": "多层复合膜结构示意图",
        "chart_match": "作物匹配得分",
        # ---- 图表编号 ----
        "figure_number": "图 {n}",
        # ---- 作物匹配 ----
        "match_weights": "匹配权重",
        "spectral_weight": "光谱权重",
        "env_weight": "环境权重",
        "best_match": "最佳匹配作物",
        "match_rank": "排名",
        "match_name": "作物",
        "match_spectral": "光谱分",
        "match_env": "环境分",
        "match_total": "综合分",
        "match_evaluated": "已评估",
        "match_no_data": "数据不足",
        "match_none": "未进行作物匹配",
        # ---- AI 分析 ----
        "ai_analyze": "一键分析",
        "ai_chat": "追问对话",
        "ai_question": "问题",
        "ai_answer": "回答",
        "ai_none": "未进行 AI 分析",
        "ai_no_key": "（未配置 AI 密钥，跳过分析）",
        # ---- 数据来源与参考文献 ----
        "material_sources": "材料数据来源",
        "crop_sources": "作物数据来源",
        "item_name": "条目",
        "references": "参考文献",
        "disclaimers": "免责声明",
        "algorithm_note": "算法说明",
        # ---- 占位 ----
        "placeholder_missing": "（暂无数据）",
        "placeholder_chart": "（图表生成失败）",
        # ---- 单位 ----
        "unit_um": "μm",
        "unit_c": "℃",
        "unit_pct": "%",
        "unit_w_mk": "W/(m·K)",
        "unit_kg_m3": "kg/m³",
        "unit_j_kgk": "J/(kg·K)",
        "unit_k": "K",
    },
    LANG_EN: {
        # ---- Cover ----
        "report_title": "Multilayer Film Performance Report",
        "report_subtitle": "Optical and Thermal Analysis for Greenhouse Cover Films",
        "scheme": "Scheme",
        "generated_at": "Generated",
        "cover_generated_at": "Date",
        # ---- Sections ----
        "section_scheme": "1. Scheme Information",
        "section_results": "2. Calculation Results",
        "section_charts": "3. Scientific Charts",
        "section_match": "4. Crop Matching",
        "section_ai": "5. AI Analysis",
        "section_sources": "6. Data Sources and References",
        # ---- Scheme info ----
        "layers": "Layer structure",
        "material": "Material",
        "thickness": "Thickness",
        "source": "Source",
        "total_thickness": "Total thickness",
        "config": "Calculation configuration",
        "wavelength_range": "Wavelength range",
        "sample_points": "Sample points",
        "incidence_angle": "Incidence angle",
        "lw_band": "Long-wave band",
        "blackbody_temp": "Blackbody temperature",
        "grid_type": "Wavelength grid",
        "grid_linear": "Linear",
        "grid_log": "Logarithmic",
        "config_default": "Default",
        # ---- Results ----
        "thermal": "Thermal properties",
        "density": "Density",
        "specific_heat": "Specific heat",
        "thermal_conductivity": "Thermal conductivity",
        "layer_details": "Layer details",
        "longwave": "Long-wave optics (Kirchhoff)",
        "emissivity": "Emissivity",
        "absorptivity": "Absorptivity",
        "par": "PAR (Photosynthetically Active Radiation)",
        "par_t": "PAR mean transmittance",
        "par_t_w": "PAR weighted transmittance (McCree RQE)",
        "spectral_summary": "Band mean transmittance",
        "uv": "UV (300–400nm)",
        "visible": "Visible (400–700nm)",
        "nir": "NIR (700–2500nm)",
        "lw": "LW (8000–14000nm)",
        "degraded": "Algorithm degradation",
        "degraded_none": "No degradation (primary TMM algorithm used throughout)",
        "degraded_algorithm": "Algorithm",
        "degraded_reason": "Reason",
        "degraded_range": "Wavelength range",
        # ---- Charts ----
        "chart_spectrum": "Spectral transmittance / reflectance / absorptance",
        "chart_structure": "Multilayer film structure diagram",
        "chart_match": "Crop matching scores",
        # ---- Figure numbering ----
        "figure_number": "Fig. {n}",
        # ---- Matching ----
        "match_weights": "Matching weights",
        "spectral_weight": "Spectral weight",
        "env_weight": "Environmental weight",
        "best_match": "Best matched crop",
        "match_rank": "Rank",
        "match_name": "Crop",
        "match_spectral": "Spectral",
        "match_env": "Environment",
        "match_total": "Total",
        "match_evaluated": "Evaluated",
        "match_no_data": "Insufficient data",
        "match_none": "No crop matching performed",
        # ---- AI ----
        "ai_analyze": "One-click analysis",
        "ai_chat": "Follow-up question",
        "ai_question": "Question",
        "ai_answer": "Answer",
        "ai_none": "No AI analysis performed",
        "ai_no_key": "(AI key not configured, analysis skipped)",
        # ---- Sources ----
        "material_sources": "Material data sources",
        "crop_sources": "Crop data sources",
        "item_name": "Item",
        "references": "References",
        "disclaimers": "Disclaimers",
        "algorithm_note": "Algorithm notes",
        # ---- Placeholders ----
        "placeholder_missing": "(Not available)",
        "placeholder_chart": "(Chart generation failed)",
        # ---- Units ----
        "unit_um": "μm",
        "unit_c": "°C",
        "unit_pct": "%",
        "unit_w_mk": "W/(m·K)",
        "unit_kg_m3": "kg/m³",
        "unit_j_kgk": "J/(kg·K)",
        "unit_k": "K",
    },
}

# 缺省语言（请求非法时回退）
DEFAULT_LANG = LANG_ZH


def normalize_lang(lang: str | None) -> str:
    """规范化语言参数；非法/空值回退到默认语言。"""
    if lang in SUPPORTED_LANGS:
        return lang
    return DEFAULT_LANG


def tr(lang: str, key: str, **fmt: object) -> str:
    """按语言取文案；键缺失时回退中文再回退键名，支持 {v} 格式化。"""
    lang = normalize_lang(lang)
    table = STRINGS.get(lang, STRINGS[DEFAULT_LANG])
    text = table.get(key) or STRINGS[DEFAULT_LANG].get(key) or key
    if fmt:
        return text.format(**fmt)
    return text
