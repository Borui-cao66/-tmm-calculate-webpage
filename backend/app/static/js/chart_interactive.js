/* 交互式光谱图组件（M8 增强）：Canvas 重绘 + 悬停数据提示。
 *
 * 背景：原光谱图由后端 matplotlib 生成静态 SVG 图片，无法悬停取数。
 * 本组件按 matplotlib 同款样式（nature 配色 / PAR+长波色块 / 网格 / 图例）
 * 在前端用 Canvas 重绘，并实现鼠标悬停实时显示该波长处的 T/R/A 精确数值。
 *
 * 用法：
 *   var chart = App.spectrum.create(container, {
 *     wavelengths_nm: [...], transmittance: [...], reflectance: [...],
 *     absorptance: [...], par_mean_t: 0.85, emissivity: 0.95,
 *     lang: 'zh'|'en', log_x: false,
 *     par_band: [400, 700], lw_band: [8000, 14000],
 *   });
 *   chart.destroy();  // 离开页面时清理监听器
 */
window.App = window.App || {};

(function () {
  'use strict';

  var COLORS = ['#0072B2', '#D55E00', '#009E73']; // nature 前 3 色：T / R / A
  var PAR_BAND_COLOR = '#E8F5E9';
  var LW_BAND_COLOR = '#FFF3E0';
  var GRID_COLOR = 'rgba(0, 0, 0, 0.35)';
  var AXIS_COLOR = '#333333';
  var TEXT_COLOR = '#222222';

  // 曲线显示模式：'all'=T+A 同时显示；'t'=仅透射率；'a'=仅吸收率；
  // 'r'=仅反射率；'tr'=透射率+反射率；'ar'=吸收率+反射率；'full'=T+R+A 全部显示
  var MODE_ALL = 'all';
  var MODE_T = 't';
  var MODE_A = 'a';
  var MODE_R = 'r';
  var MODE_TR = 'tr';
  var MODE_AR = 'ar';
  var MODE_FULL = 'full';
  var VALID_MODES = [MODE_ALL, MODE_T, MODE_A, MODE_R, MODE_TR, MODE_AR, MODE_FULL];

  // 图例（含轴标签/标题）文案：与后端 app/charts/i18n.py 保持一致
  function strings(lang) {
    var zh = lang !== 'en';
    return {
      spectrum_title: zh ? '光谱透过率 / 反射率 / 吸收率' : 'Spectral Transmittance / Reflectance / Absorptance',
      wavelength_axis: zh ? '波长 (nm)' : 'Wavelength (nm)',
      ratio_axis: zh ? '比例' : 'Ratio',
      transmittance: zh ? '透过率 T' : 'Transmittance T',
      reflectance: zh ? '反射率 R' : 'Reflectance R',
      absorptance: zh ? '吸收率 A' : 'Absorptance A',
      par_region: zh ? 'PAR 光合区' : 'PAR region',
      lw_region: zh ? '长波热区' : 'LW thermal region',
      par_mean: zh ? 'PAR 平均透过率' : 'PAR mean T',
      emissivity: zh ? '长波发射率' : 'LW emissivity',
      unit_um: zh ? 'μm' : 'μm',
    };
  }

  function niceStep(raw) {
    // 选取 1/2/2.5/5/10 序列中首个 >= raw 的步长（与后端 MaxNLocator 策略一致）
    var base = Math.pow(10, Math.floor(Math.log10(raw)));
    var mult = raw / base;
    var cands = [1, 2, 2.5, 5, 10];
    for (var i = 0; i < cands.length; i += 1) {
      if (cands[i] >= mult) {
        return cands[i] * base;
      }
    }
    return 10 * base;
  }

  function buildTicks(xmin, xmax, logX) {
    var ticks = [];
    if (logX) {
      // 对数轴：跨越 >=1 个数量级时用 10 的幂；否则退化用线性 nice 刻度
      var lo = Math.log10(xmin);
      var hi = Math.log10(xmax);
      if (hi - lo >= 1) {
        var p = Math.ceil(lo);
        while (Math.pow(10, p) <= xmax) {
          var v = Math.pow(10, p);
          if (v >= xmin) {
            ticks.push(v);
          }
          p += 1;
        }
        return ticks;
      }
    }
    var step = niceStep((xmax - xmin) / 7);
    var first = Math.ceil(xmin / step) * step;
    for (var t = first; t <= xmax + step * 1e-6; t += step) {
      ticks.push(round(t));
    }
    return ticks;
  }

  function round(v) {
    var r = Math.round(v * 10000) / 10000;
    return r;
  }

  // 二分查找波长，返回插值结果；越界夹逼到端点
  function interpolate(wl, xs, ys) {
    var n = xs.length;
    if (n === 0) {
      return 0;
    }
    if (wl <= xs[0]) {
      return ys[0];
    }
    if (wl >= xs[n - 1]) {
      return ys[n - 1];
    }
    var lo = 0;
    var hi = n - 1;
    while (hi - lo > 1) {
      var mid = (lo + hi) >> 1;
      if (xs[mid] <= wl) {
        lo = mid;
      } else {
        hi = mid;
      }
    }
    var span = xs[hi] - xs[lo];
    if (span <= 0) {
      return ys[lo];
    }
    var ratio = (wl - xs[lo]) / span;
    return ys[lo] + ratio * (ys[hi] - ys[lo]);
  }

  function toPx(wl, geom, logX) {
    if (logX) {
      var lw = Math.log(wl);
      var lmin = Math.log(geom.xmin);
      var lmax = Math.log(geom.xmax);
      return geom.left + ((lw - lmin) / (lmax - lmin)) * geom.width;
    }
    return geom.left + ((wl - geom.xmin) / (geom.xmax - geom.xmin)) * geom.width;
  }

  function toWl(px, geom, logX) {
    var ratio = (px - geom.left) / geom.width;
    if (logX) {
      return Math.exp(Math.log(geom.xmin) + ratio * (Math.log(geom.xmax) - Math.log(geom.xmin)));
    }
    return geom.xmin + ratio * (geom.xmax - geom.xmin);
  }

  function create(container, data) {
    if (!container) {
      return null;
    }
    var lang = data.lang || 'zh';
    var logX = !!data.log_x;
    var txt = strings(lang);
    // 当前曲线显示模式（'all'/'t'/'a'/'r'/'tr'/'ar'/'full'），非法值回退到 'full'
    var mode = VALID_MODES.indexOf(data.mode) >= 0 ? data.mode : MODE_FULL;

    // 横轴范围：±5% 边距（与后端 chart_service 一致）。
    // 对数轴用乘性边距（wl/1.05 ~ wl*1.05），避免线性边距产生非正下界
    // （如 300~25000nm 得 xmin=-935）导致 Math.log(NaN) 而画布空白。
    var xs = data.wavelengths_nm;
    var wlMin = Infinity;
    var wlMax = -Infinity;
    for (var wi = 0; wi < xs.length; wi += 1) {
      var wv = xs[wi];
      if (wv < wlMin) {
        wlMin = wv;
      }
      if (wv > wlMax) {
        wlMax = wv;
      }
    }
    if (!isFinite(wlMin) || !isFinite(wlMax)) {
      wlMin = 300;
      wlMax = 800;
    }
    if (logX) {
      data.xmin = wlMin / 1.05;
      data.xmax = wlMax * 1.05;
    } else {
      var spanWl = wlMax - wlMin || Math.max(Math.abs(wlMax), 1);
      var marginWl = 0.05 * spanWl;
      data.xmin = wlMin - marginWl;
      data.xmax = wlMax + marginWl;
    }

    // ---- 构建 DOM：画布 + 提示浮层 ----
    var wrapper = document.createElement('div');
    wrapper.className = 'spectrum-canvas-wrap';
    var canvas = document.createElement('canvas');
    canvas.className = 'spectrum-canvas';
    wrapper.appendChild(canvas);
    var tip = document.createElement('div');
    tip.className = 'chart-tooltip';
    tip.style.display = 'none';
    wrapper.appendChild(tip);
    container.appendChild(wrapper);

    var ctx = canvas.getContext('2d');
    var dpr = window.devicePixelRatio || 1;
    var geom = null;
    var rafPending = false;
    // 当前悬停状态（requestAnimationFrame 统一消费；mouseleave 时设为 null 即可清空）
    var hover = null; // { wl_nm: number, t: number, r: number, a: number, px: number }
    // Y 轴比例分度刻度（0~1，间隔 0.2）：drawPlot 与 drawAxes 共用
    var yTicks = [0, 0.2, 0.4, 0.6, 0.8, 1.0];

    function draw() {
      var cssWidth = wrapper.clientWidth || 800;
      var cssHeight = Math.max(260, Math.round(cssWidth * 0.56));
      canvas.style.width = cssWidth + 'px';
      canvas.style.height = cssHeight + 'px';
      canvas.width = Math.round(cssWidth * dpr);
      canvas.height = Math.round(cssHeight * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

      // 绘图区几何（css 像素）：左 56px 轴标签，下 40px 轴标签，上 32px 标题，右 24px（图例移入坐标框内）
      var margin = { top: 32, right: 24, bottom: 40, left: 56 };
      geom = {
        left: margin.left,
        top: margin.top,
        width: Math.max(80, cssWidth - margin.left - margin.right),
        height: Math.max(80, cssHeight - margin.top - margin.bottom),
      };
      geom.right = geom.left + geom.width;
      geom.bottom = geom.top + geom.height;
      geom.xmin = data.xmin;
      geom.xmax = data.xmax;
      geom.ymin = -0.02;
      geom.ymax = 1.05;

      ctx.clearRect(0, 0, cssWidth, cssHeight);
      drawPlot();
      drawAxes();
      drawLegendAndAnnotation();
      drawHoverMarkers();
    }

    function yToPx(y) {
      return geom.bottom - ((y - geom.ymin) / (geom.ymax - geom.ymin)) * geom.height;
    }

    // 按当前显示模式返回需要绘制的曲线系列（T 蓝色 / R 橙色 / A 绿色，与图例一致）
    function visibleSeries() {
      var tSer = { xs: data.wavelengths_nm, ys: data.transmittance, color: COLORS[0] };
      var rSer = { xs: data.wavelengths_nm, ys: data.reflectance, color: COLORS[1] };
      var aSer = { xs: data.wavelengths_nm, ys: data.absorptance, color: COLORS[2] };
      if (mode === MODE_T) {
        return [tSer];
      }
      if (mode === MODE_A) {
        return [aSer];
      }
      if (mode === MODE_R) {
        return [rSer];
      }
      if (mode === MODE_TR) {
        return [tSer, rSer];
      }
      if (mode === MODE_AR) {
        return [aSer, rSer];
      }
      if (mode === MODE_FULL) {
        return [tSer, rSer, aSer];
      }
      return [tSer, aSer];
    }

    // 当前模式可见的 (数值, 颜色) 对：悬停圆点与提示窗共用
    function visibleHoverValues() {
      var out = [];
      // full（全部显示）：按 T/R/A 顺序
      if (mode === MODE_FULL) {
        out.push({ value: hover.t, color: COLORS[0], key: 'T' });
        out.push({ value: hover.r, color: COLORS[1], key: 'R' });
        out.push({ value: hover.a, color: COLORS[2], key: 'A' });
        return out;
      }
      if (mode === MODE_ALL || mode === MODE_T || mode === MODE_TR) {
        out.push({ value: hover.t, color: COLORS[0], key: 'T' });
      }
      if (mode === MODE_ALL || mode === MODE_A || mode === MODE_AR) {
        out.push({ value: hover.a, color: COLORS[2], key: 'A' });
      }
      if (mode === MODE_R || mode === MODE_TR || mode === MODE_AR) {
        out.push({ value: hover.r, color: COLORS[1], key: 'R' });
      }
      return out;
    }

    function drawBand(x1, x2, color) {
      if (geom.xmax <= x1 || x2 <= geom.xmin) {
        return; // 波段完全在可视范围外
      }
      var px1 = Math.max(geom.left, toPx(x1, geom, logX));
      var px2 = Math.min(geom.right, toPx(x2, geom, logX));
      ctx.fillStyle = color;
      ctx.globalAlpha = 0.9;
      ctx.fillRect(px1, geom.top, px2 - px1, geom.height);
      ctx.globalAlpha = 1;
    }

    function drawPlot() {
      // 色块（底层）
      if (data.par_band) {
        drawBand(data.par_band[0], data.par_band[1], PAR_BAND_COLOR);
      }
      if (data.lw_band) {
        drawBand(data.lw_band[0], data.lw_band[1], LW_BAND_COLOR);
      }

      // 网格（水平 0~1 每 0.2；垂直按刻度）
      ctx.strokeStyle = GRID_COLOR;
      ctx.lineWidth = 0.4;
      for (var ty = 0; ty < yTicks.length; ty += 1) {
        var gy = yTicks[ty];
        var py = yToPx(gy);
        ctx.beginPath();
        ctx.moveTo(geom.left, py);
        ctx.lineTo(geom.right, py);
        ctx.stroke();
      }
      var ticks = buildTicks(geom.xmin, geom.xmax, logX);
      for (var i = 0; i < ticks.length; i += 1) {
        var px = toPx(ticks[i], geom, logX);
        ctx.beginPath();
        ctx.moveTo(px, geom.top);
        ctx.lineTo(px, geom.bottom);
        ctx.stroke();
      }

      // 曲线（按当前显示模式绘制：T 蓝色 / R 橙色 / A 绿色）
      var series = visibleSeries();
      for (var s = 0; s < series.length; s += 1) {
        var ser = series[s];
        ctx.strokeStyle = ser.color;
        ctx.lineWidth = 1.5;
        ctx.lineJoin = 'round';
        ctx.beginPath();
        var started = false;
        for (var k = 0; k < ser.xs.length; k += 1) {
          var sx = toPx(ser.xs[k], geom, logX);
          var sy = yToPx(ser.ys[k]);
          if (sx < geom.left || sx > geom.right) {
            continue;
          }
          if (!started) {
            ctx.moveTo(sx, sy);
            started = true;
          } else {
            ctx.lineTo(sx, sy);
          }
        }
        ctx.stroke();
      }
    }

    function drawAxes() {
      // 轴边框
      ctx.strokeStyle = AXIS_COLOR;
      ctx.lineWidth = 0.8;
      ctx.strokeRect(geom.left, geom.top, geom.width, geom.height);

      // 刻度文字与短线
      ctx.fillStyle = TEXT_COLOR;
      ctx.font = '11px "Microsoft YaHei", "PingFang SC", sans-serif';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'top';
      var ticks = buildTicks(geom.xmin, geom.xmax, logX);
      for (var i = 0; i < ticks.length; i += 1) {
        var px = toPx(ticks[i], geom, logX);
        ctx.beginPath();
        ctx.moveTo(px, geom.bottom);
        ctx.lineTo(px, geom.bottom + 4);
        ctx.stroke();
        ctx.fillText(formatTick(ticks[i]), px, geom.bottom + 6);
      }
      ctx.textAlign = 'right';
      ctx.textBaseline = 'middle';
      for (var ty = 0; ty < yTicks.length; ty += 1) {
        var gy = yTicks[ty];
        var py = yToPx(gy);
        ctx.beginPath();
        ctx.moveTo(geom.left - 4, py);
        ctx.lineTo(geom.left, py);
        ctx.stroke();
        ctx.fillText(formatY(gy), geom.left - 6, py);
      }

      // 轴标签
      ctx.fillStyle = TEXT_COLOR;
      ctx.font = '12px "Microsoft YaHei", "PingFang SC", sans-serif';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(txt.wavelength_axis, geom.left + geom.width / 2, geom.bottom + 26);
      ctx.save();
      ctx.translate(16, geom.top + geom.height / 2);
      ctx.rotate(-Math.PI / 2);
      ctx.fillText(txt.ratio_axis, 0, 0);
      ctx.restore();

      // 标题
      ctx.font = 'bold 14px "Microsoft YaHei", "PingFang SC", sans-serif';
      ctx.fillText(txt.spectrum_title, (geom.left + geom.right) / 2, 10);
    }

    function formatTick(v) {
      if (v >= 10000) {
        return String(Math.round(v));
      }
      if (Math.abs(v - Math.round(v)) < 1e-6) {
        return String(Math.round(v));
      }
      return String(round(v));
    }

    function formatY(v) {
      // y轴刻度固定 0/0.2/0.4/0.6/0.8/1.0：避免浮点累加 0.2*3=0.6000000000000001
      if (v === 0) return '0';
      if (v === 1) return '1';
      return v.toFixed(1);
    }

    function drawLegendAndAnnotation() {
      // 图例（坐标框内右上角，半透明白背景防曲线叠加遮挡）：按当前显示模式列 T/R/A 线 + 波段色块
      var lines = [];
      if (mode === MODE_T) {
        lines.push({ kind: 'line', color: COLORS[0], label: txt.transmittance });
      } else if (mode === MODE_A) {
        lines.push({ kind: 'line', color: COLORS[2], label: txt.absorptance });
      } else if (mode === MODE_R) {
        lines.push({ kind: 'line', color: COLORS[1], label: txt.reflectance });
      } else if (mode === MODE_TR) {
        lines.push({ kind: 'line', color: COLORS[0], label: txt.transmittance });
        lines.push({ kind: 'line', color: COLORS[1], label: txt.reflectance });
      } else if (mode === MODE_AR) {
        lines.push({ kind: 'line', color: COLORS[2], label: txt.absorptance });
        lines.push({ kind: 'line', color: COLORS[1], label: txt.reflectance });
      } else if (mode === MODE_FULL) {
        lines.push({ kind: 'line', color: COLORS[0], label: txt.transmittance });
        lines.push({ kind: 'line', color: COLORS[1], label: txt.reflectance });
        lines.push({ kind: 'line', color: COLORS[2], label: txt.absorptance });
      } else {
        lines.push({ kind: 'line', color: COLORS[0], label: txt.transmittance });
        lines.push({ kind: 'line', color: COLORS[2], label: txt.absorptance });
      }
      if (data.par_band) {
        lines.push({ kind: 'patch', color: PAR_BAND_COLOR, label: txt.par_region + ' (' + data.par_band[0] + '~' + data.par_band[1] + ' nm)' });
      }
      if (data.lw_band) {
        // 长波段值以 nm 存储，显示时转为 μm（8000 nm → 8 μm）
        lines.push({ kind: 'patch', color: LW_BAND_COLOR, label: txt.lw_region + ' (' + Math.round(data.lw_band[0] / 1000) + '~' + Math.round(data.lw_band[1] / 1000) + ' μm)' });
      }
      ctx.font = '11px "Microsoft YaHei", "PingFang SC", sans-serif';
      ctx.textAlign = 'left';
      ctx.textBaseline = 'middle';
      var rowH = 17;
      var padX = 10;
      var padY = 8;
      var markWidth = 20;
      var markGap = 6;
      // 先算图例最大文字宽度 → 决定右对齐锚点
      var legendTextMax = 0;
      for (var i = 0; i < lines.length; i += 1) {
        var w = ctx.measureText(lines[i].label).width;
        if (w > legendTextMax) {
          legendTextMax = w;
        }
      }
      var legendInnerW = markWidth + markGap + legendTextMax;
      var legendOuterW = padX * 2 + legendInnerW;
      var legendOuterH = padY * 2 + Math.max(1, lines.length) * rowH - 2;
      // 指标框（PAR + 长波发射率）：放在图例下方，间距 6px
      var notes = [];
      if (data.par_mean_t !== null && data.par_mean_t !== undefined) {
        notes.push(txt.par_mean + ' ' + Number(data.par_mean_t).toFixed(2));
      }
      if (data.emissivity !== null && data.emissivity !== undefined) {
        notes.push(txt.emissivity + ' ' + Number(data.emissivity).toFixed(3));
      }
      var noteRowH = 15;
      var notePadX = 10;
      var notePadY = 6;
      var noteTextMax = 0;
      for (var m = 0; m < notes.length; m += 1) {
        var nw = ctx.measureText(notes[m]).width;
        if (nw > noteTextMax) {
          noteTextMax = nw;
        }
      }
      var noteOuterW = notes.length ? notePadX * 2 + noteTextMax : 0;
      var noteOuterH = notes.length ? notePadY * 2 + notes.length * noteRowH - 2 : 0;
      var blockGap = 6;
      var totalW = Math.max(legendOuterW, noteOuterW);
      var totalH = legendOuterH + (noteOuterH ? noteOuterH + blockGap : 0);
      // 坐标框内右上角：距上内缘 6px、距右内缘 6px（图例，5 项不做底色）
      var legendAnchorX = geom.right - 6 - legendOuterW;
      if (legendAnchorX < geom.left + 4) {
        legendAnchorX = geom.left + 4; // 极端小画布兜底
      }
      var legendAnchorY = geom.top + 6;

      // 1) 画图例内容（无白底、无描边，直接画线/色块 + 文字）
      var markX = legendAnchorX + padX;
      var textX = markX + markWidth + markGap;
      for (var ii = 0; ii < lines.length; ii += 1) {
        var y = legendAnchorY + padY + ii * rowH + rowH / 2 - 1;
        if (lines[ii].kind === 'line') {
          ctx.strokeStyle = lines[ii].color;
          ctx.lineWidth = 2.5;
          ctx.beginPath();
          ctx.moveTo(markX, y);
          ctx.lineTo(markX + markWidth, y);
          ctx.stroke();
        } else {
          ctx.fillStyle = lines[ii].color;
          ctx.globalAlpha = 0.9;
          ctx.fillRect(markX, y - 6, markWidth, 12);
          ctx.globalAlpha = 1;
          ctx.strokeStyle = 'rgba(0,0,0,0.18)';
          ctx.lineWidth = 0.5;
          ctx.strokeRect(markX, y - 6, markWidth, 12);
        }
        ctx.fillStyle = TEXT_COLOR;
        ctx.fillText(lines[ii].label, textX, y);
      }

      // 2) 画指标文本（无白底、无描边）→ 放在坐标框内右中部（避免与右上角 5 项图例重叠）
      if (notes.length) {
        var rightPad = 6;
        var textYBase = geom.top + geom.height * 0.52;
        for (var nn = 0; nn < notes.length; nn += 1) {
          var textY = textYBase + nn * noteRowH;
          var textW = ctx.measureText(notes[nn]).width;
          var noteX = geom.right - rightPad - textW;
          if (noteX < geom.left + 4) {
            noteX = geom.left + 4;
          }
          ctx.fillStyle = TEXT_COLOR;
          ctx.fillText(notes[nn], noteX, textY);
        }
      }
    }

    // ---- 悬停标记：垂线 + T/R/A 三个圆点 + X 轴菱形（仅当 hover 非空时绘制） ----
    function drawHoverMarkers() {
      if (!hover) return;
      var hpx = hover.px;
      if (hpx < geom.left) hpx = geom.left;
      if (hpx > geom.right) hpx = geom.right;

      // 1) 垂直指引线（细灰虚线，贯穿绘图区）
      ctx.save();
      ctx.strokeStyle = 'rgba(120, 120, 120, 0.55)';
      ctx.lineWidth = 0.8;
      ctx.setLineDash([4, 3]);
      ctx.beginPath();
      ctx.moveTo(hpx, geom.top);
      ctx.lineTo(hpx, geom.bottom);
      ctx.stroke();
      ctx.restore();

      // 2) 可见曲线（T/A，按模式）的悬停目标点：各自对应色描边，白色填充空心圆
      var hoverVals = visibleHoverValues();
      for (var s = 0; s < hoverVals.length; s += 1) {
        var py = yToPx(hoverVals[s].value);
        if (py < geom.top - 6) py = geom.top - 6;
        if (py > geom.bottom + 6) py = geom.bottom + 6;
        // 外圈：曲线本色粗描边
        ctx.beginPath();
        ctx.arc(hpx, py, 6, 0, Math.PI * 2);
        ctx.fillStyle = '#ffffff';
        ctx.fill();
        ctx.lineWidth = 2;
        ctx.strokeStyle = hoverVals[s].color;
        ctx.stroke();
        // 内圈：本色实心小圆点，像示例图里的红色中心
        ctx.beginPath();
        ctx.arc(hpx, py, 2.6, 0, Math.PI * 2);
        ctx.fillStyle = hoverVals[s].color;
        ctx.fill();
      }

      // 3) X 轴菱形标记（钻石形，与曲线配色一致，示例图中是蓝色菱形）
      var dx = 7;
      var baseY = geom.bottom;
      ctx.save();
      ctx.fillStyle = COLORS[0];
      ctx.strokeStyle = '#ffffff';
      ctx.lineWidth = 1.2;
      ctx.beginPath();
      ctx.moveTo(hpx, baseY + dx + 1);
      ctx.lineTo(hpx + dx, baseY + 1);
      ctx.lineTo(hpx, baseY - dx + 1);
      ctx.lineTo(hpx - dx, baseY + 1);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
      ctx.restore();
    }

    function handleMove(evt) {
      var rect = canvas.getBoundingClientRect();
      var mx = evt.clientX - rect.left;
      var my = evt.clientY - rect.top;
      if (!geom || mx < geom.left || mx > geom.right || my < geom.top || my > geom.bottom) {
        if (hover !== null) {
          hover = null;
          scheduleRedraw(false);
        }
        tip.style.display = 'none';
        return;
      }
      var wl = toWl(mx, geom, logX);
      var t = interpolate(wl, data.wavelengths_nm, data.transmittance);
      var r = interpolate(wl, data.wavelengths_nm, data.reflectance);
      var a = interpolate(wl, data.wavelengths_nm, data.absorptance);
      // 统一的悬停状态（供 Canvas 标记点 + tooltip 共用）
      hover = {
        wl_nm: wl,
        px: toPx(wl, geom, logX), // 精确对齐该波长的 x 像素
        t: t,
        r: r,
        a: a,
        mx: mx,
        my: my,
        rectW: rect.width,
        rectH: rect.height,
      };

      renderTooltip();
      tip.style.display = 'block';

      // 定位：优先把 tooltip 放在"鼠标右上方"；若右/上空间不够则翻转，避免遮挡关键曲线
      var tipW = tip.offsetWidth;
      var tipH = tip.offsetHeight;
      var gapX = 16; // 与垂线/鼠标点的水平间距
      var gapY = 14; // 垂直间距
      var left = hover.px + gapX; // 对齐目标点右侧（而非鼠标），更有视觉关联
      var top = my - tipH - gapY; // 优先鼠标上方

      // 水平翻转：右侧不够，放左侧
      if (left + tipW > rect.width - 4) {
        left = hover.px - gapX - tipW;
      }
      // 垂直翻转：上方不够，放下方
      if (top < 4) {
        top = my + gapY;
        // 下方也不够则兜底贴底
        if (top + tipH > rect.height - 4) {
          top = Math.max(4, rect.height - tipH - 4);
        }
      }
      left = Math.max(4, Math.min(left, rect.width - tipW - 4));
      tip.style.left = Math.round(left) + 'px';
      tip.style.top = Math.round(top) + 'px';

      scheduleRedraw(true);
    }

    // 按当前显示模式重建 tooltip 内容（模式切换时保持悬停提示同步更新）
    function renderTooltip() {
      if (!hover) return;
      // 信息窗内容：仿示例格式 "1.38 μm，T=0.95401，A=0.04599"
      // 波长统一显示为 μm（保留 2 位小数，符合 1.38 样式）；T/A 显示 5 位小数
      var wlUm = hover.wl_nm / 1000;
      var wlStr;
      if (wlUm >= 10) {
        wlStr = Number(wlUm).toFixed(1);
      } else {
        wlStr = Number(wlUm).toFixed(2);
      }
      var zh = lang !== 'en';
      var umLabel = ' ' + txt.unit_um;
      var firstLine = wlStr + umLabel;
      var tipLines = ['<div class="ctt-line ctt-wl">' + firstLine + '</div>'];
      var hoverVals = visibleHoverValues();
      for (var vi = 0; vi < hoverVals.length; vi += 1) {
        var label = hoverVals[vi].key + ' = ' + Number(hoverVals[vi].value).toFixed(5);
        tipLines.push(
          '<div class="ctt-line"><span class="ctt-swatch" style="background:' + hoverVals[vi].color + '"></span>' + label + '</div>'
        );
      }
      tip.innerHTML = tipLines.join('');
    }

    function handleLeave() {
      if (hover !== null) {
        hover = null;
        scheduleRedraw(false);
      }
      tip.style.display = 'none';
    }

    // 统一的 rAF 调度：移动时只合并不必要的重绘，且在 mouseleave 时单独调用一次清除标记
    var rafDrawPending = false;
    function scheduleRedraw(keepTooltip) {
      if (rafDrawPending) return;
      rafDrawPending = true;
      window.requestAnimationFrame(function () {
        rafDrawPending = false;
        if (!geom) return;
        draw();
        if (!keepTooltip && !hover) {
          tip.style.display = 'none';
        }
      });
    }

    function scheduleDraw() {
      scheduleRedraw(false);
    }

    canvas.addEventListener('mousemove', handleMove);
    canvas.addEventListener('mouseleave', handleLeave);
    var resizeObserver = typeof ResizeObserver !== 'undefined' ? new ResizeObserver(scheduleDraw) : null;
    if (resizeObserver) {
      resizeObserver.observe(wrapper);
    }

    draw();

    return {
      setMode: function (newMode) {
        // 切换曲线显示模式（'all'/'t'/'a'/'r'/'tr'/'ar'/'full'），非法值忽略；切换后立即重绘
        if (VALID_MODES.indexOf(newMode) < 0 || newMode === mode) {
          return;
        }
        mode = newMode;
        if (hover) {
          renderTooltip(); // 悬停中：同步更新提示窗内容（仅保留可见曲线）
          scheduleRedraw(true);
        } else {
          scheduleRedraw(false);
        }
      },
      getMode: function () {
        // 返回当前显示模式，供外部判断"再次点击已选中按钮 → 取消回全部显示"
        return mode;
      },
      destroy: function () {
        if (resizeObserver) {
          resizeObserver.disconnect();
        }
        canvas.removeEventListener('mousemove', handleMove);
        canvas.removeEventListener('mouseleave', handleLeave);
        if (wrapper.parentNode) {
          wrapper.parentNode.removeChild(wrapper);
        }
      },
    };
  }

  App.spectrum = {
    create: create,
    COLORS: COLORS,
    PAR_BAND_COLOR: PAR_BAND_COLOR,
    LW_BAND_COLOR: LW_BAND_COLOR,
  };
})();
