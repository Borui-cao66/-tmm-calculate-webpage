"""V1 算例加载与数据库组合（test.md §5.1/§5.2）。

- load_builtin_cases：加载内置 C1~C7；C4~C6 引用的数据库材料缺失时
  该算例跳过并返回原因（不中断整体）。
- build_db_cases：从数据库已有材料（膜材）组合生成验证算例。

光学光谱不在此处插值——runner 在算例网格上用 interpolate_nk 预插值，
与线上计算管线（calculation_service）行为一致。
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from app.models import Material, MaterialOptical
from app.verification.cases.builtin import builtin_cases
from app.verification.cases.model import BenchmarkCase, CaseConfig, CaseLayer
from app.verification.common import TRACK_OPENFILTERS, TRACK_TMM_LIB

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

# 数据库组合算例的默认厚度（μm）
_SINGLE_THICKNESS_UM = 100.0
_DOUBLE_THICKNESS_UM = 50.0
_TRIPLE_THICKNESS_UM = 33.0

# 默认材料分类：仅组合某一分类下的材料（种子数据主分类为 有机材料/聚合物）
_DEFAULT_CATEGORY = "有机材料/聚合物"


def _material_optical_points(db: Session, material_id: str) -> int:
    """统计材料光学常数点数（≥2 才算可用）。"""
    return (
        db.query(MaterialOptical)
        .filter(MaterialOptical.material_id == material_id)
        .count()
    )


def load_builtin_cases(db: Session) -> tuple[list[BenchmarkCase], list[str]]:
    """加载内置算例；数据库材料缺失的算例跳过并记录原因。

    返回 (可用算例列表, 跳过原因列表)。
    """
    cases: list[BenchmarkCase] = []
    skipped: list[str] = []
    for case in builtin_cases():
        missing: list[str] = []
        for layer in case.layers:
            if layer.material_name is not None:
                material = (
                    db.query(Material)
                    .filter(Material.name == layer.material_name)
                    .first()
                )
                if material is None:
                    missing.append(f"材料「{layer.material_name}」不存在")
                elif _material_optical_points(db, material.id) < 2:
                    missing.append(
                        f"材料「{layer.material_name}」光学数据不足 2 点"
                    )
        if missing:
            skipped.append(f"{case.case_id} {case.name}：{'；'.join(missing)}")
        else:
            cases.append(case)
    return cases, skipped


def build_db_cases(
    db: Session, max_combinations: int = 8, category: str = _DEFAULT_CATEGORY
) -> list[BenchmarkCase]:
    """从数据库材料组合生成验证算例。

    策略：优先双材料组合（共挤场景），次选单材料，控制总数 ≤ max_combinations。
    材料必须有 ≥2 个光学数据点。
    """
    materials = (
        db.query(Material).filter(Material.category == category).all()
    )
    usable = [
        m for m in materials if _material_optical_points(db, m.id) >= 2
    ]
    if not usable:
        return []

    cases: list[BenchmarkCase] = []
    config = CaseConfig()

    # 双材料组合（i<j，覆盖共挤场景）
    for i in range(len(usable)):
        for j in range(i + 1, len(usable)):
            if len(cases) >= max_combinations:
                return cases
            a, b = usable[i], usable[j]
            cases.append(
                BenchmarkCase(
                    case_id=f"DB-{a.name}-{b.name}",
                    name=f"数据库算例：{a.name}+{b.name}",
                    description=(
                        f"{a.name} {_DOUBLE_THICKNESS_UM}μm + "
                        f"{b.name} {_DOUBLE_THICKNESS_UM}μm"
                    ),
                    config=config,
                    layers=(
                        CaseLayer(
                            thickness_nm=_DOUBLE_THICKNESS_UM * 1000.0,
                            material_name=a.name,
                        ),
                        CaseLayer(
                            thickness_nm=_DOUBLE_THICKNESS_UM * 1000.0,
                            material_name=b.name,
                        ),
                    ),
                    tracks=frozenset({TRACK_TMM_LIB, TRACK_OPENFILTERS}),
                )
            )

    # 单材料（覆盖单层场景）
    for m in usable:
        if len(cases) >= max_combinations:
            return cases
        cases.append(
            BenchmarkCase(
                case_id=f"DB-{m.name}",
                name=f"数据库算例：{m.name}",
                description=f"{m.name} {_SINGLE_THICKNESS_UM}μm",
                config=config,
                layers=(
                    CaseLayer(
                        thickness_nm=_SINGLE_THICKNESS_UM * 1000.0,
                        material_name=m.name,
                    ),
                ),
                tracks=frozenset({TRACK_TMM_LIB, TRACK_OPENFILTERS}),
            )
        )
    return cases
