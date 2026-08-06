/* Tab7 报告导出（M8/T8.10）：来源（当前计算/历史案例）× 语言（中/英）× 格式（PDF/Word）。
   当前计算来源：先自动保存为记录再生成（报告基于已保存记录，M7 契约）。 */
window.App = window.App || {};

(function () {
  'use strict';

  var ui = App.ui;
  var api = App.api;

  var container = null;
  var recordsCache = [];
  var lastReport = null;

  function render(c) {
    container = c;
    container.innerHTML =
      ui.card('深度报告导出', '选择来源、语言与格式，生成包含七部分内容的科研报告（封面/方案/结果/图表/匹配/AI/来源）。') +
      '<div class="card">' +
      '  <div class="form-row">' +
      '    <div class="form-group"><label>数据来源</label>' +
      '      <select id="rep-source">' +
      '        <option value="current">当前计算（自动保存为记录）</option>' +
      '        <option value="record">历史案例</option>' +
      '      </select></div>' +
      '    <div class="form-group"><label>历史案例</label><select id="rep-record" disabled></select></div>' +
      '  </div>' +
      '  <div class="form-row">' +
      '    <div class="form-group"><label>语言</label><select id="rep-lang">' +
      '      <option value="zh">中文</option><option value="en">English</option>' +
      '    </select></div>' +
      '    <div class="form-group"><label>格式</label><select id="rep-format">' +
      '      <option value="pdf">PDF</option><option value="docx">Word（.docx）</option>' +
      '    </select></div>' +
      '    <div class="form-group"><label>　</label><button type="button" class="btn" id="rep-go">生成并下载</button></div>' +
      '  </div>' +
      '  <div id="rep-status"></div>' +
      '</div>' +
      '<div class="card"><h3>最近生成</h3><div id="rep-recent"><p class="empty-tip">暂无生成记录。</p></div></div>';

    document.getElementById('rep-source').addEventListener('change', function () {
      var isRecord = this.value === 'record';
      document.getElementById('rep-record').disabled = !isRecord;
      if (isRecord) {
        loadRecords();
      }
    });
    document.getElementById('rep-go').addEventListener('click', generate);
    loadRecords();
  }

  async function loadRecords() {
    try {
      recordsCache = await ui.run(function () { return api.get('/api/records'); }, { toast: false });
      var select = document.getElementById('rep-record');
      select.innerHTML = '<option value="">— 选择记录 —</option>' + recordsCache.map(function (r) {
        return '<option value="' + r.id + '">' + ui.escapeHtml(r.name) + '</option>';
      }).join('');
    } catch (err) {
      recordsCache = [];
    }
  }

  async function saveCurrentAsRecord() {
    var calc = App.state && App.state.currentCalc;
    if (!calc) {
      throw new Error('暂无当前计算结果，请先在「性能计算」页计算');
    }
    var now = new Date();
    var stamp = now.getFullYear() + '-' +
      String(now.getMonth() + 1).padStart(2, '0') + '-' +
      String(now.getDate()).padStart(2, '0') + ' ' +
      String(now.getHours()).padStart(2, '0') + ':' +
      String(now.getMinutes()).padStart(2, '0');
    var payload = {
      name: '报告导出_' + stamp,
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
    var record = await api.post('/api/records', payload);
    return record.id;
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

  async function generate() {
    var source = document.getElementById('rep-source').value;
    var language = document.getElementById('rep-lang').value;
    var format = document.getElementById('rep-format').value;
    var statusBox = document.getElementById('rep-status');
    statusBox.innerHTML = '<p class="section-tip">正在生成报告，请稍候…</p>';
    try {
      var recordId;
      if (source === 'current') {
        statusBox.innerHTML = '<p class="section-tip">正在保存当前计算为记录…</p>';
        recordId = await saveCurrentAsRecord();
        loadRecords();
      } else {
        recordId = document.getElementById('rep-record').value;
        if (!recordId) {
          throw new Error('请选择历史案例');
        }
      }
      statusBox.innerHTML = '<p class="section-tip">正在渲染报告（' + format.toUpperCase() + '，' +
        (language === 'zh' ? '中文' : 'English') + '）…</p>';
      var report = await ui.run(function () {
        return api.post('/api/report', {
          record_id: recordId,
          language: language,
          format: format,
        });
      });
      lastReport = report;
      statusBox.innerHTML =
        '<p>生成成功：<strong>' + ui.escapeHtml(report.filename) + '</strong>（' +
        (report.size / 1024).toFixed(1) + ' KB）</p>';
      renderRecent();
      downloadReport(report.url);
    } catch (err) {
      statusBox.innerHTML = '<p style="color:#b23a3a">生成失败：' + ui.escapeHtml(err.message) + '</p>';
    }
  }

  function downloadReport(url) {
    var link = document.createElement('a');
    link.href = url;
    link.download = '';
    document.body.appendChild(link);
    link.click();
    link.remove();
  }

  function renderRecent() {
    var box = document.getElementById('rep-recent');
    if (!lastReport) {
      return;
    }
    box.innerHTML =
      '<p>最新：<a href="' + lastReport.url + '" download>' + ui.escapeHtml(lastReport.filename) + '</a>' +
      '（' + lastReport.format.toUpperCase() + ' / ' +
      (lastReport.size / 1024).toFixed(1) + ' KB）' +
      ' <button type="button" class="btn small secondary" id="rep-redownload">重新下载</button></p>';
    var btn = document.getElementById('rep-redownload');
    if (btn) {
      btn.addEventListener('click', function () {
        downloadReport(lastReport.url);
      });
    }
  }

  App.ui.registerTab('report', { render: render });
})();
