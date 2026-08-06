"""SQLAlchemy 数据表模型（与 detailed-design §4 一致）。"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


def _now() -> datetime:
    """统一时间戳：UTC 当前时间。"""
    return datetime.now(UTC)


class Material(Base):
    """材料表。"""

    __tablename__ = "materials"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    category: Mapped[str] = mapped_column(String(50), nullable=False, default="膜材")
    density: Mapped[float | None] = mapped_column(Float)  # kg/m³
    thermal_conductivity: Mapped[float | None] = mapped_column(Float)  # W/(m·K)
    specific_heat: Mapped[float | None] = mapped_column(Float)  # J/(kg·K)
    builtin: Mapped[bool] = mapped_column(default=False)  # 内置样例，禁止删除
    source: Mapped[str] = mapped_column(Text, nullable=False, default="")  # 数据来源
    note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_now, onupdate=_now)


class MaterialOptical(Base):
    """材料光学常数（一行一个波长点）。"""

    __tablename__ = "material_optical"

    material_id: Mapped[str] = mapped_column(ForeignKey("materials.id"), primary_key=True)
    wavelength_nm: Mapped[float] = mapped_column(Float, primary_key=True)
    n: Mapped[float] = mapped_column(Float, nullable=False)
    k: Mapped[float] = mapped_column(Float, nullable=False)


class Crop(Base):
    """作物表。"""

    __tablename__ = "crops"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    opt_temp_min: Mapped[float | None] = mapped_column(Float)  # ℃
    opt_temp_max: Mapped[float | None] = mapped_column(Float)  # ℃
    humidity_min: Mapped[float | None] = mapped_column(Float)  # %
    humidity_max: Mapped[float | None] = mapped_column(Float)  # %
    light_preference: Mapped[str] = mapped_column(String(20), nullable=False, default="中性")
    source: Mapped[str] = mapped_column(Text, nullable=False, default="")
    note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_now, onupdate=_now)


class CropSpectrum(Base):
    """作物光合需求谱（可空；缺省用 McCree RQE）。"""

    __tablename__ = "crop_spectrum"

    crop_id: Mapped[str] = mapped_column(ForeignKey("crops.id"), primary_key=True)
    wavelength_nm: Mapped[float] = mapped_column(Float, primary_key=True)
    weight: Mapped[float] = mapped_column(Float, nullable=False)


class CalculationRecord(Base):
    """计算案例表（全光谱数组不落库，仅存汇总指标）。"""

    __tablename__ = "records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    config: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    thermal_results: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    optical_summary: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    match_scores: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    ai_analysis: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    degraded: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    charts: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)


class RecordLayer(Base):
    """计算案例的层结构。"""

    __tablename__ = "record_layers"

    record_id: Mapped[str] = mapped_column(ForeignKey("records.id"), primary_key=True)
    layer_index: Mapped[int] = mapped_column(Integer, primary_key=True)
    material_id: Mapped[str] = mapped_column(ForeignKey("materials.id"), nullable=False)
    thickness: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(8), nullable=False, default="μm")


class AppConfig(Base):
    """配置键值表。"""

    __tablename__ = "app_config"

    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)
