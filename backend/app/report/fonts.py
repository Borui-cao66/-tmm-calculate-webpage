"""报告字体规则与回退（M7/T7.5）。

CSS 字体栈：中文 `"SimSun","Songti SC",serif`，英文 `"Times New Roman",serif`；
WeasyPrint 按字体栈自动回退。导出抛字体相关错误时，引擎以 SimSun 单一
字体栈强制重新渲染（见 pdf_engine）。Word 引擎直接指定 SimSun 字体名。
"""

from __future__ import annotations

# 中文默认字体栈（SimSun 优先，Songti SC 为 macOS 备选，最终 serif 兜底）
FONT_STACK_ZH = '"SimSun", "Songti SC", "Noto Sans CJK SC", serif'
# 英文默认字体栈
FONT_STACK_EN = '"Times New Roman", serif'
# 兜底重渲染字体栈（T7.5：仅 SimSun，保证中英同字体可渲染）
FONT_STACK_FALLBACK = '"SimSun", serif'

# Word 直接使用的字体名
DOCX_FONT_CN = "SimSun"
DOCX_FONT_EN = "Times New Roman"


def font_stack(language: str) -> str:
    """按语言返回 CSS 字体栈（中英混排时中文优先、英文栈在后）。"""
    if language == "en":
        return f"{FONT_STACK_EN}, {FONT_STACK_ZH}"
    return f"{FONT_STACK_ZH}, {FONT_STACK_EN}"


def docx_font(language: str) -> str:
    """Word 引擎字体名（中文 SimSun；英文 Times New Roman）。"""
    return DOCX_FONT_EN if language == "en" else DOCX_FONT_CN
