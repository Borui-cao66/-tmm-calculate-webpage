"""报告文件名与下载命名（M7/T7.6）。

命名规范：`报告_<方案名>_<zh|en>_<YYYYMMDD>.<pdf|docx>`；
Windows 非法字符（<>:"/\\|?*）清洗为下划线，空白首尾去除，
空名兜底为「未命名方案」。方案名等其他用户内容原样保留。
"""

from __future__ import annotations

from datetime import datetime

_ILLEGAL_CHARS = '<>:"/\\|?*'
_FALLBACK_NAME = "未命名方案"


def clean_filename(name: str) -> str:
    """清洗 Windows 非法字符并去除首尾空白；空结果回退占位名。"""
    cleaned = "".join("_" if ch in _ILLEGAL_CHARS else ch for ch in str(name)).strip()
    return cleaned or _FALLBACK_NAME


def report_filename(
    scheme_name: str,
    language: str,
    extension: str,
    date: str | None = None,
) -> str:
    """生成报告文件名（不含路径）。

    例：报告_双层PE膜_zh_20260806.pdf
    """
    date_text = date or datetime.now().strftime("%Y%m%d")
    base = clean_filename(f"报告_{scheme_name}_{language}_{date_text}")
    return f"{base}.{extension}"
