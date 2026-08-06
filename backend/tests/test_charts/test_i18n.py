"""图表 i18n 文案表测试（T3.6）：键完整性、语言回退、格式化。"""

from __future__ import annotations

from app.charts.i18n import DEFAULT_LANG, STRINGS, normalize_lang, tr


def test_zh_en_key_sets_identical() -> None:
    """zh/en 两个语言表的键集合一致（无遗漏）。"""
    zh_keys = set(STRINGS["zh"].keys())
    en_keys = set(STRINGS["en"].keys())
    assert zh_keys == en_keys
    assert len(zh_keys) >= 15  # 覆盖 4 类图表


def test_normalize_lang() -> None:
    """非法/空语言回退默认 zh。"""
    assert normalize_lang("zh") == "zh"
    assert normalize_lang("en") == "en"
    assert normalize_lang("fr") == DEFAULT_LANG
    assert normalize_lang(None) == DEFAULT_LANG
    assert normalize_lang("") == DEFAULT_LANG


def test_tr_basic_and_format() -> None:
    """文案取值与格式化。"""
    assert tr("zh", "spectrum_title") == "光谱透过率 / 反射率 / 吸收率"
    assert tr("en", "wavelength_axis") == "Wavelength (nm)"
    assert tr("zh", "par_mean", v=0.856) == "PAR 平均透过率 0.86"
    assert tr("en", "emissivity", v=0.1234) == "LW emissivity 0.123"


def test_tr_unknown_key_fallback() -> None:
    """未知键回退到键名本身。"""
    assert tr("zh", "不存在的键") == "不存在的键"
