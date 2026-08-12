"""材料库服务：CRUD、删除保护、CSV 导入、分类树。"""

from __future__ import annotations

import csv
import io
from typing import TYPE_CHECKING, Any
from uuid import uuid4

from sqlalchemy import func, or_
from app.errors import (
    MATERIAL_IN_USE,
    MATERIAL_NOT_FOUND,
    VALIDATION_ERROR,
    AppError,
)
from app.models import Material, MaterialOptical, RecordLayer
from app.schemas import (
    CategoryNode,
    ImportFailure,
    ImportReport,
    MaterialCreate,
    MaterialImportRequest,
    MaterialOut,
    MaterialUpdate,
    OpticalPointIn,
    OpticalPointOut,
)

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

# CSV 表头列名别名（比较前统一转小写、去空格）
_WAVELENGTH_ALIASES = {"wavelength_nm", "λ(nm)", "wavelength", "wl", "lambda"}
_N_ALIASES = {"n", "refractive_index", "n_eff", "index"}
_K_ALIASES = {"k", "extinction", "extinction_coefficient"}

CSV_TEMPLATE = "wavelength_nm,n,k\n400,1.5,0.001\n550,1.5,0.001\n800,1.5,0.002\n"


def list_materials(
    db: Session,
    keyword: str | None = None,
    category: str | None = None,
    *,
    category_path: str | None = None,
    min_wavelength_nm: float | None = None,
    max_wavelength_nm: float | None = None,
    n_min: float | None = None,
    n_max: float | None = None,
    k_max: float | None = None,
    exact: bool = False,
) -> list[Material]:
    """检索材料，支持名称/分类关键字、层级分类前缀与光学属性范围筛选。

    - keyword：模糊匹配名称或分类（exact=True 时名称精确匹配）
    - category：分类精确等值匹配（完整路径）
    - category_path：层级前缀匹配（含该分类及其所有子分类）
    - 光学属性：至少一个光学点落在给定范围内即命中
    """
    _validate_ranges(min_wavelength_nm, max_wavelength_nm, "波长")
    _validate_ranges(n_min, n_max, "折射率")

    query = db.query(Material)
    if keyword:
        if exact:
            query = query.filter(Material.name == keyword)
        else:
            pattern = f"%{keyword}%"
            query = query.filter(
                or_(Material.name.like(pattern), Material.category.like(pattern))
            )
    if category:
        query = query.filter(Material.category == category)
    if category_path:
        query = query.filter(
            or_(
                Material.category == category_path,
                Material.category.like(category_path + "/%"),
            )
        )

    optical_q = db.query(MaterialOptical.material_id).filter(
        MaterialOptical.material_id == Material.id
    )
    if min_wavelength_nm is not None:
        optical_q = optical_q.filter(
            MaterialOptical.wavelength_nm >= min_wavelength_nm
        )
    if max_wavelength_nm is not None:
        optical_q = optical_q.filter(
            MaterialOptical.wavelength_nm <= max_wavelength_nm
        )
    if n_min is not None:
        optical_q = optical_q.filter(MaterialOptical.n >= n_min)
    if n_max is not None:
        optical_q = optical_q.filter(MaterialOptical.n <= n_max)
    if k_max is not None:
        optical_q = optical_q.filter(MaterialOptical.k <= k_max)
    if any(
        v is not None
        for v in (
            min_wavelength_nm,
            max_wavelength_nm,
            n_min,
            n_max,
            k_max,
        )
    ):
        query = query.filter(optical_q.exists())

    return query.order_by(Material.created_at.desc()).all()


def _validate_ranges(
    low: float | None, high: float | None, label: str
) -> None:
    """校验数值范围上下限未倒置。"""
    if low is not None and high is not None and low > high:
        raise AppError(
            VALIDATION_ERROR,
            f"{label}筛选范围无效：最小值大于最大值",
            {"min": low, "max": high},
        )


def get_category_tree(db: Session) -> list[CategoryNode]:
    """构建层级分类树（按 '/' 分割），节点 count 为子树内材料总数。"""
    rows = (
        db.query(Material.category, func.count(Material.id))
        .group_by(Material.category)
        .all()
    )
    root: dict[str, dict[str, Any]] = {}
    for category, cnt in rows:
        parts = [p.strip() for p in (category or "").split("/") if p.strip()]
        if not parts:
            continue
        node = root
        for i, part in enumerate(parts):
            if part not in node:
                node[part] = {
                    "name": part,
                    "path": "/".join(parts[: i + 1]),
                    "count": 0,
                    "children": {},
                }
            node[part]["count"] += cnt
            node = node[part]["children"]
    return [_build_node(v) for _, v in sorted(root.items(), key=lambda kv: kv[0])]


def _build_node(raw: dict[str, Any]) -> CategoryNode:
    """递归将内部字典节点转为 CategoryNode。"""
    return CategoryNode(
        name=raw["name"],
        path=raw["path"],
        count=raw["count"],
        children=[
            _build_node(v)
            for _, v in sorted(raw["children"].items(), key=lambda kv: kv[0])
        ],
    )


def get_or_404(db: Session, material_id: str) -> Material:
    """按 id 取材料，不存在抛 MATERIAL_NOT_FOUND。"""
    material = db.get(Material, material_id)
    if material is None:
        raise AppError(
            MATERIAL_NOT_FOUND, "材料不存在", {"material_id": material_id}
        )
    return material


def get_optical(db: Session, material_id: str) -> list[MaterialOptical]:
    """按波长升序读取材料光学常数。"""
    return (
        db.query(MaterialOptical)
        .filter(MaterialOptical.material_id == material_id)
        .order_by(MaterialOptical.wavelength_nm)
        .all()
    )


def to_out(
    material: Material, optical: list[MaterialOptical] | None = None
) -> MaterialOut:
    """ORM 转响应模型。"""
    points = (
        [
            OpticalPointOut(wavelength_nm=o.wavelength_nm, n=o.n, k=o.k)
            for o in optical
        ]
        if optical is not None
        else []
    )
    return MaterialOut(
        id=material.id,
        name=material.name,
        category=material.category,
        density=material.density,
        thermal_conductivity=material.thermal_conductivity,
        specific_heat=material.specific_heat,
        builtin=material.builtin,
        source=material.source,
        note=material.note,
        optical=points,
    )


def _replace_optical(
    db: Session, material_id: str, points: list[OpticalPointIn]
) -> None:
    """整体替换材料光学常数（先删后插，事务内）。"""
    db.query(MaterialOptical).filter_by(material_id=material_id).delete()
    sorted_points = sorted(points, key=lambda p: p.wavelength_nm)
    db.add_all(
        MaterialOptical(
            material_id=material_id,
            wavelength_nm=p.wavelength_nm,
            n=p.n,
            k=p.k,
        )
        for p in sorted_points
    )


def create_material(db: Session, payload: MaterialCreate) -> Material:
    """新增材料（含光学数据）。"""
    material_id = str(uuid4())
    material = Material(
        id=material_id,
        name=payload.name,
        category=payload.category,
        density=payload.density,
        thermal_conductivity=payload.thermal_conductivity,
        specific_heat=payload.specific_heat,
        source=payload.source,
        note=payload.note,
        builtin=False,
    )
    db.add(material)
    _replace_optical(db, material_id, payload.optical)
    db.commit()
    db.refresh(material)
    return material


def update_material(
    db: Session, material_id: str, payload: MaterialUpdate
) -> Material:
    """编辑材料；仅更新提供的字段，optical 提供时整体替换。"""
    material = get_or_404(db, material_id)
    data: dict[str, Any] = payload.model_dump(exclude_unset=True)
    optical_raw = data.pop("optical", None)
    for field, value in data.items():
        setattr(material, field, value)
    if optical_raw is not None:
        # model_dump 将 pydantic 模型转为 dict，需转回模型
        optical = [OpticalPointIn.model_validate(item) for item in optical_raw]
        _replace_optical(db, material_id, optical)
    db.commit()
    db.refresh(material)
    return material


def delete_material(db: Session, material_id: str) -> None:
    """删除材料；内置材料与历史案例引用的材料禁止删除。"""
    material = get_or_404(db, material_id)
    if material.builtin:
        raise AppError(
            MATERIAL_IN_USE,
            "内置材料不可删除，可复制为自定义后修改",
            {"material_id": material_id},
        )
    used_count = (
        db.query(RecordLayer).filter_by(material_id=material_id).count()
    )
    if used_count > 0:
        raise AppError(
            MATERIAL_IN_USE,
            f"该材料被 {used_count} 个历史案例引用，无法删除",
            {"material_id": material_id, "referenced": used_count},
        )
    db.query(MaterialOptical).filter_by(material_id=material_id).delete()
    db.delete(material)
    db.commit()


def _resolve_columns(
    header: list[str],
) -> tuple[int | None, int | None, int | None]:
    """解析表头列名到 (波长, n, k) 下标。"""
    wl_idx: int | None = None
    n_idx: int | None = None
    k_idx: int | None = None
    for i, col in enumerate(header):
        if col in _WAVELENGTH_ALIASES and wl_idx is None:
            wl_idx = i
        elif col in _N_ALIASES and n_idx is None:
            n_idx = i
        elif col in _K_ALIASES and k_idx is None:
            k_idx = i
    return wl_idx, n_idx, k_idx


def parse_csv_points(
    csv_text: str,
) -> tuple[list[OpticalPointIn], list[ImportFailure]]:
    """解析 CSV 光学数据；返回（有效点，失败记录[行号+原因]）。

    支持以 '#' 开头的注释行（本项目 rii_export.py 导出的 CSV 带注释头），
    注释行在表头识别前剔除，不影响数据行校验。
    """
    raw_rows = list(csv.reader(io.StringIO(csv_text)))
    if not raw_rows:
        return [], [ImportFailure(line=1, reason="文件为空")]

    # 剔除注释行（'#' 开头），剩余行首行为表头
    rows = [
        row for row in raw_rows
        if not (row and row[0].strip().startswith("#"))
    ]
    if not rows:
        return [], [ImportFailure(line=1, reason="文件为空或仅包含注释行")]

    header = [cell.strip().lower().replace(" ", "") for cell in rows[0]]
    wl_idx, n_idx, k_idx = _resolve_columns(header)
    if wl_idx is None or n_idx is None or k_idx is None:
        raise AppError(
            VALIDATION_ERROR,
            "CSV 表头无法识别，需包含 wavelength_nm,n,k（支持 λ(nm) 别名）",
            {},
        )

    points: list[OpticalPointIn] = []
    failures: list[ImportFailure] = []
    # 记录原始行号（含注释行），便于用户定位粘贴内容中的错误行
    for lineno, row in enumerate(rows[1:], start=2):
        try:
            if len(row) < 3:
                raise ValueError("列数不足")
            wl = float(row[wl_idx].strip())
            n = float(row[n_idx].strip())
            k = float(row[k_idx].strip())
            if wl <= 0 or n <= 0 or k < 0:
                raise ValueError("数值非法（需 wavelength>0, n>0, k>=0）")
            points.append(OpticalPointIn(wavelength_nm=wl, n=n, k=k))
        except (ValueError, IndexError) as exc:
            failures.append(ImportFailure(line=lineno, reason=str(exc)))
    return points, failures


def import_csv(db: Session, payload: MaterialImportRequest) -> ImportReport:
    """导入 CSV 创建材料；重复波长去重（保留首个）。"""
    points, failures = parse_csv_points(payload.csv)
    if not points:
        raise AppError(
            VALIDATION_ERROR,
            "CSV 中没有可用的光学数据行",
            {"failed": len(failures)},
        )

    seen: set[float] = set()
    unique_points: list[OpticalPointIn] = []
    for point in sorted(points, key=lambda p: p.wavelength_nm):
        if point.wavelength_nm in seen:
            continue
        seen.add(point.wavelength_nm)
        unique_points.append(point)

    material_id = str(uuid4())
    material = Material(
        id=material_id,
        name=payload.name,
        category=payload.category,
        source="CSV 导入：光学常数来自导入文件，热参数待补全",
        note="",
        builtin=False,
    )
    db.add(material)
    _replace_optical(db, material_id, unique_points)
    db.commit()
    return ImportReport(
        material_id=material_id,
        imported=len(unique_points),
        failed=len(failures),
        failures=failures,
    )
