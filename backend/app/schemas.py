"""Pydantic 请求/响应模型。"""

from __future__ import annotations

from datetime import datetime  # noqa: TC003  # Pydantic 运行时需解析该注解
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator


class OpticalPointIn(BaseModel):
    """光学常数单点输入。"""

    wavelength_nm: float = Field(gt=0, description="波长（nm）")
    n: float = Field(gt=0, description="折射率实部")
    k: float = Field(ge=0, description="消光系数")


class OpticalPointOut(OpticalPointIn):
    """光学常数单点输出。"""


class MaterialCreate(BaseModel):
    """新增材料请求。"""

    name: str = Field(min_length=1, max_length=100)
    category: str = Field(default="", max_length=100, description="层级分类路径，如 无机材料/半导体")
    density: float | None = Field(default=None, gt=0, description="kg/m³")
    thermal_conductivity: float | None = Field(default=None, gt=0, description="W/(m·K)")
    specific_heat: float | None = Field(default=None, gt=0, description="J/(kg·K)")
    source: str = Field(default="", max_length=500, description="数据来源标注")
    note: str = Field(default="", max_length=500)
    optical: list[OpticalPointIn] = Field(min_length=2)


class MaterialUpdate(BaseModel):
    """编辑材料请求（全部字段可选，仅更新提供的字段）。"""

    name: str | None = Field(default=None, min_length=1, max_length=100)
    category: str | None = Field(default=None, max_length=100)
    density: float | None = Field(default=None, gt=0)
    thermal_conductivity: float | None = Field(default=None, gt=0)
    specific_heat: float | None = Field(default=None, gt=0)
    source: str | None = Field(default=None, max_length=500)
    note: str | None = Field(default=None, max_length=500)
    optical: list[OpticalPointIn] | None = Field(default=None, min_length=2)


class MaterialOut(BaseModel):
    """材料输出（含光学常数列表）。"""

    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    category: str
    density: float | None
    thermal_conductivity: float | None
    specific_heat: float | None
    builtin: bool
    source: str
    note: str
    optical: list[OpticalPointOut] = []


class CategoryNode(BaseModel):
    """分类树节点（层级结构，name 为单层名称，path 为完整路径）。"""

    name: str
    path: str
    count: int = 0
    children: list["CategoryNode"] = []


class MaterialImportRequest(BaseModel):
    """CSV 导入请求。"""

    name: str = Field(min_length=1, max_length=100)
    category: str = Field(default="", max_length=100, description="层级分类路径，如 无机材料/半导体")
    csv: str = Field(min_length=1, description="CSV 文本，表头支持 wavelength_nm,n,k 或 λ(nm),n,k")


class ImportFailure(BaseModel):
    """单行导入失败记录。"""

    line: int
    reason: str


class ImportReport(BaseModel):
    """CSV 导入结果。"""

    material_id: str
    imported: int
    failed: int
    failures: list[ImportFailure] = []


# ---- M2 性能计算 ---------------------------------------------------------------


class LayerIn(BaseModel):
    """计算层输入。"""

    material_id: str = Field(description="材料 id")
    thickness: float = Field(gt=0, description="厚度")
    unit: str = Field(default="μm", description="厚度单位：nm/μm/mm/cm/m")


class CalculationConfigIn(BaseModel):
    """计算配置（仅提供需覆盖的字段；缺省取 app_config/默认值）。"""

    wavelength_min_nm: float | None = Field(default=None, gt=0)
    wavelength_max_nm: float | None = Field(default=None, gt=0)
    sample_points: int | None = Field(default=None, ge=2, le=2000)
    grid_type: str | None = Field(default=None, pattern="^(linear|log)$")
    angle_incidence_deg: float | None = Field(default=None, ge=0, le=90)
    polarization: str | None = Field(default=None, pattern="^(s|p)$")
    lw_band_min_nm: float | None = Field(default=None, gt=0)
    lw_band_max_nm: float | None = Field(default=None, gt=0)
    blackbody_temp_k: float | None = Field(default=None, gt=0)
    energy_tol: float | None = Field(default=None, gt=0, lt=1)
    n_out: float | None = Field(default=None, gt=0)


class CalculationRequest(BaseModel):
    """性能计算请求。"""

    layers: list[LayerIn] = Field(min_length=1, max_length=10)
    config: CalculationConfigIn = Field(default_factory=CalculationConfigIn)


class OpticalSpectrum(BaseModel):
    """全光谱输出。"""

    wavelengths_nm: list[float]
    transmittance: list[float]
    reflectance: list[float]
    absorptance: list[float]


class ThermalResultOut(BaseModel):
    """热性能结果。"""

    total_thickness_um: float
    density: float | None
    specific_heat: float | None
    thermal_conductivity: float | None
    coverage: dict[str, float]
    layer_details: list[dict[str, float | str | None]]


class LongwaveResult(BaseModel):
    """长波发射率/吸收率结果。"""

    emissivity: float
    absorptivity: float
    band_min_nm: float
    band_max_nm: float
    blackbody_temp_k: float


class ParResult(BaseModel):
    """PAR 指标结果。"""

    t_par: float
    t_par_w: float


class SpectralSummary(BaseModel):
    """紫外/可见/近红外/长波分段平均透过率（段内采样点不足 2 个为 None）。"""

    uv_mean_t: float | None
    visible_mean_t: float | None
    nir_mean_t: float | None
    longwave_mean_t: float | None


class DegradedEvent(BaseModel):
    """单次降级事件：采用算法、原因与波长范围。"""

    algorithm: str  # tmm / incoherent / missing_band
    reason: str
    wavelength_min_nm: float
    wavelength_max_nm: float


class DegradedInfo(BaseModel):
    """降级链汇总：是否触发、事件列表。"""

    triggered: bool
    events: list[DegradedEvent] = []


class CalculationResult(BaseModel):
    """性能计算结果（对应详细设计 §5 M2 输出）。

    当波长网格未覆盖长波/PAR 波段时，longwave/par 为 None，
    并以 degraded 事件（missing_band）说明原因。
    """

    thermal: ThermalResultOut
    optical: OpticalSpectrum
    longwave: LongwaveResult | None
    par: ParResult | None
    spectral_summary: SpectralSummary
    degraded: DegradedInfo


# ---- M3 图表 API --------------------------------------------------------------


class SpectrumChartIn(BaseModel):
    """光谱曲线图请求（携带计算光谱数据）。"""

    wavelengths_nm: list[float] = Field(min_length=2)
    transmittance: list[float] = Field(min_length=2)
    reflectance: list[float] = Field(min_length=2)
    absorptance: list[float] = Field(min_length=2)
    language: str = Field(default="zh", pattern="^(zh|en)$")
    log_x: bool = False
    par_mean_t: float | None = None
    emissivity: float | None = None
    par_band: tuple[float, float] | None = Field(default=(400.0, 700.0))
    lw_band: tuple[float, float] | None = Field(default=(8000.0, 14000.0))


class ComparisonChartIn(BaseModel):
    """性能对比图请求：方案名 + 指标矩阵（指标 i18n 键 → 各方案取值）。"""

    scheme_names: list[str] = Field(min_length=2, max_length=20)
    metrics: dict[str, list[float]]
    language: str = Field(default="zh", pattern="^(zh|en)$")


class MatchChartIn(BaseModel):
    """作物匹配图请求：作物名 + 分项得分（0~1）。"""

    crops: list[str] = Field(min_length=1, max_length=20)
    spectrum_scores: list[float]
    temperature_scores: list[float]
    humidity_scores: list[float]
    overall_scores: list[float] | None = None
    language: str = Field(default="zh", pattern="^(zh|en)$")


class StructureLayerIn(BaseModel):
    """结构示意图单层。"""

    name: str = Field(min_length=1, max_length=100)
    thickness_um: float = Field(gt=0)


class StructureChartIn(BaseModel):
    """结构示意图请求：自入射侧起的层序列。"""

    layers: list[StructureLayerIn] = Field(min_length=1, max_length=10)
    language: str = Field(default="zh", pattern="^(zh|en)$")


class ChartFileOut(BaseModel):
    """单图表文件信息。"""

    type: str
    format: str
    url: str


class ChartFilesOut(BaseModel):
    """图表生成响应。"""

    files: list[ChartFileOut]


# ---- M4 记录与历史对比 ---------------------------------------------------------


class RecordSaveIn(BaseModel):
    """保存计算案例请求（与 M2 计算输出一致；全光谱数组不落库）。"""

    name: str = Field(min_length=1, max_length=200)
    layers: list[LayerIn] = Field(min_length=1, max_length=10)
    config: CalculationConfigIn = Field(default_factory=CalculationConfigIn)
    thermal: ThermalResultOut
    longwave: LongwaveResult | None = None
    par: ParResult | None = None
    spectral_summary: SpectralSummary
    degraded: DegradedInfo = Field(
        default_factory=lambda: DegradedInfo(triggered=False)
    )
    match_scores: dict[str, Any] = Field(default_factory=dict)
    ai_analysis: list[dict[str, Any]] = Field(default_factory=list)
    charts: list[dict[str, Any]] = Field(default_factory=list)


class RecordLayerOut(BaseModel):
    """记录层结构输出。"""

    material_id: str
    material_name: str
    thickness: float
    unit: str


class RecordRenameIn(BaseModel):
    """重命名请求。"""

    name: str = Field(min_length=1, max_length=200)


class RecordOut(BaseModel):
    """记录详情（含层结构与汇总指标）。"""

    id: str
    name: str
    created_at: datetime
    config: dict[str, Any]
    thermal: ThermalResultOut
    longwave: LongwaveResult | None
    par: ParResult | None
    spectral_summary: SpectralSummary
    degraded: DegradedInfo
    match_scores: dict[str, Any]
    layers: list[RecordLayerOut]
    ai_analysis: list[dict[str, Any]] = Field(default_factory=list)


class RecordSummaryOut(BaseModel):
    """记录列表摘要（含公共指标集，供历史对比）。"""

    id: str
    name: str
    created_at: datetime
    summary: dict[str, float | None]
    best_match: dict[str, float | str] | None = None


class PairCompareRow(BaseModel):
    """两两对比单行：指标 + 两条记录取值 + 差异。"""

    key: str
    label: str
    value1: float | None
    value2: float | None
    diff: float | None
    diff_pct: float | None


class PairCompareOut(BaseModel):
    """两两对比响应：并排表格 + 性能对比图 + TRA 光谱对比图。"""

    record1: RecordSummaryOut
    record2: RecordSummaryOut
    rows: list[PairCompareRow]
    charts: list[ChartFileOut] = []
    tra_charts: list[ChartFileOut] = []


class MultiCompareOut(BaseModel):
    """多记录汇总对比响应：指标矩阵 + 汇总图 + TRA 光谱对比图。"""

    sort_by: str | None
    records: list[RecordSummaryOut]
    charts: list[ChartFileOut] = []
    tra_charts: list[ChartFileOut] = []


# ---- M5 作物匹配 ---------------------------------------------------------------


class SpectrumPointIn(BaseModel):
    """作物光合需求谱单点。"""

    wavelength_nm: float = Field(gt=0, description="波长（nm）")
    weight: float = Field(ge=0, description="相对需求权重")


class SpectrumPointOut(SpectrumPointIn):
    """作物光合需求谱单点输出。"""


class CropCreate(BaseModel):
    """新增作物请求（可含自定义需求谱；缺省用 McCree RQE）。"""

    name: str = Field(min_length=1, max_length=100)
    opt_temp_min: float | None = Field(default=None, description="适宜温度下限 ℃")
    opt_temp_max: float | None = Field(default=None, description="适宜温度上限 ℃")
    humidity_min: float | None = Field(default=None, description="适宜相对湿度下限 %")
    humidity_max: float | None = Field(default=None, description="适宜相对湿度上限 %")
    light_preference: str = Field(default="中性", pattern="^(喜光|强光|中性|耐阴)$")
    source: str = Field(default="", max_length=500, description="数据来源标注")
    note: str = Field(default="", max_length=500)
    spectrum: list[SpectrumPointIn] = Field(default_factory=list)


class CropUpdate(BaseModel):
    """编辑作物请求（全部字段可选；spectrum 提供时整体替换）。"""

    name: str | None = Field(default=None, min_length=1, max_length=100)
    opt_temp_min: float | None = None
    opt_temp_max: float | None = None
    humidity_min: float | None = None
    humidity_max: float | None = None
    light_preference: str | None = Field(default=None, pattern="^(喜光|强光|中性|耐阴)$")
    source: str | None = Field(default=None, max_length=500)
    note: str | None = Field(default=None, max_length=500)
    spectrum: list[SpectrumPointIn] | None = Field(default=None)


class CropOut(BaseModel):
    """作物输出（含需求谱）。"""
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    opt_temp_min: float | None
    opt_temp_max: float | None
    humidity_min: float | None
    humidity_max: float | None
    light_preference: str
    source: str
    note: str
    spectrum: list[SpectrumPointOut] = Field(default_factory=list)


class MatchRequest(BaseModel):
    """作物匹配请求：提供计算上下文（layers+config）或已有记录 id（二选一）。"""

    record_id: str | None = Field(default=None, description="已有计算记录 id")
    layers: list[LayerIn] | None = Field(default=None, min_length=1, max_length=10)
    config: CalculationConfigIn = Field(default_factory=CalculationConfigIn)
    ambient_temp_c: float | None = Field(
        default=10.0, ge=-50, le=60, description="夜间环境气温基线 ℃"
    )
    ambient_humidity_pct: float | None = Field(
        default=None, ge=0, le=100, description="膜内相对湿度 %"
    )

    @model_validator(mode="after")
    def _exactly_one_source(self) -> MatchRequest:
        """record_id 与 layers 必须且只能提供其一。"""
        if (self.record_id is not None) == (self.layers is not None):
            raise ValueError("record_id 与 layers 必须且只能提供其一")
        return self


class MatchWeightsOut(BaseModel):
    """匹配权重输出。"""

    spectral: float
    env: float


class CropMatchOut(BaseModel):
    """单个作物匹配评分输出。"""

    crop_id: str
    name: str
    spectral_score: float | None = Field(description="光谱匹配分（数据不足时为 null）")
    temperature_score: float | None = Field(
        default=None, description="温度子项分（数据不足时为 null，M7 报告图表用）"
    )
    humidity_score: float | None = Field(
        default=None, description="湿度子项分（数据不足时为 null，M7 报告图表用）"
    )
    env_score: float | None = Field(description="环境适应分（数据不足时为 null）")
    total_score: float | None = Field(description="综合分（数据不足时为 null）")
    evaluated: list[str] = Field(description="已评估子项：[光谱,温度,湿度]")


class MatchResponse(BaseModel):
    """作物匹配结果：权重 + 各作物评分（按综合分降序）。"""

    weights: MatchWeightsOut
    results: list[CropMatchOut]


# ---- M6 AI 分析 API ----------------------------------------------------------


class ApiKeyIn(BaseModel):
    """保存/更新 DeepSeek API 密钥请求。"""

    api_key: str = Field(min_length=1, max_length=512)


class ApiKeyStatusOut(BaseModel):
    """密钥状态输出（仅掩码，不回显明文）。"""

    configured: bool
    mask: str


class CalcDefaultsIn(BaseModel):
    """设置默认计算参数请求（仅提供需覆盖的字段，写入 app_config）。"""

    wavelength_min_nm: float | None = Field(default=None, gt=0)
    wavelength_max_nm: float | None = Field(default=None, gt=0)
    sample_points: int | None = Field(default=None, ge=2, le=2000)
    grid_type: str | None = Field(default=None, pattern="^(linear|log)$")
    angle_incidence_deg: float | None = Field(default=None, ge=0, le=90)
    lw_band_min_nm: float | None = Field(default=None, gt=0)
    lw_band_max_nm: float | None = Field(default=None, gt=0)
    blackbody_temp_k: float | None = Field(default=None, gt=0)
    energy_tol: float | None = Field(default=None, gt=0, lt=1)
    n_out: float | None = Field(default=None, gt=0)


class CalcDefaultsOut(BaseModel):
    """默认计算参数输出（合并 app_config 与代码默认值后的完整配置）。"""

    wavelength_min_nm: float
    wavelength_max_nm: float
    sample_points: int
    grid_type: str
    angle_incidence_deg: float
    polarization: str
    lw_band_min_nm: float
    lw_band_max_nm: float
    blackbody_temp_k: float
    energy_tol: float
    n_out: float


class MatchWeightsIn(BaseModel):
    """设置作物匹配权重请求。"""

    spectral: float = Field(ge=0, le=1)
    env: float = Field(ge=0, le=1)

    @model_validator(mode="after")
    def _sum_to_one(self) -> MatchWeightsIn:
        """光谱与环境权重之和须为 1。"""
        if self.spectral + self.env != 1.0:
            raise ValueError("光谱权重与环境权重之和须为 1")
        return self


class AiAnalyzeRequest(BaseModel):
    """一键分析请求：按 record_id 或计算结果 data 提供上下文（至少其一）。"""

    record_id: str | None = None
    data: dict[str, Any] | None = Field(
        default=None,
        description=(
            "计算结果（M2 输出结构：layers/thermal/longwave/par/"
            "spectral_summary/degraded）"
        ),
    )
    match_results: list[CropMatchOut] | None = None
    language: str = Field(default="zh", pattern="^(zh|en)$")

    @model_validator(mode="after")
    def _require_source(self) -> AiAnalyzeRequest:
        if self.record_id is None and self.data is None:
            raise ValueError("record_id 与 data 至少提供其一")
        return self


class AiAnalyzeResponse(BaseModel):
    """一键分析响应：Markdown 分析文本（含免责声明）。"""

    analysis: str


class AiChatMessage(BaseModel):
    """对话历史单条消息。"""

    role: str = Field(pattern="^(system|user|assistant)$")
    content: str = Field(min_length=1)


class AiChatRequest(BaseModel):
    """追问对话请求：record_id 或 data 提供上下文 + 历史消息 + 新问题。"""

    record_id: str | None = None
    data: dict[str, Any] | None = None
    history: list[AiChatMessage] = Field(default_factory=list)
    question: str = Field(min_length=1, max_length=2000)
    language: str = Field(default="zh", pattern="^(zh|en)$")

    @model_validator(mode="after")
    def _require_source(self) -> AiChatRequest:
        if self.record_id is None and self.data is None:
            raise ValueError("record_id 与 data 至少提供其一")
        return self


class AiChatResponse(BaseModel):
    """追问对话响应：回答文本（含免责声明）。"""

    answer: str


# ---- M7 报告生成 ---------------------------------------------------------------


class ReportRequest(BaseModel):
    """生成报告请求：基于已保存的计算记录。"""

    record_id: str = Field(min_length=1, description="计算记录 id")
    language: str = Field(default="zh", pattern="^(zh|en)$")
    format: str = Field(default="pdf", pattern="^(pdf|docx)$")


class ReportOut(BaseModel):
    """报告生成响应：文件名 + 下载地址 + 字节数。"""

    filename: str
    url: str
    format: str
    size: int
