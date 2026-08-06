"""本地启动入口：python run.py 启动服务（默认 http://127.0.0.1:8000）。"""

from __future__ import annotations

import os

import uvicorn


def main() -> None:
    """启动 uvicorn 服务；端口可通过环境变量 PORT 覆盖。"""
    port = int(os.environ.get("PORT", "8000"))
    uvicorn.run("app.main:app", host="127.0.0.1", port=port, reload=False)


if __name__ == "__main__":
    main()
