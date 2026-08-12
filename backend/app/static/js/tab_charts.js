/* Tab3 科研图表（M8/T8.6）：4 类图表生成、SVG 预览 + PNG 下载、中英切换。
   数据源：光谱/结构→当前计算结果；对比→勾选历史记录；匹配→最近匹配结果。 */
window.App = window.App || {};

(function () {
  'use strict';

  var ui = App.ui;
  var api = App.api;

  var container = null;
  var recordsCache = [];
  var materialsCache = [];

  // 与后端 record_service.METRIC_KEYS 一致（同时是图表 i18n 键）
  var METRIC_KEYS = [
    'total_thickness', 'density', 'specific_heat', 'thermal_conductivity',
    'emissivity_short', 'absorptivity_short', 'par_t', 'par_t_w',
    'uv_t', 'visible_t', 'nir_t', 'lw_t',
  ];
  var METRIC_LABELS_ZH = {
    total_thickness: '总厚度', density: '密度', specific_heat: '比热容',
    thermal_conductivity: '导热系数', emissivity_short: '发射率',
    absorptivity_short: '吸收率', par_t: 'PAR 透过率', par_t_w: 'PAR 加权透过率',
    uv_t: '紫外平均透过', visible_t: '可见平均透过', nir_t: '近红外平均透过',
    lw_t: '长波平均透过',
  };
  var METRIC_LABELS_EN = {
    total_thickness: 'Thickness', density: 'Density', specific_heat: 'Specific Heat',
    thermal_conductivity: 'Conductivity', emissivity_short: 'Emissivity',
    absorptivity_short: 'Absorptivity', par_t: 'PAR T', par_t_w: 'PAR W T',
    uv_t: 'UV T', visible_t: 'Vis T', nir_t: 'NIR T', lw_t: 'LW T',
  };

  function render(c) {
    container = c;
    container.innerHTML =
      ui.card('生成科研图表', '选择图表类型与数据源，生成后可在页面预览 SVG 并下载 PNG。') +
      '<div class="card">' +
      '  <div class="form-row">' +
      '    <div class="form-group"><label>图表类型</label><select id="chart-type">' +
      '      <option value="spectrum">光谱曲线图（T/R/A）</option>' +
      '      <option value="comparison">性能对比图（历史记录）</option>' +
      '      <option value="match">作物匹配图</option>' +
      '      <option value="structure">结构示意图</option>' +
      '    </select></div>' +
      '    <div class="form-group"><label>标注语言</label><select id="chart-lang">' +
      '      <option value="zh">中文</option><option value="en">English</option>' +
      '    </select></div>' +
      '    <div class="form-group"><label>　</label><button type="button" class="btn" id="chart-go">生成图表</button></div>' +
      '  </div>' +
      '  <div id="chart-datasource"></div>' +
      '</div>' +
      '<div id="chart-output"></div>';

    document.getElementById('chart-type').addEventListener('change', renderDataSource);
    document.getElementById('chart-lang').addEventListener('change', renderDataSource);
    document.getElementById('chart-go').addEventListener('click', generate);
    renderDataSource();
  }

  function renderDataSource() {
    var type = document.getElementById('chart-type').value;
    var box = document.getElementById('chart-datasource');
    if (type === 'comparison') {
      box.innerHTML =
        '<h4>选择至少 2 条历史记录参与对比</h4><div id="chart-records-list"><p class="empty-tip">加载中…</p></div>';
      loadRecords();
    } else if (type === 'spectrum' || type === 'structure') {
      var hasCalc = !!(App.state && App.state.currentCalc);
      box.innerHTML =
        '<p class="section-tip">' + (hasCalc
          ? '数据源：当前计算结果（Tab2 最近一次计算）。'
          : '数据源：当前计算结果（暂未计算，请先在「性能计算」页计算）。') + '</p>';
    } else if (type === 'match') {
      var hasMatch = !!(App.state && App.state.matchResult);
      box.innerHTML =
        '<p class="section-tip">' + (hasMatch
          ? '数据源：最近一次作物匹配结果（Tab5）。'
          : '数据源：最近一次作物匹配结果（暂未匹配，请先在「作物匹配」页执行匹配）。') + '</p>';
    }
  }

  async function loadRecords() {
    var box = document.getElementById('chart-records-list');
    try {
      recordsCache = await ui.run(function () { return api.get('/api/records'); }, { toast: false });
      if (!recordsCache.length) {
        box.innerHTML = '<p class="empty-tip">暂无历史记录，请先在「性能计算」页计算并保存。</p>';
        return;
      }
      box.innerHTML =
        '<div class="table-wrap"><table class="data-table">' +
        '<thead><tr><th style="width:36px"></th><th>名称</th><th>创建时间</th></tr></thead>' +
        '<tbody>' + recordsCache.map(function (r) {
          return '<tr>' +
            '<td><input type="checkbox" class="chart-rec-check" value="' + r.id + '"></td>' +
            '<td>' + ui.escapeHtml(r.name) + '</td>' +
            '<td>' + ui.escapeHtml(String(r.created_at).replace('T', ' ').slice(0, 16)) + '</td>' +
            '</tr>';
        }).join('') + '</tbody></table></div>';
    } catch (err) {
      box.innerHTML = '<p class="empty-tip">历史记录加载失败</p>';
    }
  }

  function currentLang() {
    return document.getElementById('chart-lang').value;
  }

  function metricLabel(key, lang) {
    var table = lang === 'en' ? METRIC_LABELS_EN : METRIC_LABELS_ZH;
    return table[key] || key;
  }

  async function generate() {
    var type = document.getElementById('chart-type').value;
    var lang = currentLang();
    var output = document.getElementById('chart-output');
    try {
      var files;
      if (type === 'spectrum') {
        files = await generateSpectrum(lang);
      } else if (type === 'comparison') {
        files = await generateComparison(lang);
      } else if (type === 'match') {
        files = await generateMatch(lang);
      } else {
        files = await generateStructure(lang);
      }
      renderOutput(files, type, lang);
    } catch (err) {
      output.innerHTML = '<div class="card"><p class="empty-tip">' + ui.escapeHtml(err.message) + '</p></div>';
    }
  }

  function requireState(name) {
    if (!(App.state && App.state[name])) {
      throw new Error('缺少数据源：请先在「性能计算」页计算（' + name + '）');
    }
  }

  async function generateSpectrum(lang) {
    requireState('currentCalc');
    var calc = App.state.currentCalc;
    var optical = calc.result.optical;
    // 长波高亮区段跟随实际计算波段（避免用户改波段后图仍显示 8~14μm）
    var lwBand = calc.result.longwave
      ? [calc.result.longwave.band_min_nm, calc.result.longwave.band_max_nm]
      : [8000, 14000];
    return api.post('/api/charts/spectrum', {
      wavelengths_nm: optical.wavelengths_nm,
      transmittance: optical.transmittance,
      reflectance: optical.reflectance,
      absorptance: optical.absorptance,
      language: lang,
      log_x: calc.config.grid_type === 'log',
      par_band: [400, 700],
      lw_band: lwBand,
      par_mean_t: calc.result.par ? calc.result.par.t_par : null,
      emissivity: calc.result.longwave ? calc.result.longwave.emissivity : null,
    });
  }

  async function generateComparison(lang) {
    var checked = Array.prototype.filter.call(
      document.querySelectorAll('.chart-rec-check:checked'),
      function (cb) { return cb.checked; }
    ).map(function (cb) { return cb.value; });
    if (checked.length < 2) {
      throw new Error('请至少勾选 2 条历史记录');
    }
    var selected = recordsCache.filter(function (r) { return checked.indexOf(r.id) !== -1; });
    var schemeNames = selected.map(function (r) { return r.name; });
    var metrics = {};
    METRIC_KEYS.forEach(function (key) {
      var values = [];
      var complete = true;
      selected.forEach(function (r) {
        var v = r.summary[key];
        if (v === null || v === undefined) {
          complete = false;
        } else {
          values.push(v);
        }
      });
      if (complete) {
        metrics[key] = values;
      }
    });
    if (!Object.keys(metrics).length) {
      throw new Error('所选记录缺少公共指标，无法生成对比图');
    }
    return api.post('/api/charts/comparison', {
      scheme_names: schemeNames,
      metrics: metrics,
      language: lang,
    });
  }

  async function generateMatch(lang) {
    requireState('matchResult');
    var match = App.state.matchResult;
    var results = match.results || [];
    if (!results.length) {
      throw new Error('匹配结果为空');
    }
    return api.post('/api/charts/match', {
      crops: results.map(function (r) { return r.name; }),
      spectrum_scores: results.map(function (r) {
        return r.spectral_score === null || r.spectral_score === undefined ? 0 : r.spectral_score / 100;
      }),
      temperature_scores: results.map(function (r) {
        return r.temperature_score === null || r.temperature_score === undefined ? 0 : r.temperature_score / 100;
      }),
      humidity_scores: results.map(function (r) {
        return r.humidity_score === null || r.humidity_score === undefined ? 0 : r.humidity_score / 100;
      }),
      overall_scores: results.map(function (r) {
        return r.total_score === null || r.total_score === undefined ? null : r.total_score / 100;
      }),
      language: lang,
    });
  }

  async function generateStructure(lang) {
    requireState('currentCalc');
    var calc = App.state.currentCalc;
    // 材料名解析：与 Tab2 结构图一致，显示真实材料名而非占位「层」
    if (!materialsCache.length) {
      try {
        materialsCache = await ui.run(function () { return api.get('/api/materials'); }, { toast: false });
      } catch (err) {
        materialsCache = [];
      }
    }
    var layers = calc.layers.map(function (l) {
      var mat = materialsCache.find(function (m) { return m.id === l.material_id; });
      return { name: mat ? mat.name : l.material_id, thickness_um: toUm(l.thickness, l.unit) };
    });
    return api.post('/api/charts/structure', { layers: layers, language: lang });
  }

  function toUm(thickness, unit) {
    var factor = { nm: 0.001, 'μm': 1, mm: 1000, cm: 10000, m: 1000000 };
    return thickness * (factor[unit] || 1);
  }

  function renderOutput(files, type, lang) {
    var box = document.getElementById('chart-output');
    var svg = files.files.find(function (f) { return f.format === 'svg'; });
    var png = files.files.find(function (f) { return f.format === 'png'; });
    var titleMap = {
      spectrum: lang === 'en' ? 'Spectral Curves' : '光谱曲线图',
      comparison: lang === 'en' ? 'Comparison Chart' : '性能对比图',
      match: lang === 'en' ? 'Crop Matching Chart' : '作物匹配图',
      structure: lang === 'en' ? 'Structure Diagram' : '结构示意图',
    };
    if (!svg) {
      box.innerHTML = '<div class="card"><p class="empty-tip">图表生成失败（无 SVG 输出）</p></div>';
      return;
    }

    // 光谱图：预览改用交互式 Canvas（悬停显示 T/A 数值 + 显示模式切换），下载仍用后端 SVG/PNG
    if (type === 'spectrum' && App.state && App.state.currentCalc) {
      var calc = App.state.currentCalc;
      var optical = calc.result.optical;
      if (optical && optical.wavelengths_nm && optical.wavelengths_nm.length >= 2) {
        var spectrumBoxId = 'chart-spectrum-box';
        var isEn = lang === 'en';
        var modeLabels = {
          full: isEn ? 'Show All (T+R+A)' : '全部显示（T+R+A）',
          all: isEn ? 'Transmittance + Absorptance' : '透射率+吸收率',
          t: isEn ? 'Transmittance only' : '仅透射率',
          a: isEn ? 'Absorptance only' : '仅吸收率',
          r: isEn ? 'Reflectance only' : '仅反射率',
          tr: isEn ? 'Transmittance + Reflectance' : '透射率+反射率',
          ar: isEn ? 'Absorptance + Reflectance' : '吸收率+反射率',
        };
        box.innerHTML =
          '<div class="chart-box"><figure>' +
          '<div class="spectrum-mode-toggle" id="chart-spectrum-mode" role="radiogroup" aria-label="' +
          (isEn ? 'Curve display mode' : '曲线显示模式') + '">' +
          // 顺序：单选在前 → 双选居中 → 三选（全部显示）最后
          '  <label class="mode-option"><input type="radio" name="chart-spectrum-mode" value="t"><span class="mode-label">' + modeLabels.t + '</span></label>' +
          '  <label class="mode-option"><input type="radio" name="chart-spectrum-mode" value="a"><span class="mode-label">' + modeLabels.a + '</span></label>' +
          '  <label class="mode-option"><input type="radio" name="chart-spectrum-mode" value="r"><span class="mode-label">' + modeLabels.r + '</span></label>' +
          '  <label class="mode-option"><input type="radio" name="chart-spectrum-mode" value="all"><span class="mode-label">' + modeLabels.all + '</span></label>' +
          '  <label class="mode-option"><input type="radio" name="chart-spectrum-mode" value="tr"><span class="mode-label">' + modeLabels.tr + '</span></label>' +
          '  <label class="mode-option"><input type="radio" name="chart-spectrum-mode" value="ar"><span class="mode-label">' + modeLabels.ar + '</span></label>' +
          '  <label class="mode-option"><input type="radio" name="chart-spectrum-mode" value="full" checked><span class="mode-label">' + modeLabels.full + '</span></label>' +
          '</div>' +
          '<div id="' + spectrumBoxId + '"></div>' +
          '<figcaption>' + titleMap[type] + ' · ' + (isEn ? 'Hover for values' : '悬停图表区域查看数值') +
          '　<a class="btn small secondary" href="' + App.ui.cacheBust(svg.url) + '" download>下载 SVG</a>' +
          (png ? '　<a class="btn small secondary" href="' + App.ui.cacheBust(png.url) + '" download>下载 PNG</a>' : '') +
          '</figcaption></figure></div>';
        var spectrumChart = App.spectrum.create(document.getElementById(spectrumBoxId), {
          wavelengths_nm: optical.wavelengths_nm,
          transmittance: optical.transmittance,
          reflectance: optical.reflectance,
          absorptance: optical.absorptance,
          lang: lang,
          log_x: calc.config.grid_type === 'log',
          par_band: [400, 700],
          lw_band: calc.result.longwave
            ? [calc.result.longwave.band_min_nm, calc.result.longwave.band_max_nm]
            : [8000, 14000],
          par_mean_t: calc.result.par ? calc.result.par.t_par : null,
          emissivity: calc.result.longwave ? calc.result.longwave.emissivity : null,
        });
        // 曲线显示模式切换：单选按钮 → chart.setMode，实时重绘（与 Tab2 行为一致）
        var modeToggle = document.getElementById('chart-spectrum-mode');
        if (modeToggle && spectrumChart && spectrumChart.setMode) {
          // 切换新模式
          modeToggle.addEventListener('change', function (evt) {
            if (evt.target && evt.target.name === 'chart-spectrum-mode') {
              spectrumChart.setMode(evt.target.value);
            }
          });
          // 再次点击当前已选中的模式按钮 → 取消该模式，回到全部显示
          modeToggle.addEventListener('click', function (evt) {
            if (evt.target && evt.target.name === 'chart-spectrum-mode' && spectrumChart.getMode &&
                evt.target.value === spectrumChart.getMode()) {
              var fullRadio = modeToggle.querySelector('input[name="chart-spectrum-mode"][value="full"]');
              if (fullRadio) {
                fullRadio.checked = true;
              }
              spectrumChart.setMode('full');
            }
          });
        }
        return;
      }
    }

    box.innerHTML =
      '<div class="chart-box"><figure>' +
      '<img class="chart-img" src="' + App.ui.cacheBust(svg.url) + '" alt="' + titleMap[type] + '">' +
      '<figcaption>' + titleMap[type] +
      (png ? '　<a class="btn small secondary" href="' + App.ui.cacheBust(png.url) + '" download>下载 PNG</a>' : '') +
      '</figcaption></figure></div>';
  }

  App.ui.registerTab('charts', { render: render });
})();
