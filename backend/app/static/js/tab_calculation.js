/* Tab2 性能计算（M8/T8.5）：层列表动态增删/排序（拖拽+按钮）、
   高级参数折叠配置、计算 → 结果卡片 + 降级标注 + 图表区。
   计算结果存入 App.state.currentCalc 供历史/匹配/AI/报告复用。 */
window.App = window.App || {};

(function () {
  'use strict';

  var ui = App.ui;
  var api = App.api;

  var container = null;
  var materialsCache = [];
  var layers = []; // {material_id, thickness, unit}
  var currentResult = null;

  function render(c) {
    container = c;
    App.state = App.state || {};
    container.innerHTML =
      ui.card('层结构', '设置多层薄膜结构（1~10 层，入射侧自上而下）。') +
      '<div class="card">' +
      '  <div id="calc-layers"></div>' +
      '  <div class="form-row">' +
      '    <button type="button" class="btn small" id="calc-add-layer">＋ 添加层</button>' +
      '    <button type="button" class="btn secondary small" id="calc-reset">清空</button>' +
      '  </div>' +
      '</div>' +
      ui.card('计算配置', '', '') +
      '<div class="card">' +
      '  <button type="button" class="btn small secondary" id="calc-adv-toggle">高级参数 ▾</button>' +
      '  <div id="calc-adv" style="display:none;margin-top:10px">' +
      '    <div class="form-row">' +
      '      <div class="form-group"><label>波长下限 nm</label><input type="number" step="any" id="cfg-wl-min" value="300"></div>' +
      '      <div class="form-group"><label>波长上限 nm</label><input type="number" step="any" id="cfg-wl-max" value="25000"></div>' +
      '      <div class="form-group"><label>采样点数</label><input type="number" id="cfg-samples" value="1000"></div>' +
      '    </div>' +
      '    <div id="calc-coverage-status"></div>' +
      '    <div class="form-row">' +
      '      <div class="form-group"><label>网格类型</label><select id="cfg-grid"><option value="log">对数</option><option value="linear">线性</option></select></div>' +
      '      <div class="form-group"><label>入射角 °</label><input type="number" step="any" id="cfg-angle" value="0"></div>' +
      '      <div class="form-group"><label>偏振（斜入射）</label><select id="cfg-pol"><option value="s">s</option><option value="p">p</option></select></div>' +
      '    </div>' +
      '    <div class="form-row">' +
      '      <div class="form-group"><label>长波段下限 nm</label><input type="number" step="any" id="cfg-lw-min" value="8000"></div>' +
      '      <div class="form-group"><label>长波段上限 nm</label><input type="number" step="any" id="cfg-lw-max" value="14000"></div>' +
      '      <div class="form-group"><label>黑体温度 K</label><input type="number" step="any" id="cfg-bb-temp" value="300"></div>' +
      '    </div>' +
      '  </div>' +
      '  <div class="form-row" style="margin-top:12px">' +
      '    <button type="button" class="btn" id="calc-run">计算</button>' +
      '  </div>' +
      '</div>' +
      '<div id="calc-result"></div>';

    document.getElementById('calc-adv-toggle').addEventListener('click', function () {
      var adv = document.getElementById('calc-adv');
      var show = adv.style.display === 'none';
      adv.style.display = show ? 'block' : 'none';
      this.textContent = show ? '高级参数 ▴' : '高级参数 ▾';
    });
    document.getElementById('calc-add-layer').addEventListener('click', function () {
      addLayer();
    });
    document.getElementById('calc-reset').addEventListener('click', function () {
      layers = [];
      renderLayers();
    });
    document.getElementById('calc-run').addEventListener('click', runCalculation);

    // 用设置页保存的默认参数预填充高级参数表单（原硬编码默认值导致设置不生效）
    loadDefaults();
    loadMaterials().then(function () {
      // 恢复上次会话的层结构
      if (App.state.calcLayers && App.state.calcLayers.length) {
        layers = App.state.calcLayers;
      } else {
        layers = [
          { material_id: '', thickness: 100, unit: 'μm' },
          { material_id: '', thickness: 100, unit: 'μm' },
        ];
      }
      renderLayers();
      updateCoverageStatus();
    });
  }

  async function loadMaterials() {
    try {
      materialsCache = await ui.run(function () {
        return api.get('/api/materials');
      }, { toast: false });
    } catch (err) {
      materialsCache = [];
    }
  }

  // 读取设置页保存的默认计算参数并填充高级参数表单；读取失败保持现有值
  async function loadDefaults() {
    try {
      var d = await ui.run(function () { return api.get('/api/config/defaults'); }, { toast: false });
      var map = {
        'cfg-wl-min': d.wavelength_min_nm,
        'cfg-wl-max': d.wavelength_max_nm,
        'cfg-samples': d.sample_points,
        'cfg-grid': d.grid_type,
        'cfg-angle': d.angle_incidence_deg,
        'cfg-pol': d.polarization,
        'cfg-lw-min': d.lw_band_min_nm,
        'cfg-lw-max': d.lw_band_max_nm,
        'cfg-bb-temp': d.blackbody_temp_k,
      };
      Object.keys(map).forEach(function (id) {
        var el = document.getElementById(id);
        if (el && map[id] !== null && map[id] !== undefined) {
          el.value = map[id];
        }
      });
    } catch (err) {
      /* 读取失败则沿用表单当前值 */
    }
  }

  function materialOptions(selectedId) {
    var opts = '<option value="">— 选择材料 —</option>';
    materialsCache.forEach(function (m) {
      opts += '<option value="' + m.id + '"' + (m.id === selectedId ? ' selected' : '') + '>' +
        ui.escapeHtml(m.name) + '</option>';
    });
    return opts;
  }

  function addLayer() {
    if (layers.length >= 10) {
      ui.toast('最多支持 10 层结构', 'error');
      return;
    }
    layers.push({ material_id: '', thickness: 100, unit: 'μm' });
    renderLayers();
  }

  function renderLayers() {
    var wrap = document.getElementById('calc-layers');
    if (!layers.length) {
      wrap.innerHTML = '<p class="empty-tip">暂无层，点击"添加层"。</p>';
      return;
    }
    wrap.innerHTML = layers.map(function (layer, index) {
      return (
        '<div class="layer-row" data-index="' + index + '" draggable="true">' +
        '<span class="drag-handle" title="拖拽排序">⠿</span>' +
        '<span class="layer-index">' + (index + 1) + '</span>' +
        '<div class="form-group" style="min-width:220px"><label>材料</label>' +
        '<select class="layer-mat">' + materialOptions(layer.material_id) + '</select></div>' +
        '<div class="form-group" style="min-width:110px"><label>厚度</label>' +
        '<input type="number" step="any" class="layer-thick" value="' + layer.thickness + '"></div>' +
        '<div class="form-group" style="min-width:90px"><label>单位</label>' +
        '<select class="layer-unit">' +
        unitOptions(layer.unit) +
        '</select></div>' +
        '<div class="item-actions">' +
        '  <button type="button" class="btn small secondary layer-up" title="上移">↑</button>' +
        '  <button type="button" class="btn small secondary layer-down" title="下移">↓</button>' +
        '  <button type="button" class="btn small danger layer-del" title="删除">✕</button>' +
        '</div>' +
        '</div>'
      );
    }).join('');

    wrap.querySelectorAll('.layer-row').forEach(function (row) {
      var index = Number(row.dataset.index);
      row.querySelector('.layer-mat').addEventListener('change', function () {
        layers[index].material_id = this.value;
        updateCoverageStatus();
      });
      row.querySelector('.layer-thick').addEventListener('input', function () {
        layers[index].thickness = Number(this.value);
      });
      row.querySelector('.layer-unit').addEventListener('change', function () {
        layers[index].unit = this.value;
      });
      row.querySelector('.layer-up').addEventListener('click', function () {
        moveLayer(index, -1);
      });
      row.querySelector('.layer-down').addEventListener('click', function () {
        moveLayer(index, 1);
      });
      row.querySelector('.layer-del').addEventListener('click', function () {
        layers.splice(index, 1);
        renderLayers();
      });
      // 拖拽排序（原生 HTML5 DnD）
      row.addEventListener('dragstart', function (e) {
        e.dataTransfer.setData('text/plain', String(index));
        row.style.opacity = '0.5';
      });
      row.addEventListener('dragend', function () {
        row.style.opacity = '';
      });
      row.addEventListener('dragover', function (e) {
        e.preventDefault();
      });
      row.addEventListener('drop', function (e) {
        e.preventDefault();
        var from = Number(e.dataTransfer.getData('text/plain'));
        var to = index;
        if (from === to || !isFinite(from)) {
          return;
        }
        var item = layers.splice(from, 1)[0];
        layers.splice(to, 0, item);
        renderLayers();
      });
    });
  }

  function unitOptions(selected) {
    var units = ['nm', 'μm', 'mm', 'cm', 'm'];
    return units.map(function (u) {
      return '<option value="' + u + '"' + (u === selected ? ' selected' : '') + '>' + u + '</option>';
    }).join('');
  }

  function moveLayer(index, delta) {
    var target = index + delta;
    if (target < 0 || target >= layers.length) {
      return;
    }
    var item = layers.splice(index, 1)[0];
    layers.splice(target, 0, item);
    renderLayers();
  }

  // ---- 波长数据覆盖提示（仅使用实测数据，不做外推） ----

  function fmt0(value) {
    var n = Number(value);
    return isFinite(n) ? Math.round(n).toString() : '—';
  }

  // 计算当前层组合的公共可计算波长范围（各层材料覆盖区间的交集）
  function currentCoverage() {
    var ranges = [];
    layers.forEach(function (layer) {
      if (!layer.material_id) {
        return;
      }
      var mat = materialsCache.find(function (m) { return m.id === layer.material_id; });
      if (!mat || !mat.optical || mat.optical.length < 2) {
        return;
      }
      var wls = mat.optical.map(function (p) { return p.wavelength_nm; });
      ranges.push({
        name: mat.name,
        min: Math.min.apply(null, wls),
        max: Math.max.apply(null, wls),
      });
    });
    if (!ranges.length) {
      return null;
    }
    var min = Math.max.apply(null, ranges.map(function (r) { return r.min; }));
    var max = Math.min.apply(null, ranges.map(function (r) { return r.max; }));
    var limiting = ranges
      .filter(function (r) { return r.min === min || r.max === max; })
      .map(function (r) { return r.name; });
    return { min: min, max: max, limiting: limiting };
  }

  function coverageHintHtml(coverage) {
    if (!coverage) {
      return '选择材料后，此处将显示当前组合的可计算波长范围';
    }
    var limited = coverage.limiting && coverage.limiting.length
      ? '（受限材料：' + coverage.limiting.map(function (n) { return ui.escapeHtml(n); }).join('、') + '）'
      : '';
    return '当前材料组合可计算波长范围：<strong>' + fmt0(coverage.min) + '–' + fmt0(coverage.max) + ' nm</strong>' +
      limited + '。计算仅使用实测数据。';
  }

  function updateCoverageStatus() {
    var wrap = document.getElementById('calc-coverage-status');
    if (wrap) {
      wrap.innerHTML = '<p class="field-hint">' + coverageHintHtml(currentCoverage()) + '</p>';
    }
  }

  // 展开高级参数面板（展示波长输入与提示）
  function expandAdvanced() {
    var adv = document.getElementById('calc-adv');
    var toggle = document.getElementById('calc-adv-toggle');
    if (adv && adv.style.display === 'none') {
      adv.style.display = 'block';
      if (toggle) {
        toggle.textContent = '高级参数 ▴';
      }
    }
  }

  // 渲染内联错误：波长范围超出数据覆盖，并提供一键修正
  function renderCoverageError(coverage, requested) {
    var wrap = document.getElementById('calc-coverage-status');
    if (!wrap) {
      return;
    }
    var reqText = requested
      ? fmt0(requested.wavelength_min_nm) + '–' + fmt0(requested.wavelength_max_nm) + ' nm'
      : '当前输入';
    var limited = coverage.limiting && coverage.limiting.length
      ? '。受限材料：' + coverage.limiting.map(function (n) { return ui.escapeHtml(n); }).join('、')
      : '';
    wrap.innerHTML =
      '<div class="coverage-error" role="alert">' +
      '  <p class="coverage-error-title">波长范围超出数据覆盖</p>' +
      '  <p>您输入的 ' + reqText + ' 超出所选材料的光学数据覆盖范围。' +
      '当前可计算范围为 <strong>' + fmt0(coverage.min) + '–' + fmt0(coverage.max) + ' nm</strong>' +
      limited + '。超出部分没有实测数据，无法计算。</p>' +
      '  <button type="button" class="btn small secondary" id="cfg-coverage-fix">使用可计算范围</button>' +
      '</div>';
    var fix = document.getElementById('cfg-coverage-fix');
    if (fix) {
      fix.addEventListener('click', function () {
        document.getElementById('cfg-wl-min').value = fmt0(coverage.min);
        document.getElementById('cfg-wl-max').value = fmt0(coverage.max);
        updateCoverageStatus();
        ui.toast('波长范围已调整为可计算范围', 'success');
      });
    }
  }

  function collectConfig() {
    return {
      wavelength_min_nm: Number(document.getElementById('cfg-wl-min').value),
      wavelength_max_nm: Number(document.getElementById('cfg-wl-max').value),
      sample_points: Number(document.getElementById('cfg-samples').value),
      grid_type: document.getElementById('cfg-grid').value,
      angle_incidence_deg: Number(document.getElementById('cfg-angle').value),
      polarization: document.getElementById('cfg-pol').value,
      lw_band_min_nm: Number(document.getElementById('cfg-lw-min').value),
      lw_band_max_nm: Number(document.getElementById('cfg-lw-max').value),
      blackbody_temp_k: Number(document.getElementById('cfg-bb-temp').value),
    };
  }

  function collectLayers() {
    var valid = layers.filter(function (l) {
      return l.material_id && l.thickness > 0;
    });
    return valid.map(function (l) {
      return { material_id: l.material_id, thickness: l.thickness, unit: l.unit };
    });
  }

  async function runCalculation() {
    var validLayers = collectLayers();
    if (!validLayers.length) {
      ui.toast('请至少选择一层材料并填写有效厚度', 'error');
      return;
    }
    var config = collectConfig();
    // 前端预检：波长范围必须落在材料实测数据覆盖区间内（不做外推）
    var coverage = currentCoverage();
    if (coverage && (config.wavelength_min_nm < coverage.min || config.wavelength_max_nm > coverage.max)) {
      expandAdvanced();
      renderCoverageError(coverage, config);
      ui.toast('波长范围超出材料数据覆盖范围，请调整后重试', 'error');
      return;
    }
    try {
      currentResult = await ui.run(function () {
        return api.post('/api/calculation', { layers: validLayers, config: config });
      });
      App.state.currentCalc = {
        layers: validLayers,
        config: config,
        result: currentResult,
      };
      App.state.calcLayers = layers.slice();
      renderResult(validLayers, config, currentResult);
      ui.toast('计算完成', 'success');
    } catch (err) {
      // 后端兜底：数据覆盖超范围时展示内联错误（含精确可计算范围）
      if (err && err.code === 'WAVELENGTH_OUT_OF_RANGE') {
        var detail = err.detail || {};
        expandAdvanced();
        renderCoverageError(
          {
            min: detail.min_nm != null ? detail.min_nm : NaN,
            max: detail.max_nm != null ? detail.max_nm : NaN,
            limiting: detail.limiting_materials || [],
          },
          {
            wavelength_min_nm: detail.request_min_nm != null ? detail.request_min_nm : config.wavelength_min_nm,
            wavelength_max_nm: detail.request_max_nm != null ? detail.request_max_nm : config.wavelength_max_nm,
          }
        );
      }
      // 其他错误：run 已 toast
    }
  }

  // ---- 结果展示 ----

  function num(value, digits) {
    return ui.formatNum(value, digits);
  }

  function renderResult(validLayers, config, result) {
    var wrap = document.getElementById('calc-result');
    // 长波分段表头跟随实际计算波段（result.longwave 为空时回退前端配置值）
    var lwLabelMin = result.longwave ? result.longwave.band_min_nm : config.lw_band_min_nm;
    var lwLabelMax = result.longwave ? result.longwave.band_max_nm : config.lw_band_max_nm;
    var lwBandLabel = num(lwLabelMin, 0) + '–' + num(lwLabelMax, 0) + 'nm';
    var degradedHtml = '';
    if (result.degraded && result.degraded.triggered) {
      var events = (result.degraded.events || []).map(function (ev) {
        return '<li><strong>' + ui.escapeHtml(ev.algorithm) + '</strong>：' +
          ui.escapeHtml(ev.reason) +
          '（' + num(ev.wavelength_min_nm, 0) + '–' + num(ev.wavelength_max_nm, 0) + ' nm）</li>';
      }).join('');
      degradedHtml =
        '<div class="card"><h3>算法降级标注</h3>' +
        '<p>部分波段已使用替代算法计算：</p><ul class="item-list">' + events + '</ul></div>';
    }

    var thermal = result.thermal || {};
    var longwave = result.longwave;
    var par = result.par;
    var spec = result.spectral_summary || {};

    wrap.innerHTML =
      ui.card('计算结果', '') +
      degradedHtml +
      '<div class="card"><h3>热性能</h3>' +
      '  <div class="result-grid">' +
      '    <div class="result-card"><div class="metric">总厚度</div><div class="value">' + num(thermal.total_thickness_um, 4) + ' μm</div></div>' +
      '    <div class="result-card"><div class="metric">密度</div><div class="value">' + num(thermal.density, 1) + ' kg/m³</div></div>' +
      '    <div class="result-card"><div class="metric">比热容</div><div class="value">' + num(thermal.specific_heat, 1) + ' J/(kg·K)</div></div>' +
      '    <div class="result-card"><div class="metric">导热系数</div><div class="value">' + num(thermal.thermal_conductivity, 3) + ' W/(m·K)</div></div>' +
      '  </div>' +
      '</div>' +
      (longwave ? '<div class="card"><h3>长波性能（' + num(longwave.band_min_nm, 0) + '–' + num(longwave.band_max_nm, 0) + ' nm，黑体 ' + num(longwave.blackbody_temp_k, 0) + ' K）</h3>' +
        '  <div class="result-grid">' +
        '    <div class="result-card"><div class="metric">发射率 ε</div><div class="value">' + num(longwave.emissivity, 3) + '</div></div>' +
        '    <div class="result-card"><div class="metric">吸收率 α</div><div class="value">' + num(longwave.absorptivity, 3) + '</div></div>' +
        '  </div></div>' : '') +
      (par ? '<div class="card"><h3>PAR（光合有效辐射，McCree RQE 加权）</h3>' +
        '  <div class="result-grid">' +
        '    <div class="result-card"><div class="metric">平均透过率 T_PAR</div><div class="value">' + num(par.t_par, 3) + '</div></div>' +
        '    <div class="result-card"><div class="metric">加权透过率 T_PAR_w</div><div class="value">' + num(par.t_par_w, 3) + '</div></div>' +
        '  </div></div>' : '') +
      '<div class="card"><h3>光谱分段汇总（平均透过率）</h3>' +
      '  <div class="table-wrap"><table class="data-table">' +
      '    <thead><tr><th>波段</th><th>紫外 300–400nm</th><th>可见 400–700nm</th><th>近红外 700–2500nm</th><th>长波 ' + lwBandLabel + '</th></tr></thead>' +
      '    <tbody><tr><td>平均透过率</td>' +
      '    <td>' + num(spec.uv_mean_t, 3) + '</td><td>' + num(spec.visible_mean_t, 3) + '</td>' +
      '    <td>' + num(spec.nir_mean_t, 3) + '</td><td>' + num(spec.longwave_mean_t, 3) + '</td>' +
      '    </tr></tbody></table></div></div>' +
      '<div id="calc-charts"></div>';

    loadResultCharts(validLayers, config, result);
  }

  async function loadResultCharts(validLayers, config, result) {
    var chartBox = document.getElementById('calc-charts');
    if (!chartBox) {
      return;
    }
    var optical = result.optical;
    var lang = App.state.language || 'zh';
    // 长波高亮区段跟随实际计算波段（result.longwave 为后端解析后的配置值），
    // 避免用户修改长波波段后图表高亮仍显示 8~14μm（原硬编码缺陷）
    var lwBand = result.longwave
      ? [result.longwave.band_min_nm, result.longwave.band_max_nm]
      : [8000, 14000];

    // 1) 光谱图：立即渲染交互式 Canvas（悬停显示 T/R/A 数值），下载图仍由后端生成
    var spectrumReady = !!(optical && optical.wavelengths_nm && optical.wavelengths_nm.length >= 2);
    var spectrumBoxId = 'calc-spectrum-box';
    // 2) 结构示意图：保持后端生成图片
    var structureLayers = validLayers.map(function (l) {
      var mat = materialsCache.find(function (m) { return m.id === l.material_id; });
      return { name: mat ? mat.name : l.material_id, thickness_um: toUm(l.thickness, l.unit) };
    });

    var html = '';
    if (spectrumReady) {
      html +=
        '<div class="chart-box"><figure>' +
        '<div class="spectrum-mode-toggle" id="calc-spectrum-mode" role="radiogroup" aria-label="曲线显示模式">' +
        // 顺序：单选在前 → 双选居中 → 三选（全部显示）最后
        '  <label class="mode-option"><input type="radio" name="calc-spectrum-mode" value="t"><span class="mode-label">仅透射率</span></label>' +
        '  <label class="mode-option"><input type="radio" name="calc-spectrum-mode" value="a"><span class="mode-label">仅吸收率</span></label>' +
        '  <label class="mode-option"><input type="radio" name="calc-spectrum-mode" value="r"><span class="mode-label">仅反射率</span></label>' +
        '  <label class="mode-option"><input type="radio" name="calc-spectrum-mode" value="all"><span class="mode-label">透射率+吸收率</span></label>' +
        '  <label class="mode-option"><input type="radio" name="calc-spectrum-mode" value="tr"><span class="mode-label">透射率+反射率</span></label>' +
        '  <label class="mode-option"><input type="radio" name="calc-spectrum-mode" value="ar"><span class="mode-label">吸收率+反射率</span></label>' +
        '  <label class="mode-option"><input type="radio" name="calc-spectrum-mode" value="full" checked><span class="mode-label">全部显示（T+R+A）</span></label>' +
        '</div>' +
        '<div id="' + spectrumBoxId + '"></div>' +
        '<figcaption>光谱曲线图（T/R/A）· 悬停图表区域查看数值' +
        '<span id="calc-spectrum-download"></span></figcaption>' +
        '</figure></div>';
    }
    try {
      var files = await api.post('/api/charts/structure', { layers: structureLayers, language: lang });
      var svg = files.files.find(function (f) { return f.format === 'svg'; });
      var png = files.files.find(function (f) { return f.format === 'png'; });
      if (svg) {
        html +=
          '<div class="chart-box"><figure><img class="chart-img" src="' + App.ui.cacheBust(svg.url) + '" alt="结构示意图">' +
          '<figcaption>结构示意图' +
          (png ? '　<a class="btn small secondary" href="' + App.ui.cacheBust(png.url) + '" download>下载 PNG</a>' : '') +
          '</figcaption></figure></div>';
      }
    } catch (err) {
      html += '<div class="chart-box"><p class="empty-tip">结构示意图 生成失败</p></div>';
    }
    chartBox.innerHTML = html;

    // 渲染交互式光谱图并异步附加 PNG 下载链接
    if (spectrumReady) {
      var spectrumChart = App.spectrum.create(document.getElementById(spectrumBoxId), {
        wavelengths_nm: optical.wavelengths_nm,
        transmittance: optical.transmittance,
        reflectance: optical.reflectance,
        absorptance: optical.absorptance,
        lang: lang,
        log_x: config.grid_type === 'log',
        par_band: [400, 700],
        lw_band: lwBand,
        par_mean_t: result.par ? result.par.t_par : null,
        emissivity: result.longwave ? result.longwave.emissivity : null,
      });
      // 曲线显示模式切换：单选按钮 → chart.setMode，实时重绘
      var modeToggle = document.getElementById('calc-spectrum-mode');
      if (modeToggle && spectrumChart && spectrumChart.setMode) {
        // 切换新模式
        modeToggle.addEventListener('change', function (evt) {
          if (evt.target && evt.target.name === 'calc-spectrum-mode') {
            spectrumChart.setMode(evt.target.value);
          }
        });
        // 再次点击当前已选中的模式按钮 → 取消该模式，回到全部显示
        modeToggle.addEventListener('click', function (evt) {
          if (evt.target && evt.target.name === 'calc-spectrum-mode' && spectrumChart.getMode &&
              evt.target.value === spectrumChart.getMode()) {
            var fullRadio = modeToggle.querySelector('input[name="calc-spectrum-mode"][value="full"]');
            if (fullRadio) {
              fullRadio.checked = true;
            }
            spectrumChart.setMode('full');
          }
        });
      }
      try {
        var specFiles = await api.post('/api/charts/spectrum', {
          wavelengths_nm: optical.wavelengths_nm,
          transmittance: optical.transmittance,
          reflectance: optical.reflectance,
          absorptance: optical.absorptance,
          language: lang,
          log_x: config.grid_type === 'log',
          par_band: [400, 700],
          lw_band: lwBand,
          par_mean_t: result.par ? result.par.t_par : null,
          emissivity: result.longwave ? result.longwave.emissivity : null,
        });
        var specPng = specFiles.files.find(function (f) { return f.format === 'png'; });
        var downloadSlot = document.getElementById('calc-spectrum-download');
        if (specPng && downloadSlot) {
          downloadSlot.innerHTML = '　<a class="btn small secondary" href="' + App.ui.cacheBust(specPng.url) + '" download>下载 PNG</a>';
        }
      } catch (err) {
        // 下载文件生成失败不影响交互图展示
      }
    }
  }

  function toUm(thickness, unit) {
    var factor = { nm: 0.001, 'μm': 1, mm: 1000, cm: 10000, m: 1000000 };
    return thickness * (factor[unit] || 1);
  }

  App.ui.registerTab('calculation', { render: render });
})();
