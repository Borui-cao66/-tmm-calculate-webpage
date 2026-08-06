"""日志配置：控制台 + 滚动文件（data/app.log）。"""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler

from app.config import LOG_FILE_PATH

_LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"


def setup_logging() -> None:
    """初始化根日志器；重复调用不重复添加 handler。"""
    root = logging.getLogger()
    if root.handlers:
        return
    LOG_FILE_PATH.parent.mkdir(parents=True, exist_ok=True)

    formatter = logging.Formatter(_LOG_FORMAT)
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)

    file_handler = RotatingFileHandler(
        LOG_FILE_PATH, maxBytes=5_000_000, backupCount=2, encoding="utf-8"
    )
    file_handler.setFormatter(formatter)

    root.addHandler(console_handler)
    root.addHandler(file_handler)
    root.setLevel(logging.INFO)
