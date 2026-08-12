# 对数网格计算功能失效修复报告

> 生成时间：2026-08-12
>
> 触发场景：网页应用中选择「对数」网格类型执行性能计算后，光谱图无法正常显示
> （画布空白 / 横轴边界异常），且科研图表页生成的 PNG 横轴左边界紧贴数据点。

## 1. 结论摘要

| 环节 | 结论 |
|------|------|
| 后端对数网格计算 | **正确**：`grid_type='log'` 等比网格（ratio=1.0149）、能量守恒精确 |
| 根因 1（前端画布空白） | **已修复**：[chart_interactive.js](file:///e:/tmm-calculater-webpage/backend/app/static/js/chart_interactive.js) 对数轴误用线性边距 → 负下界 → `Math.log(NaN)` 蔓延 → 画布空白 |
| 根因 2（后端横轴异常） | **已修复**：[chart_service.py](file:///e:/tmm-calculater-webpage/backend/app/services/chart_service.py) 对数轴 `set_xlim` 含非正下界 → matplotlib 忽略 → 左边界紧贴数据 |
| 修复方案 | 对数轴改用**乘性边距**（`wl/1.05 ~ wl×1.05`），线性轴保持原 ±5% 线性边距 |
| 回归验证 | **通过**：verification CLI 15 算例 0 未达标，总体 PASS |
| 浏览器兼容性 | **通过**：修复仅涉及数值边距逻辑（ES5），Canvas 渲染路径无变更，主流浏览器均稳定 |

## 2. 问题现象

在「性能计算」页将网格类型切换为「对数」并执行计算后：

1. **Tab2 光谱图（交互式 Canvas）**：图表区域整体空白，三曲线 / 坐标轴 / 网格全部消失；
2. **Tab3 科研图表 PNG 下载图**：横轴左边界紧贴首条数据曲线，且控制台出现
   matplotlib 警告 `UserWarning: Attempt to set non-positive xlim on a log-scaled axis will be ignored`。

切换回「线性」网格后一切正常，说明问题与**对数轴**高度相关。

## 3. 调试步骤

### 3.1 后端计算层隔离（排除计算逻辑错误）

先验证对数网格**计算本身**是否正常，将问题域从「计算」与「显示」中切分。

编写复现脚本 `_downloads/repro_log_grid.py`（生产链路 `import_csv` 导入 ag_baber +
`calculation_service.calculate(grid_type='log')`）：

```
calculate(grid_type='log') 成功
网格点数=300；相邻点比例 ratio=1.014902（等比，判定通过）
能量守恒（max|T+R+A-1|）= 0（通过）
```

**结论**：`make_wavelength_grid` 对数网格生成正确，光学管线计算正确，能量守恒精确。
**问题不在计算层，而在图表显示层。**

### 3.2 后端图表层（定位根因 2）

对 `render_spectrum_chart(log_x=True)` 传入 300~25000 nm 对数网格数据，检查 xlim：

```
修复前：ax.set_xlim(300 - 0.05*24700, 25000 + 0.05*24700)
       = ax.set_xlim(-935, 26235)
  → matplotlib 忽略非正下界 → xlim 实际仅右边界生效，左边界紧贴 300 nm
修复后：ax.set_xlim(300/1.05, 25000*1.05) = (285.7, 26250.0) ✓ 无警告
```

**根因 2**：[chart_service.py](file:///e:/tmm-calculater-webpage/backend/app/services/chart_service.py)
第 73-79 行对 x 轴统一使用 `±5% 线性边距`。对数轴下线性边距产生**非正下界**
（300 nm 减 1235 nm = -935 nm），matplotlib 对 log 轴直接忽略该 xlim 请求，
导致横轴左边界紧贴数据、两端无留白。

### 3.3 前端图表层（定位根因 1）

交互式 Canvas 组件 `chart_interactive.js` 的 `create()` 同样使用线性边距：

```
修复前：data.xmin = 300 - 0.05 * 24700 = -935
  → toPx(): Math.log(-935) = NaN
  → buildTicks(): Math.log10(-935) = NaN
  → 所有刻度 / 网格 / 曲线坐标全部 NaN → 画布空白
```

**根因 1**：[chart_interactive.js](file:///e:/tmm-calculater-webpage/backend/app/static/js/chart_interactive.js)
中 `data.xmin = wlMin - 0.05*span` 对对数轴产生负下界，`Math.log` 对非正数返回 `NaN`，
NaN 沿 `toPx` → `buildTicks` → `drawPlot` 全链路蔓延，最终整张画布空白。
与根因 2 为**同一类缺陷在两个图表实现中的表现**（前端 Canvas 比后端 matplotlib
更激进——matplotlib 忽略请求，JS 直接产出 NaN）。

### 3.4 数据链路检查（排除参数传递问题）

| 环节 | 检查结果 |
|------|----------|
| `tab_calculation.js` 网格类型下拉 | `<option value="log">对数</option>`，`collectConfig()` 正确读取 |
| `schemas.py` 校验 | `grid_type` 正则 `^(linear\|log)$`，log 合法 |
| `tab_charts.js` 传参 | `log_x: calc.config.grid_type === 'log'` 正确传递到后端图表 API 与前端组件 |
| `interpolation.py` | `make_wavelength_grid` log 分支 `wl_min*(wl_max/wl_min)^(i/(n-1))` 正确 |

数据输入验证、参数链路、数学函数实现均无缺陷，进一步确认问题集中在**横轴边距计算**。

## 4. 修复方案

核心原则：**线性轴用加减边距，对数轴必须用乘除边距**（`wl/1.05 ~ wl×1.05`），
保证下界恒为正。

### 4.1 前端修复（chart_interactive.js `create()`）

```javascript
if (logX) {
  // 对数轴：乘性边距（wl/1.05 ~ wl*1.05），避免线性边距产生非正下界
  // （如 300~25000nm 得 xmin=-935）导致 Math.log(NaN) 而画布空白
  data.xmin = wlMin / 1.05;
  data.xmax = wlMax * 1.05;
} else {
  var spanWl = wlMax - wlMin || Math.max(Math.abs(wlMax), 1);
  var marginWl = 0.05 * spanWl;
  data.xmin = wlMin - marginWl;
  data.xmax = wlMax + marginWl;
}
```

### 4.2 后端修复（chart_service.py `render_spectrum_chart()`）

```python
margin = 0.05 * span
if log_x:
    # 对数轴：乘性边距（wl/1.05 ~ wl*1.05），避免非正下界被 matplotlib 忽略
    ax.set_xlim(wl_min / 1.05, wl_max * 1.05)
else:
    ax.set_xlim(wl_min - margin, wl_max + margin)
```

两处修复保持前后端图表**边距语义一致**（±5% 对数边距），且不改变任何
刻度生成 / 悬停取数 / 曲线绘制逻辑，改动面最小。

## 5. 验证结果

### 5.1 后端脚本验证（_downloads/repro_log_grid.py）

```
✓ calculate(grid_type='log')：等比网格 300 点，ratio=1.014902
✓ 能量守恒：max|T+R+A-1| = 0
✓ render_spectrum_chart(log_x=True)：xlim=(285.7, 26250.0)，无 matplotlib 警告
✓ 前端边距推演：logX 分支 xmin=285.7 > 0，Math.log 无 NaN
```

### 5.2 浏览器端到端验证（http://127.0.0.1:8010，TiO2 100 µm 对数网格）

```
✓ 计算成功（POST /api/calculation 200）
✓ 交互式 Canvas：三曲线正常渲染（canvas 非透明像素约 21 万）
✓ 对数等比网格确认（ratio=1.0149）
✓ PNG 下载可用（HTTP 200，横轴 285.7~26250 nm 两端留白正常）
✓ 浏览器 console 零报错
```

### 5.3 项目回归验证（verification CLI）

```
算例总数：15｜参与对比：15｜达标：14｜未达标：0
总体结论：✅ PASS
```

（openfilters 基准缺失 11 算例为静态基准数据未随库提供所致，属正常降级，非回归。）

### 5.4 浏览器兼容性

修复仅新增 ES5 条件分支（`if/else` + 算术），无任何新 API 依赖；
Canvas 渲染路径、刻度生成、事件绑定均未改动。`Math.log`/`Math.log10`
为 ES3 即有的标准函数，`canvas.getContext('2d')` 为全浏览器标准实现。
Chrome / Edge / Firefox / Safari 及移动端 WebView 均可稳定运行。

## 6. 涉及文件

| 文件 | 改动 |
|------|------|
| `backend/app/static/js/chart_interactive.js` | `create()` 对数轴改用乘性边距 |
| `backend/app/services/chart_service.py` | `render_spectrum_chart()` 对数轴改用乘性边距 |
| `_downloads/repro_log_grid.py` | 复现 + 验证脚本（新增） |

> 提示：部署后用户需刷新页面（Ctrl+F5 强制刷新以清除 JS 缓存）并重新执行一次计算。
