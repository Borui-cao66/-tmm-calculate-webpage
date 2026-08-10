"""V5 报告上下文（报告生成模块内部数据契约）。

独立于业务报告 ReportContext，仅承载验证系统所需数据；
由 V0 runner 构建，V5 渲染消费。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.verification.cases.model import CaseConfig
    from app.verification.common import (
        CaseLayer,
        ComparisonSummary,
        SpectrumResult,
    )


@dataclass(frozen=True)
class ReferenceResult:
    """单个基准来源的结果（含处理标记）。"""

    name: str  # analytic / tmm_lib / openfilters
    spectrum: SpectrumResult
    mark: str = ""  # 重采样等处理标记；缺数据时说明文字
    unavailable: bool = False  # 基准不可用（未安装/缺数据）


@dataclass(frozen=True)
class CaseComparisonResult:
    """单个算例的全部对比结果。"""

    case_id: str
    case_name: str
    description: str
    config: CaseConfig
    web: SpectrumResult
    references: tuple[ReferenceResult, ...]
    summaries: tuple[ComparisonSummary, ...]
    layers: tuple[CaseLayer, ...] = ()  # 算例层结构（配置快照展示用）
    scalar_results: tuple[tuple[str, bool, float], ...] = ()  # (指标, 达标, 相对误差)
    degrade_note: str = ""  # 降级链验证说明（C7）
    images: tuple[str, ...] = ()  # 图表 data URI；与 summaries 同序，每基准两张（叠图、偏差曲线）


@dataclass(frozen=True)
class VerificationReportContext:
    """验证报告上下文。"""

    generated_at: str
    overall_pass: bool
    cases: tuple[CaseComparisonResult, ...]
    skipped: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()  # 全局备注（如基准缺失汇总）
