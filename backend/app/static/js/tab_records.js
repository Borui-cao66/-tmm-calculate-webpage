/* Tab4 历史记录与对比（M8/T8.7）：保存当前计算、记录列表（详情/重命名/删除）、
   两两对比（差异表+图）、多记录汇总对比（矩阵+排序+图）。 */
window.App = window.App || {};

(function () {
  'use strict';

  var ui = App.ui;
  var api = App.api;

  var container = null;
  var recordsCache = [];

  var METRIC_LABELS_ZH = {
    total_thickness: '总厚度', density: '密度', specific_heat: '比热容',
    thermal_conductivity: '导热系数', emissivity_short: '发射率',
    absorptivity_short: '吸收率', par_t: 'PAR 透过率', par_t_w: 'PAR 加权透过率',
    uv_t: '紫外平均透过', visible_t: '可见平均透过', nir_t: '近红外平均透过',
    lw_t: '长波平均透过',
  };

  function render(c) {
    container = c;
    container.innerHTML =
      '<div class="card"><h3>历史记录</h3>' +
      '  <div class="form-row">' +
      '    <button type="button" class="btn" id="rec-save-current">保存当前计算</button>' +
      '    <input type="search" id="rec-search" placeholder="按名称检索…" style="min-width:200px">' +
      '    <button type="button" class="btn secondary" id="rec-search-btn">检索</button>' +
      '  </div>' +
      '  <div id="rec-list"></div>' +
      '  <div class="form-row" style="margin-top:12px">' +
      '    <button type="button" class="btn" id="rec-pair">两两对比（勾选 2 条）</button>' +
      '    <button type="button" class="btn" id="rec-multi">汇总对比（勾选 ≥2 条）</button>' +
      '    <label class="checkbox-label" style="margin-left:8px"><input type="checkbox" id="rec-select-all"> 全选</label>' +
      '  </div>' +
      '</div>' +
      '<div id="rec-compare"></div>' +
      '<div id="rec-detail-modal"></div>';

    document.getElementById('rec-save-current').addEventListener('click', saveCurrent);
    document.getElementById('rec-search-btn').addEventListener('click', loadList);
    document.getElementById('rec-search').addEventListener('keydown', function (e) {
      if (e.key === 'Enter') {
        loadList();
      }
    });
    document.getElementById('rec-pair').addEventListener('click', function () {
      comparePair();
    });
    document.getElementById('rec-multi').addEventListener('click', function () {
      compareMulti();
    });
    document.getElementById('rec-select-all').addEventListener('change', function () {
      document.querySelectorAll('.rec-check').forEach(function (cb) {
        cb.checked = this.checked;
      }, this);
    });
    loadList();
  }

  async function loadList() {
    var keyword = document.getElementById('rec-search').value.trim();
    var path = keyword ? '/api/records?keyword=' + encodeURIComponent(keyword) : '/api/records';
    try {
      recordsCache = await ui.run(function () { return api.get(path); });
      renderList(recordsCache);
    } catch (err) {
      // run 已提示
    }
  }

  function renderList(records) {
    var box = document.getElementById('rec-list');
    if (!records.length) {
      box.innerHTML = '<p class="empty-tip">暂无历史记录，可先在「性能计算」页计算后点击"保存当前计算"。</p>';
      return;
    }
    box.innerHTML =
      '<div class="table-wrap"><table class="data-table">' +
      '<thead><tr><th style="width:36px"></th><th>名称</th><th>创建时间</th><th>最佳匹配</th><th>操作</th></tr></thead>' +
      '<tbody>' + records.map(function (r) {
        var best = r.best_match
          ? ui.escapeHtml(r.best_match.crop) + '（' + ui.formatNum(r.best_match.score, 1) + '）'
          : '—';
        return (
          '<tr>' +
          '<td><input type="checkbox" class="rec-check" value="' + r.id + '"></td>' +
          '<td><strong>' + ui.escapeHtml(r.name) + '</strong></td>' +
          '<td>' + ui.escapeHtml(String(r.created_at).replace('T', ' ').slice(0, 16)) + '</td>' +
          '<td>' + best + '</td>' +
          '<td style="white-space:nowrap">' +
          '  <button class="btn small secondary" data-act="detail" data-id="' + r.id + '">详情</button> ' +
          '  <button class="btn small secondary" data-act="rename" data-id="' + r.id + '">重命名</button> ' +
          '  <button class="btn small danger" data-act="del" data-id="' + r.id + '">删除</button>' +
          '</td></tr>'
        );
      }).join('') + '</tbody></table></div>';

    box.querySelectorAll('button[data-act]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var rec = recordsCache.find(function (r) { return r.id === btn.dataset.id; });
        if (btn.dataset.act === 'detail') {
          showDetail(rec.id);
        } else if (btn.dataset.act === 'rename') {
          renameRecord(rec);
        } else {
          deleteRecord(rec);
        }
      });
    });
  }

  function selectedIds() {
    return Array.prototype.filter.call(
      document.querySelectorAll('.rec-check:checked'),
      function (cb) { return cb.checked; }
    ).map(function (cb) { return cb.value; });
  }

  // ---- 保存当前计算 ----

  async function saveCurrent() {
    var calc = App.state && App.state.currentCalc;
    if (!calc) {
      ui.toast('暂无当前计算结果，请先在「性能计算」页计算', 'error');
      return;
    }
    var name = window.prompt('请输入案例名称：', '案例 ' + new Date().toLocaleDateString('zh-CN'));
    if (name === null || !name.trim()) {
      return;
    }
    var payload = {
      name: name.trim(),
      layers: calc.layers,
      config: calc.config,
      thermal: calc.result.thermal,
      longwave: calc.result.longwave,
      par: calc.result.par,
      spectral_summary: calc.result.spectral_summary,
      degraded: calc.result.degraded,
      match_scores: App.state.matchResult ? buildMatchScores(App.state.matchResult) : {},
      ai_analysis: App.state.aiEntries || [],
      charts: [],
    };
    try {
      await ui.run(function () { return api.post('/api/records', payload); });
      ui.toast('案例已保存', 'success');
      loadList();
    } catch (err) {
      // run 已提示
    }
  }

  function buildMatchScores(matchResult) {
    var results = (matchResult.results || []).map(function (r) {
      return {
        crop_id: r.crop_id,
        name: r.name,
        spectral_score: r.spectral_score,
        temperature_score: r.temperature_score,
        humidity_score: r.humidity_score,
        env_score: r.env_score,
        total_score: r.total_score,
        evaluated: r.evaluated,
      };
    });
    var best = null;
    var sorted = results.filter(function (r) { return r.total_score !== null; })
      .sort(function (a, b) { return b.total_score - a.total_score; });
    if (sorted.length) {
      best = { crop: sorted[0].name, score: sorted[0].total_score };
    }
    return { weights: matchResult.weights, results: results, best: best };
  }

  // ---- 详情 ----

  async function showDetail(id) {
    try {
      var rec = await ui.run(function () { return api.get('/api/records/' + id); });
      renderDetailModal(rec);
    } catch (err) {
      // run 已提示
    }
  }

  function renderDetailModal(rec) {
    var thermal = rec.thermal || {};
    var spec = rec.spectral_summary || {};
    var layerRows = (rec.layers || []).map(function (l) {
      return '<tr><td>' + ui.escapeHtml(l.material_name) + '</td><td>' +
        l.thickness + ' ' + ui.escapeHtml(l.unit) + '</td></tr>';
    }).join('');
    var html =
      '<div class="modal-mask" id="rec-detail">' +
      '<div class="modal">' +
      '<h3>' + ui.escapeHtml(rec.name) + '</h3>' +
      '<h4>层结构</h4>' +
      '<div class="table-wrap"><table class="data-table"><thead><tr><th>材料</th><th>厚度</th></tr></thead>' +
      '<tbody>' + layerRows + '</tbody></table></div>' +
      '<h4>热性能</h4>' +
      '<p>总厚度 ' + ui.formatNum(thermal.total_thickness_um, 4) + ' μm　密度 ' +
      ui.formatNum(thermal.density, 1) + ' kg/m³　比热容 ' +
      ui.formatNum(thermal.specific_heat, 1) + ' J/(kg·K)　导热系数 ' +
      ui.formatNum(thermal.thermal_conductivity, 3) + ' W/(m·K)</p>' +
      (rec.longwave ? '<h4>长波性能</h4><p>发射率 ε = ' + ui.formatNum(rec.longwave.emissivity, 3) +
        '　吸收率 α = ' + ui.formatNum(rec.longwave.absorptivity, 3) + '</p>' : '') +
      (rec.par ? '<h4>PAR</h4><p>T_PAR = ' + ui.formatNum(rec.par.t_par, 3) +
        '　T_PAR_w = ' + ui.formatNum(rec.par.t_par_w, 3) + '</p>' : '') +
      '<h4>光谱分段汇总（平均透过率）</h4>' +
      '<p>紫外 ' + ui.formatNum(spec.uv_mean_t, 3) + '　可见 ' + ui.formatNum(spec.visible_mean_t, 3) +
      '　近红外 ' + ui.formatNum(spec.nir_mean_t, 3) + '　长波 ' + ui.formatNum(spec.longwave_mean_t, 3) + '</p>' +
      (rec.degraded && rec.degraded.triggered
        ? '<h4>降级标注</h4><p>' + (rec.degraded.events || []).map(function (e) {
          return ui.escapeHtml(e.algorithm) + '：' + ui.escapeHtml(e.reason);
        }).join('；') + '</p>'
        : '') +
      '<div class="form-row" style="justify-content:flex-end">' +
      '  <button type="button" class="btn secondary" data-close>关闭</button></div>' +
      '</div></div>';
    container.insertAdjacentHTML('beforeend', html);
    var node = document.getElementById('rec-detail');
    node.addEventListener('click', function (e) {
      if (e.target.id === 'rec-detail' || e.target.hasAttribute('data-close')) {
        node.remove();
      }
    });
  }

  // ---- 重命名 / 删除 ----

  async function renameRecord(rec) {
    var name = window.prompt('请输入新名称：', rec.name);
    if (name === null || !name.trim()) {
      return;
    }
    try {
      await ui.run(function () {
        return api.put('/api/records/' + rec.id, { name: name.trim() });
      });
      ui.toast('已重命名', 'success');
      loadList();
    } catch (err) {
      // run 已提示
    }
  }

  async function deleteRecord(rec) {
    if (!window.confirm('确认删除案例「' + rec.name + '」？关联图表文件将一并清理。')) {
      return;
    }
    try {
      await ui.run(function () { return api.del('/api/records/' + rec.id); });
      ui.toast('案例已删除', 'success');
      loadList();
    } catch (err) {
      // run 已提示
    }
  }

  // ---- 对比 ----

  async function comparePair() {
    var ids = selectedIds();
    if (ids.length !== 2) {
      ui.toast('两两对比需要恰好勾选 2 条记录', 'error');
      return;
    }
    var lang = (App.state && App.state.language) || 'zh';
    try {
      var data = await ui.run(function () {
        return api.post('/api/records/compare/pair?language=' + lang, ids);
      });
      renderPairResult(data);
    } catch (err) {
      // run 已提示
    }
  }

  // TRA 光谱对比：独立区块（图表较复杂，单独大图展示，与方案性能对比分开）
  function traChartHtml(data) {
    var files = data.tra_charts || [];
    var svg = null;
    var png = null;
    for (var i = 0; i < files.length; i += 1) {
      if (files[i].format === 'svg') {
        svg = files[i];
      } else if (files[i].format === 'png') {
        png = files[i];
      }
    }
    if (!svg) {
      return '';
    }
    return (
      '<div class="card" style="margin-top:12px"><h3>TRA 光谱对比</h3>' +
      '<div class="chart-box chart-box-wide"><figure>' +
      '<img class="chart-img" src="' + App.ui.cacheBust(svg.url) + '" alt="TRA 光谱对比">' +
      '<figcaption>TRA 光谱对比（透射率 / 吸收率 / 反射率 / 吸收+透射 / 反射+透射 / 透射+反射 / 反射+透射+吸收）' +
      (png ? '　<a class="btn small secondary" href="' + App.ui.cacheBust(png.url) + '" download>下载 PNG</a>' : '') +
      '</figcaption></figure></div></div>'
    );
  }

  function renderPairResult(data) {
    var box = document.getElementById('rec-compare');
    var rows = (data.rows || []).map(function (row) {
      var diffText = row.diff === null || row.diff === undefined
        ? '—'
        : ui.formatNum(row.diff, 3) + (row.diff_pct === null || row.diff_pct === undefined ? '' : '（' + ui.formatNum(row.diff_pct, 1) + '%）');
      return '<tr><td>' + ui.escapeHtml(row.label) + '</td>' +
        '<td>' + ui.formatNum(row.value1, 3) + '</td>' +
        '<td>' + ui.formatNum(row.value2, 3) + '</td>' +
        '<td>' + diffText + '</td></tr>';
    }).join('');
    var chartHtml = (data.charts && data.charts.length)
      ? '<div class="chart-box"><figure><img class="chart-img" src="' + App.ui.cacheBust(data.charts[0].url) + '" alt="对比图">' +
        '<figcaption>性能对比图</figcaption></figure></div>'
      : '';
    box.innerHTML =
      '<div class="card"><h3>两两对比：' + ui.escapeHtml(data.record1.name) + ' vs ' + ui.escapeHtml(data.record2.name) + '</h3>' +
      '<div class="table-wrap"><table class="data-table">' +
      '<thead><tr><th>指标</th><th>' + ui.escapeHtml(data.record1.name) + '</th>' +
      '<th>' + ui.escapeHtml(data.record2.name) + '</th><th>差异（值/百分比）</th></tr></thead>' +
      '<tbody>' + rows + '</tbody></table></div>' + chartHtml + '</div>' +
      traChartHtml(data);
    box.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  async function compareMulti() {
    var ids = selectedIds();
    if (ids.length < 2) {
      ui.toast('汇总对比需要至少勾选 2 条记录', 'error');
      return;
    }
    var lang = (App.state && App.state.language) || 'zh';
    try {
      var data = await ui.run(function () {
        return api.post('/api/records/compare/multi?language=' + lang, ids);
      });
      renderMultiResult(data);
    } catch (err) {
      // run 已提示
    }
  }

  function renderMultiResult(data) {
    var box = document.getElementById('rec-compare');
    var metrics = Object.keys(METRIC_LABELS_ZH);
    var head = '<th>记录</th>' + metrics.map(function (key) {
      return '<th>' + METRIC_LABELS_ZH[key] + '</th>';
    }).join('') + '<th>最佳匹配</th>';
    var rows = (data.records || []).map(function (r) {
      var cells = metrics.map(function (key) {
        return '<td>' + ui.formatNum(r.summary[key], 3) + '</td>';
      }).join('');
      var best = r.best_match
        ? ui.escapeHtml(r.best_match.crop) + '（' + ui.formatNum(r.best_match.score, 1) + '）'
        : '—';
      return '<tr><td><strong>' + ui.escapeHtml(r.name) + '</strong></td>' + cells + '<td>' + best + '</td></tr>';
    }).join('');
    var chartHtml = (data.charts && data.charts.length)
      ? '<div class="chart-box"><figure><img class="chart-img" src="' + App.ui.cacheBust(data.charts[0].url) + '" alt="汇总对比图">' +
        '<figcaption>汇总对比图</figcaption></figure></div>'
      : '';
    box.innerHTML =
      '<div class="card"><h3>汇总对比（' + data.records.length + ' 条记录）</h3>' +
      '<div class="table-wrap"><table class="data-table"><thead><tr>' + head + '</tr></thead>' +
      '<tbody>' + rows + '</tbody></table></div>' + chartHtml + '</div>' +
      traChartHtml(data);
    box.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  App.ui.registerTab('records', { render: render });
})();
