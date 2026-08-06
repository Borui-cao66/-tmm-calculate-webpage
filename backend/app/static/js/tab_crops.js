/* Tab5 作物匹配（M8/T8.8）：作物库 CRUD（含需求谱录入）、
   对当前计算执行匹配 → 评分列表 + 匹配图；兜底标注正确显示。 */
window.App = window.App || {};

(function () {
  'use strict';

  var ui = App.ui;
  var api = App.api;

  var container = null;
  var cropsCache = [];
  var recordsCache = [];
  var editingCropId = null;

  function render(c) {
    container = c;
    App.state = App.state || {};
    container.innerHTML =
      ui.card('作物库', '作物需求参数（温度/湿度区间、光照偏好、光合需求谱）。缺省谱使用 McCree RQE 曲线。') +
      '<div class="card">' +
      '  <div class="form-row">' +
      '    <button type="button" class="btn" id="crop-new">＋ 新增作物</button>' +
      '    <input type="search" id="crop-search" placeholder="按名称检索…" style="min-width:200px">' +
      '    <button type="button" class="btn secondary" id="crop-search-btn">检索</button>' +
      '  </div>' +
      '  <div id="crop-list"></div>' +
      '</div>' +
      ui.card('作物匹配', '对当前计算结果执行作物匹配（McCree 需求谱加权余弦 + 温湿度环境适应性，综合评分）。') +
      '<div class="card">' +
      '  <div class="form-row">' +
      '    <label class="checkbox-label"><input type="radio" name="match-src" value="current" checked> 当前计算</label>' +
      '    <label class="checkbox-label"><input type="radio" name="match-src" value="record"> 历史记录</label>' +
      '    <select id="match-record" disabled style="min-width:180px"></select>' +
      '  </div>' +
      '  <div class="form-row">' +
      '    <div class="form-group"><label>夜间环境气温基线 ℃</label><input type="number" step="any" id="match-temp" value="10"></div>' +
      '    <div class="form-group"><label>膜内相对湿度 %（可空）</label><input type="number" step="any" id="match-humid"></div>' +
      '    <div class="form-group"><label>　</label><button type="button" class="btn" id="match-run">执行匹配</button></div>' +
      '  </div>' +
      '</div>' +
      '<div id="match-result"></div>' +
      '<div id="crop-modal"></div>';

    document.getElementById('crop-new').addEventListener('click', function () {
      openCropForm(null);
    });
    document.getElementById('crop-search-btn').addEventListener('click', loadCrops);
    document.getElementById('crop-search').addEventListener('keydown', function (e) {
      if (e.key === 'Enter') {
        loadCrops();
      }
    });
    document.querySelectorAll('input[name="match-src"]').forEach(function (radio) {
      radio.addEventListener('change', function () {
        document.getElementById('match-record').disabled = this.value !== 'record';
        if (this.value === 'record' && !recordsCache.length) {
          loadRecordsForMatch();
        }
      });
    });
    document.getElementById('match-run').addEventListener('click', runMatch);
    loadCrops();
  }

  // ---- 作物库 ----

  async function loadCrops() {
    var keyword = document.getElementById('crop-search').value.trim();
    var path = keyword ? '/api/crops?keyword=' + encodeURIComponent(keyword) : '/api/crops';
    try {
      cropsCache = await ui.run(function () { return api.get(path); });
      renderCrops(cropsCache);
    } catch (err) {
      // run 已提示
    }
  }

  function renderCrops(crops) {
    var box = document.getElementById('crop-list');
    if (!crops.length) {
      box.innerHTML = '<p class="empty-tip">暂无作物，点击"新增作物"添加。</p>';
      return;
    }
    box.innerHTML =
      '<div class="table-wrap"><table class="data-table">' +
      '<thead><tr><th>名称</th><th>温度区间 ℃</th><th>湿度区间 %</th><th>光照偏好</th>' +
      '<th>需求谱点数</th><th>来源</th><th>操作</th></tr></thead>' +
      '<tbody>' + crops.map(function (crop) {
        var temp = crop.opt_temp_min === null ? '—' : crop.opt_temp_min + ' ~ ' + crop.opt_temp_max;
        var humid = crop.humidity_min === null ? '—' : crop.humidity_min + ' ~ ' + crop.humidity_max;
        var source = crop.source ? ui.escapeHtml(crop.source) : '<span style="color:#a05a10">未标注来源</span>';
        return (
          '<tr>' +
          '<td><strong>' + ui.escapeHtml(crop.name) + '</strong></td>' +
          '<td>' + temp + '</td><td>' + humid + '</td>' +
          '<td>' + ui.escapeHtml(crop.light_preference) + '</td>' +
          '<td>' + (crop.spectrum ? crop.spectrum.length : 0) + '</td>' +
          '<td style="font-size:12px;color:#5b6b7a">' + source + '</td>' +
          '<td style="white-space:nowrap">' +
          '  <button class="btn small secondary" data-act="edit" data-id="' + crop.id + '">编辑</button> ' +
          '  <button class="btn small danger" data-act="del" data-id="' + crop.id + '">删除</button>' +
          '</td></tr>'
        );
      }).join('') + '</tbody></table></div>';

    box.querySelectorAll('button[data-act]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var crop = cropsCache.find(function (c) { return c.id === btn.dataset.id; });
        if (btn.dataset.act === 'edit') {
          openCropForm(crop);
        } else {
          deleteCrop(crop);
        }
      });
    });
  }

  function spectrumText(crop) {
    if (!crop || !crop.spectrum || !crop.spectrum.length) {
      return '400,1.0\n550,0.9\n700,0.8';
    }
    return crop.spectrum.map(function (p) {
      return p.wavelength_nm + ',' + p.weight;
    }).join('\n');
  }

  function openCropForm(crop) {
    editingCropId = crop ? crop.id : null;
    var c = crop || {};
    var html =
      '<div class="modal-mask" id="crop-form">' +
      '<div class="modal">' +
      '<h3>' + (crop ? '编辑作物' : '新增作物') + '</h3>' +
      '<div class="form-row">' +
      '  <div class="form-group"><label>名称 *</label><input type="text" id="c-name" value="' + ui.escapeHtml(c.name || '') + '"></div>' +
      '  <div class="form-group"><label>光照偏好</label><select id="c-light">' +
      ['喜光', '强光', '中性', '耐阴'].map(function (opt) {
        return '<option value="' + opt + '"' + (c.light_preference === opt ? ' selected' : '') + '>' + opt + '</option>';
      }).join('') + '</select></div>' +
      '</div>' +
      '<div class="form-row">' +
      '  <div class="form-group"><label>适宜温度下限 ℃</label><input type="number" step="any" id="c-temp-min" value="' + (c.opt_temp_min === null || c.opt_temp_min === undefined ? '' : c.opt_temp_min) + '"></div>' +
      '  <div class="form-group"><label>适宜温度上限 ℃</label><input type="number" step="any" id="c-temp-max" value="' + (c.opt_temp_max === null || c.opt_temp_max === undefined ? '' : c.opt_temp_max) + '"></div>' +
      '  <div class="form-group"><label>适宜湿度下限 %</label><input type="number" step="any" id="c-humid-min" value="' + (c.humidity_min === null || c.humidity_min === undefined ? '' : c.humidity_min) + '"></div>' +
      '  <div class="form-group"><label>适宜湿度上限 %</label><input type="number" step="any" id="c-humid-max" value="' + (c.humidity_max === null || c.humidity_max === undefined ? '' : c.humidity_max) + '"></div>' +
      '</div>' +
      '<div class="form-group" style="margin-bottom:10px"><label>数据来源标注</label><input type="text" id="c-source" value="' + ui.escapeHtml(c.source || '') + '"></div>' +
      '<div class="form-group" style="margin-bottom:10px">' +
      '  <label>光合需求谱（每行：波长nm,相对权重；留空使用 McCree RQE 默认谱）</label>' +
      '  <textarea id="c-spectrum" rows="6" style="width:100%">' + ui.escapeHtml(spectrumText(crop)) + '</textarea>' +
      '</div>' +
      '<div class="form-row" style="justify-content:flex-end">' +
      '  <button type="button" class="btn secondary" id="c-cancel">取消</button>' +
      '  <button type="button" class="btn" id="c-save">保存</button>' +
      '</div></div></div>';
    container.insertAdjacentHTML('beforeend', html);

    document.getElementById('crop-form').addEventListener('click', function (e) {
      if (e.target.id === 'crop-form') {
        closeCropForm();
      }
    });
    document.getElementById('c-cancel').addEventListener('click', closeCropForm);
    document.getElementById('c-save').addEventListener('click', saveCropForm);
  }

  function closeCropForm() {
    var node = document.getElementById('crop-form');
    if (node) {
      node.remove();
    }
    editingCropId = null;
  }

  function parseSpectrum(text) {
    var points = [];
    text.split(/\r?\n/).forEach(function (line) {
      var parts = line.trim().split(/[,;\t]+/).map(function (s) { return s.trim(); });
      if (parts.length < 2) {
        return;
      }
      var wl = Number(parts[0]);
      var weight = Number(parts[1]);
      if (isFinite(wl) && isFinite(weight) && wl > 0 && weight >= 0) {
        points.push({ wavelength_nm: wl, weight: weight });
      }
    });
    return points;
  }

  async function saveCropForm() {
    var name = document.getElementById('c-name').value.trim();
    if (!name) {
      ui.toast('请填写作物名称', 'error');
      return;
    }
    var num = function (id) {
      var raw = document.getElementById(id).value.trim();
      return raw === '' ? null : Number(raw);
    };
    var payload = {
      name: name,
      light_preference: document.getElementById('c-light').value,
      opt_temp_min: num('c-temp-min'),
      opt_temp_max: num('c-temp-max'),
      humidity_min: num('c-humid-min'),
      humidity_max: num('c-humid-max'),
      source: document.getElementById('c-source').value.trim(),
      spectrum: parseSpectrum(document.getElementById('c-spectrum').value),
    };
    try {
      await ui.run(function () {
        return editingCropId
          ? api.put('/api/crops/' + editingCropId, payload)
          : api.post('/api/crops', payload);
      });
      ui.toast(editingCropId ? '作物已更新' : '作物已新增', 'success');
      closeCropForm();
      loadCrops();
    } catch (err) {
      // run 已提示
    }
  }

  async function deleteCrop(crop) {
    if (!window.confirm('确认删除作物「' + crop.name + '」？')) {
      return;
    }
    try {
      await ui.run(function () { return api.del('/api/crops/' + crop.id); });
      ui.toast('作物已删除', 'success');
      loadCrops();
    } catch (err) {
      // run 已提示
    }
  }

  // ---- 匹配 ----

  async function loadRecordsForMatch() {
    try {
      recordsCache = await ui.run(function () { return api.get('/api/records'); }, { toast: false });
      var select = document.getElementById('match-record');
      select.innerHTML = '<option value="">— 选择记录 —</option>' + recordsCache.map(function (r) {
        return '<option value="' + r.id + '">' + ui.escapeHtml(r.name) + '</option>';
      }).join('');
    } catch (err) {
      recordsCache = [];
    }
  }

  function buildMatchBody() {
    var src = document.querySelector('input[name="match-src"]:checked').value;
    var body = {
      ambient_temp_c: Number(document.getElementById('match-temp').value) || 10,
    };
    var humidRaw = document.getElementById('match-humid').value;
    if (humidRaw.trim() !== '') {
      body.ambient_humidity_pct = Number(humidRaw);
    }
    if (src === 'record') {
      var rid = document.getElementById('match-record').value;
      if (!rid) {
        throw new Error('请选择一条历史记录');
      }
      body.record_id = rid;
    } else {
      var calc = App.state && App.state.currentCalc;
      if (!calc) {
        throw new Error('暂无当前计算结果，请先在「性能计算」页计算');
      }
      body.layers = calc.layers;
      body.config = calc.config;
    }
    return body;
  }

  async function runMatch() {
    var body;
    try {
      body = buildMatchBody();
    } catch (err) {
      ui.toast(err.message, 'error');
      return;
    }
    try {
      var match = await ui.run(function () { return api.post('/api/match', body); });
      App.state.matchResult = match;
      renderMatchResult(match);
      loadMatchChart(match);
      ui.toast('匹配完成', 'success');
    } catch (err) {
      // run 已提示
    }
  }

  function renderMatchResult(match) {
    var box = document.getElementById('match-result');
    var weights = match.weights || {};
    var results = match.results || [];
    if (!results.length) {
      box.innerHTML = '<div class="card"><p class="empty-tip">没有可评估的作物（数据不足）。</p></div>';
      return;
    }
    var rows = results.map(function (r, index) {
      var evaluated = (r.evaluated || []).join('、');
      var notes = [];
      if (r.spectral_score === null) {
        notes.push('光谱数据不足');
      }
      if (r.temperature_score === null) {
        notes.push('温度数据不足');
      }
      if (r.humidity_score === null) {
        notes.push('湿度数据不足');
      }
      var noteHtml = notes.length
        ? '<span class="badge warn">' + notes.join('；') + '</span>'
        : '';
      return (
        '<tr>' +
        '<td>' + (index + 1) + '</td>' +
        '<td><strong>' + ui.escapeHtml(r.name) + '</strong></td>' +
        '<td>' + ui.formatNum(r.spectral_score, 1) + '</td>' +
        '<td>' + ui.formatNum(r.temperature_score, 1) + '</td>' +
        '<td>' + ui.formatNum(r.humidity_score, 1) + '</td>' +
        '<td>' + ui.formatNum(r.env_score, 1) + '</td>' +
        '<td><strong>' + ui.formatNum(r.total_score, 1) + '</strong></td>' +
        '<td>' + ui.escapeHtml(evaluated) + ' ' + noteHtml + '</td>' +
        '</tr>'
      );
    }).join('');
    box.innerHTML =
      '<div class="card"><h3>匹配评分（光谱权重 ' + ui.formatNum(weights.spectral, 2) +
      ' / 环境权重 ' + ui.formatNum(weights.env, 2) + '）</h3>' +
      '<div class="table-wrap"><table class="data-table">' +
      '<thead><tr><th>排名</th><th>作物</th><th>光谱</th><th>温度</th><th>湿度</th>' +
      '<th>环境</th><th>综合</th><th>评估说明</th></tr></thead>' +
      '<tbody>' + rows + '</tbody></table></div>' +
      '<p class="section-tip">注：湿度适应性为简化模型（作物湿度区间适配 + 基线分），仅供科研参考。</p>' +
      '</div>';
    box.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  async function loadMatchChart(match) {
    var lang = App.state.language || 'zh';
    var results = match.results || [];
    if (!results.length) {
      return;
    }
    try {
      var files = await api.post('/api/charts/match', {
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
      var svg = files.files.find(function (f) { return f.format === 'svg'; });
      var png = files.files.find(function (f) { return f.format === 'png'; });
      var box = document.getElementById('match-result');
      if (svg) {
        box.insertAdjacentHTML('beforeend',
          '<div class="chart-box"><figure><img class="chart-img" src="' + App.ui.cacheBust(svg.url) + '" alt="作物匹配图">' +
          '<figcaption>作物匹配图' +
          (png ? '　<a class="btn small secondary" href="' + App.ui.cacheBust(png.url) + '" download>下载 PNG</a>' : '') +
          '</figcaption></figure></div>');
      }
    } catch (err) {
      ui.toast('匹配图生成失败', 'error');
    }
  }

  App.ui.registerTab('crops', { render: render });
})();
