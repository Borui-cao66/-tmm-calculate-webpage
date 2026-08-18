"""图表文案 i18n 表（zh/en）。

M3 所有图表文本（标题、轴标签、图例、标注）统一由此表提供，
由请求参数 `language`（zh/en）决定输出语言。
"""

from __future__ import annotations

LANG_ZH = "zh"
LANG_EN = "en"
SUPPORTED_LANGS = (LANG_ZH, LANG_EN)

STRINGS: dict[str, dict[str, str]] = {
    LANG_ZH: {
        # 光谱曲线图
        "spectrum_title": "光谱透过率 / 反射率 / 吸收率",
        "wavelength_axis": "波长 (nm)",
        "ratio_axis": "比例",
        "transmittance": "透过率 T",
        "reflectance": "反射率 R",
        "absorptance": "吸收率 A",
        "par_mean": "PAR 平均透过率 {v:.2f}",
        "emissivity": "长波发射率 {v:.3f}",
        "par_region": "PAR 光合区",
        "lw_region": "长波热区",
        # 性能对比图
        "comparison_title": "方案性能对比",
        "thermal_conductivity": "导热系数",
        "emissivity_short": "发射率",
        "absorptivity_short": "吸收率",
        "density": "密度 (kg/m³)",
        "specific_heat": "比热容 (J/(kg·K))",
        "par_t": "PAR 透过率",
        "par_t_w": "PAR 加权透过率",
        "total_thickness": "总厚度",
        "uv_t": "紫外平均透过",
        "visible_t": "可见平均透过",
        "nir_t": "近红外平均透过",
        "lw_t": "长波平均透过",
        # 作物匹配图
        "match_title": "作物匹配得分",
        "spectrum_score": "光谱匹配",
        "temperature_score": "温度匹配",
        "humidity_score": "湿度匹配",
        "overall_score": "综合得分",
        # TRA 光谱对比图（历史对比；面板顺序与性能计算显示模式一致）
        "tra_comparison_title": "TRA 光谱对比",
        "tra_t": "透射率",
        "tra_a": "吸收率",
        "tra_r": "反射率",
        "tra_at": "吸收+透射",
        "tra_rt": "反射+透射",
        "tra_tr": "透射+反射",
        "tra_rta": "反射+透射+吸收",
        "tra_hint_solid": "实线",
        "tra_hint_dashed": "虚线",
        "tra_hint_dotted": "点线",
        # 结构示意图
        "structure_title": "多层复合膜结构",
        "layer_thickness": "厚度 {v:.0f} μm",
    },
    LANG_EN: {
        # Spectrum chart
        "spectrum_title": "Spectral Transmittance / Reflectance / Absorptance",
        "wavelength_axis": "Wavelength (nm)",
        "ratio_axis": "Ratio",
        "transmittance": "Transmittance T",
        "reflectance": "Reflectance R",
        "absorptance": "Absorptance A",
        "par_mean": "PAR mean T {v:.2f}",
        "emissivity": "LW emissivity {v:.3f}",
        "par_region": "PAR region",
        "lw_region": "LW thermal region",
        # Comparison chart
        "comparison_title": "Scheme Comparison",
        "thermal_conductivity": "Thermal Conductivity",
        "emissivity_short": "Emissivity",
        "absorptivity_short": "Absorptivity",
        "density": "Density (kg/m³)",
        "specific_heat": "Specific Heat (J/(kg·K))",
        "par_t": "PAR Transmittance",
        "par_t_w": "PAR Weighted T",
        "total_thickness": "Total Thickness",
        "uv_t": "UV mean T",
        "visible_t": "Visible mean T",
        "nir_t": "NIR mean T",
        "lw_t": "LW mean T",
        # Crop matching chart
        "match_title": "Crop Matching Score",
        "spectrum_score": "Spectrum",
        "temperature_score": "Temperature",
        "humidity_score": "Humidity",
        "overall_score": "Overall",
        # TRA spectral comparison (history comparison; panel order matches calc modes)
        "tra_comparison_title": "TRA Spectral Comparison",
        "tra_t": "Transmittance",
        "tra_a": "Absorptance",
        "tra_r": "Reflectance",
        "tra_at": "Absorptance + Transmittance",
        "tra_rt": "Reflectance + Transmittance",
        "tra_tr": "Transmittance + Reflectance",
        "tra_rta": "Reflectance + Transmittance + Absorptance",
        "tra_hint_solid": "solid",
        "tra_hint_dashed": "dashed",
        "tra_hint_dotted": "dotted",
        # Structure diagram
        "structure_title": "Multilayer Film Structure",
        "layer_thickness": "thickness {v:.0f} μm",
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
    """按语言取文案；键缺失时回退中文再回退键名。"""
    lang = normalize_lang(lang)
    table = STRINGS.get(lang, STRINGS[DEFAULT_LANG])
    text = table.get(key) or STRINGS[DEFAULT_LANG].get(key) or key
    if fmt:
        return text.format(**fmt)
    return text
