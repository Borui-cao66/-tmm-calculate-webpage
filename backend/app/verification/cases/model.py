"""V1 算例数据模型（re-export）。

算例模型（CaseLayer / CaseConfig / BenchmarkCase）统一定义在
app.verification.common（模块间唯一数据契约），本模块仅做转发，
避免同一类型在两处定义导致不一致。
"""

from __future__ import annotations

from app.verification.common import BenchmarkCase, CaseConfig, CaseLayer

__all__ = ["BenchmarkCase", "CaseConfig", "CaseLayer"]
