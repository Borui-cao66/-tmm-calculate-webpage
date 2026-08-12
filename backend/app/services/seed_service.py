"""种子数据幂等导入：应用首次启动时写入内置材料与作物。

内置材料（builtin）的光学数据以代码中的种子源为准：已存在的内置材料
若光学数据与种子不一致（如数据修正后的 PE/LDPE 光谱），启动时自动刷新，
保证线上数据与代码同步；用户自定义材料不受影响。
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from app.models import Crop, Material, MaterialOptical
from app.seed_data import SEED_CROPS, SEED_MATERIALS, seed_id

if TYPE_CHECKING:
    from sqlalchemy.orm import Session


def _optical_matches(
    db: Session, material_id: str, optical: list[dict[str, Any]]
) -> bool:
    """内置材料光学数据是否与种子一致（点数与逐点 n/k/波长均相同）。"""
    rows = (
        db.query(MaterialOptical)
        .filter_by(material_id=material_id)
        .order_by(MaterialOptical.wavelength_nm)
        .all()
    )
    if len(rows) != len(optical):
        return False
    for row, point in zip(rows, optical, strict=True):
        if (
            abs(row.wavelength_nm - point["wavelength_nm"]) > 1e-9
            or abs(row.n - point["n"]) > 1e-12
            or abs(row.k - point["k"]) > 1e-12
        ):
            return False
    return True


def _sync_builtin_material(
    db: Session, mid: str, item_copy: dict[str, Any], optical: list[dict[str, Any]]
) -> None:
    """刷新已存在内置材料的光学数据、来源标注与分类（源数据以代码为准）。"""
    db.query(MaterialOptical).filter_by(material_id=mid).delete()
    db.add_all(MaterialOptical(material_id=mid, **point) for point in optical)
    material = db.get(Material, mid)
    if material is not None:
        for field in ("source", "category"):
            if field in item_copy:
                setattr(material, field, item_copy[field])


def seed_default_data(db: Session) -> dict[str, int]:
    """幂等导入种子数据；按稳定 id 跳过已存在记录。

    已存在的内置材料若光学数据与种子不一致则自动刷新（不重复计数）。
    返回本批次实际新增计数 {"materials": int, "crops": int}。
    """
    added: dict[str, int] = {"materials": 0, "crops": 0}
    for item in SEED_MATERIALS:
        item_copy: dict[str, Any] = dict(item)
        optical = item_copy.pop("optical")
        mid = seed_id("material", item_copy["name"])
        material = db.get(Material, mid)
        if material is not None:
            if material.builtin:
                if not _optical_matches(db, mid, optical):
                    _sync_builtin_material(db, mid, item_copy, optical)
                elif "category" in item_copy:
                    # 光学一致时也同步分类，保证内置材料分类始终以种子为准
                    material.category = item_copy["category"]
            continue
        db.add(Material(id=mid, builtin=True, **item_copy))
        db.add_all(
            MaterialOptical(material_id=mid, **point) for point in optical
        )
        added["materials"] += 1

    for item in SEED_CROPS:
        item_copy = dict(item)
        cid = seed_id("crop", item_copy["name"])
        if db.get(Crop, cid) is not None:
            continue
        db.add(Crop(id=cid, **item_copy))
        added["crops"] += 1

    db.commit()
    return added
