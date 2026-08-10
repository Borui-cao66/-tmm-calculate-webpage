"""验证系统（verification）。

依据 doc/proposal/test.md 与 detailed-design.md 实现，V0~V5 共 6 个模块：
- V0 编排器（cli.py / runner.py）
- V1 算例库（cases/）
- V2 解析基准（reference/analytic.py）
- V3 参考基准接入（reference/tmm_lib.py / openfilters.py）
- V4 对比统计（compare.py）
- V5 报告生成（charts.py / report/）
"""

from __future__ import annotations
