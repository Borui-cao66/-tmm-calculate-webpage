"""种子数据幂等导入：应用首次启动时写入内置材料与作物。"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from app.models import Crop, Material, MaterialOptical
from app.seed_data import SEED_CROPS, SEED_MATERIALS, seed_id

if TYPE_CHECKING:
    from sqlalchemy.orm import Session


def seed_default_data(db: Session) -> dict[str, int]:
    """幂等导入种子数据；按稳定 id 跳过已存在记录。

    返回本批次实际新增计数 {"materials": int, "crops": int}。
    """
    added: dict[str, int] = {"materials": 0, "crops": 0}
    for item in SEED_MATERIALS:
        item_copy: dict[str, Any] = dict(item)
        optical = item_copy.pop("optical")
        mid = seed_id("material", item_copy["name"])
        if db.get(Material, mid) is not None:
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
