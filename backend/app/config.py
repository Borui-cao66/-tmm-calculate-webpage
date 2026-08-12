"""应用配置：路径、默认计算参数、平台库注册。

注意：本模块不允许 import 数据库相关模块，避免循环依赖。
"""

from __future__ import annotations

import contextlib
import os
from pathlib import Path

# ---- 路径常量 ----------------------------------------------------------------
# backend/app/config.py -> backend/app -> backend -> 项目根
BACKEND_DIR = Path(__file__).resolve().parent.parent
APP_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BACKEND_DIR.parent
DATA_DIR = PROJECT_ROOT / "data"
DB_PATH = DATA_DIR / "app.db"
CHARTS_DIR = DATA_DIR / "charts"
REPORTS_DIR = DATA_DIR / "reports"
VERIFICATION_REPORTS_DIR = DATA_DIR / "verification_reports"  # 验证系统报告输出目录
KEY_FILE_PATH = DATA_DIR / ".secret.key"
LOG_FILE_PATH = DATA_DIR / "app.log"

# ---- 默认计算参数（可被 app_config 表覆盖）------------------------------------
DEFAULT_WAVELENGTH_MIN_NM = 300.0  # 波长范围下限（nm）
DEFAULT_WAVELENGTH_MAX_NM = 25000.0  # 波长范围上限（nm）
DEFAULT_SAMPLE_POINTS = 1000  # 采样点数（对宽波段 300~25000nm，log 网格可更好分辨 UV 吸收边）
DEFAULT_GRID_TYPE = "log"  # 默认对数网格（线性网格在 UV 区采样不足会导致 EVA 等陡吸收边显示异常）
DEFAULT_ANGLE_INCIDENCE_DEG = 0.0  # 入射角（°）
DEFAULT_LW_BAND_MIN_NM = 8000.0  # 长波波段下限（nm）
DEFAULT_LW_BAND_MAX_NM = 14000.0  # 长波波段上限（nm）
DEFAULT_BLACKBODY_TEMP_K = 300.0  # 黑体温度（K）
DEFAULT_ENERGY_TOL = 0.005  # 能量守恒容差
DEFAULT_MATCH_WEIGHT_SPECTRAL = 0.5  # 光谱匹配权重
DEFAULT_MATCH_WEIGHT_ENV = 0.5  # 环境适应权重
DEFAULT_EXIT_MEDIUM_INDEX = 1.0  # 出射介质折射率（默认空气：自由薄膜两侧空气）
MAX_LAYERS = 10  # 最大层数

# ---- app_config 键名（详细设计 §4.7）-----------------------------------------
CFG_KEY_WAVELENGTH_MIN = "wavelength_min"  # 波长范围下限 nm
CFG_KEY_WAVELENGTH_MAX = "wavelength_max"  # 波长范围上限 nm
CFG_KEY_SAMPLE_POINTS = "sample_points"  # 采样点数
CFG_KEY_GRID_TYPE = "grid_type"  # linear / log
CFG_KEY_ANGLE_INCIDENCE = "angle_incidence"  # 入射角 °
CFG_KEY_POLARIZATION = "polarization"  # s / p
CFG_KEY_LW_BAND = "lw_band"  # [min_nm, max_nm]
CFG_KEY_BLACKBODY_TEMP = "blackbody_temp"  # 黑体温度 K
CFG_KEY_ENERGY_TOL = "energy_tol"  # 能量守恒容差
CFG_KEY_EXIT_MEDIUM_INDEX = "exit_medium_index"  # 出射介质折射率
CFG_KEY_MATCH_WEIGHTS = "match_weights"  # [光谱权重, 环境权重]
CFG_KEY_AI_API_KEY = "api_key"  # DeepSeek 密钥（加密存储）
CFG_KEY_AI_API_BASE = "api_base"
CFG_KEY_AI_MODEL = "model"

# ---- DeepSeek 配置 -----------------------------------------------------------
DEFAULT_AI_API_BASE = "https://api.deepseek.com/v1"
DEFAULT_AI_MODEL = "deepseek-chat"
DEFAULT_AI_TIMEOUT_SEC = 60.0

# ---- Windows GTK 路径（WeasyPrint 依赖）--------------------------------------
GTK_BIN_CANDIDATES = (
    Path(os.environ.get("GTK_BIN", "")) if os.environ.get("GTK_BIN") else None,
    Path("E:/gtk3-runtime/bin"),
    Path("C:/Program Files/GTK3-Runtime/bin"),
    Path("C:/gtk/bin"),
    Path("C:/msys64/mingw64/bin"),
)


def _find_gtk_bin() -> Path | None:
    """探测可用的 GTK bin 目录；未找到返回 None。"""
    for candidate in GTK_BIN_CANDIDATES:
        if candidate is None:
            continue
        if (candidate / "libgobject-2.0-0.dll").exists():
            return candidate
    return None


def register_platform_libraries() -> None:
    """在 Windows 上注册 GTK DLL 搜索路径（WeasyPrint 需要）。

    cffi（WeasyPrint 依赖）按裸文件名加载 DLL 时遵循 PATH，而
    os.add_dll_directory 仅对显式使用 LOAD_LIBRARY_SEARCH_USER_DIRS
    的调用方生效，因此两者都设置。目录不存在时静默跳过；
    任何平台异常不阻断应用启动。
    """
    if os.name != "nt":
        return
    gtk_bin = _find_gtk_bin()
    if gtk_bin is None:
        return
    add_dll_directory = getattr(os, "add_dll_directory", None)
    with contextlib.suppress(OSError):
        if add_dll_directory is not None:
            add_dll_directory(str(gtk_bin))
    # cffi 裸文件名加载遵循 PATH；将 GTK bin 前置，避免覆盖原有路径
    bin_path = str(gtk_bin)
    if bin_path not in os.environ.get("PATH", "").split(os.pathsep):
        os.environ["PATH"] = bin_path + os.pathsep + os.environ.get("PATH", "")
