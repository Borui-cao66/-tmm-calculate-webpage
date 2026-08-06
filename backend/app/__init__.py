"""应用包初始化。

在包导入的最早期完成平台相关的 DLL 注册（如 Windows 下 WeasyPrint 所需的 GTK）。
"""

from __future__ import annotations

from app.config import register_platform_libraries

register_platform_libraries()
