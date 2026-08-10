"""V2/V3 参考基准包。

- analytic.py：V2 解析基准（Fresnel 公式族，独立于业务算法实现）
- tmm_lib.py / openfilters.py：V3 参考基准接入
"""

from __future__ import annotations


class ReferenceUnavailable(Exception):
    """参考基准不可用（未安装 / 数据缺失 / 无解析解）。

    携带可读中文原因；runner 捕获后跳过该基准并在报告中标注。
    """

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message
