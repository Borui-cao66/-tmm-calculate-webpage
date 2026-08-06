"""内置种子数据：样例材料与作物（均标注数据来源）。

约定：每一项自带固定 id（uuid5(name) 生成），保证幂等导入。
"""

from __future__ import annotations

from typing import Any
from uuid import NAMESPACE_URL, uuid5

# ---- 材料光学常数的常用来源说明 ----
# 折射率典型值参考 RefractiveIndex.INFO（polyethylene ~1.51@589nm 等）；
# 消光系数在可见-近红外透明波段取极小近似值，供演示与 TMM 验证使用。
_POLYMER_NK: list[dict[str, float]] = [
    {"wavelength_nm": 400.0, "n": 1.515, "k": 1.0e-4},
    {"wavelength_nm": 550.0, "n": 1.510, "k": 1.0e-4},
    {"wavelength_nm": 800.0, "n": 1.505, "k": 5.0e-4},
    {"wavelength_nm": 1000.0, "n": 1.500, "k": 1.0e-3},
    {"wavelength_nm": 5000.0, "n": 1.480, "k": 1.0e-3},
    {"wavelength_nm": 10000.0, "n": 1.450, "k": 5.0e-3},
]

SEED_MATERIALS: list[dict[str, Any]] = [
    {
        "name": "聚乙烯膜（PE）",
        "category": "膜材",
        "density": 920.0,
        "thermal_conductivity": 0.33,
        "specific_heat": 2300.0,
        "source": (
            "物性参考：聚乙烯密度~0.92 g/cm³、导热~0.33 W/(m·K)、"
            "比热~2.3 kJ/(kg·K)（工程手册综合值）"
        ),
        "note": "温室棚膜最常用基材，光透过率高",
        "optical": _POLYMER_NK,
    },
    {
        "name": "低密度聚乙烯膜（LDPE）",
        "category": "膜材",
        "density": 923.0,
        "thermal_conductivity": 0.33,
        "specific_heat": 1900.0,
        "source": "物性参考：LDPE 密度~0.923 g/cm³、导热~0.32-0.35 W/(m·K)（工程手册综合值）",
        "note": "柔韧性好，低温抗裂",
        "optical": _POLYMER_NK,
    },
    {
        "name": "乙烯-醋酸乙烯酯膜（EVA）",
        "category": "膜材",
        "density": 950.0,
        "thermal_conductivity": 0.35,
        "specific_heat": 2300.0,
        "source": "物性参考：EVA 密度~0.95 g/cm³、导热~0.34-0.36 W/(m·K)（工程手册综合值）",
        "note": "保温性优于 PE，农膜共挤常用",
        "optical": _POLYMER_NK,
    },
    {
        "name": "聚氯乙烯膜（PVC）",
        "category": "膜材",
        "density": 1380.0,
        "thermal_conductivity": 0.16,
        "specific_heat": 1000.0,
        "source": (
            "物性参考：PVC 密度~1.38 g/cm³、导热~0.16 W/(m·K)、"
            "比热~1.0 kJ/(kg·K)（工程手册综合值）"
        ),
        "note": "保温性佳，但密度大、含氯环保争议",
        "optical": _POLYMER_NK,
    },
    {
        "name": "聚酯膜（PET）",
        "category": "膜材",
        "density": 1380.0,
        "thermal_conductivity": 0.24,
        "specific_heat": 1200.0,
        "source": (
            "物性参考：PET 密度~1.38 g/cm³、导热~0.24 W/(m·K)、"
            "比热~1.2 kJ/(kg·K)（工程手册综合值）"
        ),
        "note": "强度高、透光性好，常用于功能膜中间层",
        "optical": _POLYMER_NK,
    },
]

SEED_CROPS: list[dict[str, Any]] = [
    {
        "name": "番茄",
        "opt_temp_min": 15.0,
        "opt_temp_max": 30.0,
        "humidity_min": 60.0,
        "humidity_max": 80.0,
        "light_preference": "强光",
        "source": "温室作物环境参数参考值（FAO 温室栽培资料与农学手册综合）",
        "note": "喜光作物，长日照促进坐果",
    },
    {
        "name": "黄瓜",
        "opt_temp_min": 20.0,
        "opt_temp_max": 30.0,
        "humidity_min": 70.0,
        "humidity_max": 90.0,
        "light_preference": "中性",
        "source": "温室作物环境参数参考值（FAO 温室栽培资料与农学手册综合）",
        "note": "喜温喜湿，忌高温高湿病害",
    },
    {
        "name": "生菜",
        "opt_temp_min": 15.0,
        "opt_temp_max": 25.0,
        "humidity_min": 60.0,
        "humidity_max": 80.0,
        "light_preference": "中性",
        "source": "温室作物环境参数参考值（FAO 温室栽培资料与农学手册综合）",
        "note": "叶菜类，光照过强易抽薹",
    },
    {
        "name": "草莓",
        "opt_temp_min": 15.0,
        "opt_temp_max": 25.0,
        "humidity_min": 60.0,
        "humidity_max": 80.0,
        "light_preference": "中性",
        "source": "温室作物环境参数参考值（FAO 温室栽培资料与农学手册综合）",
        "note": "花期对温湿度敏感",
    },
    {
        "name": "小麦",
        "opt_temp_min": 15.0,
        "opt_temp_max": 25.0,
        "humidity_min": 50.0,
        "humidity_max": 70.0,
        "light_preference": "强光",
        "source": "大田作物环境参数参考值（FAO 作物需水与农学手册综合）",
        "note": "长日照作物",
    },
]


def seed_id(kind: str, name: str) -> str:
    """由种类与名称生成稳定 id，保证跨会话幂等。"""
    return str(uuid5(NAMESPACE_URL, f"tmm-seed://{kind}/{name}"))
