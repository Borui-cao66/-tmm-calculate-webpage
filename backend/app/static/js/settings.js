/* Tab8 设置（M8/T8.11）：API 密钥、默认计算参数、作物匹配权重。
   - 密钥仅回显掩码（后端不回传明文），保存后立即生效；
   - 默认参数 PUT 仅覆盖已修改字段，其余保留 app_config/代码默认值；
   - 匹配权重校验光谱 + 环境 = 1，保存后供匹配接口全局生效。 */
window.App = window.App || {};

(function () {
  'use strict';

  var ui = App.ui;
  var api = App.api;

  var container = null;
  var keyMask = '';

  /* 默认计算参数字段定义：字段名（CalcDefaultsOut）/ 标签 / 单位 / 步长；
     type='select' 时渲染下拉框（options=[值,文案]） */
  var DEFAULTS_FIELDS = [
    { key: 'wavelength_min_nm', label: '波长下限', unit: 'nm', step: '1' },
    { key: 'wavelength_max_nm', label: '波长上限', unit: 'nm', step: '1' },
    { key: 'sample_points', label: '采样点数', unit: '', step: '1' },
    { key: 'grid_type', label: '网格类型', type: 'select', options: [['linear', '线性'], ['log', '对数']] },
    { key: 'angle_incidence_deg', label: '入射角', unit: '°', step: '0.1' },
    { key: 'lw_band_min_nm', label: '长波波段下限', unit: 'nm', step: '1' },
    { key: 'lw_band_max_nm', label: '长波波段上限', unit: 'nm', step: '1' },
    { key: 'blackbody_temp_k', label: '黑体温度', unit: 'K', step: '1' },
    { key: 'energy_tol', label: '能量守恒容差', unit: '', step: '0.001' },
    { key: 'n_out', label: '出射介质折射率', unit: '', step: '0.01' },
  ];

  function render(c) {
    container = c;
    container.innerHTML =
      ui.card('API 密钥', '用于 AI 分析调用的 DeepSeek 密钥。密钥以掩码形式显示，保存后立即生效。') +
      '<div class="card">' +
      '  <div class="form-row">' +
      '    <div class="form-group"><label>API 密钥（掩码）</label>' +
      '      <input type="password" id="set-api-key" placeholder="未配置" autocomplete="off"></div>' +
      '    <div class="form-group"><label>　</label><button type="button" class="btn" id="set-key-save">保存密钥</button></div>' +
      '  </div>' +
      '  <p class="section-tip" id="set-key-status">正在读取密钥状态…</p>' +
      '</div>' +
      ui.card('默认计算参数', '设置后作为性能计算的默认值，可在计算页单次覆盖；仅保存有改动的字段。') +
      '<div class="card">' +
      '  <div class="form-row" id="set-defaults-form"></div>' +
      '  <p class="section-tip" id="set-defaults-status">正在读取默认参数…</p>' +
      '  <button type="button" class="btn" id="set-defaults-save">保存默认参数</button>' +
      '</div>' +
      ui.card('作物匹配权重', '光谱匹配与环境适应权重之和须为 1，保存后对所有匹配生效。') +
      '<div class="card">' +
      '  <div class="form-row">' +
      '    <div class="form-group"><label>光谱匹配权重</label>' +
      '      <input type="number" id="set-weight-spectral" min="0" max="1" step="0.05" placeholder="0.5"></div>' +
      '    <div class="form-group"><label>环境适应权重</label>' +
      '      <input type="number" id="set-weight-env" min="0" max="1" step="0.05" placeholder="0.5"></div>' +
      '    <div class="form-group"><label>　</label><button type="button" class="btn" id="set-weight-save">保存权重</button></div>' +
      '  </div>' +
      '  <p class="section-tip" id="set-weight-status">正在读取匹配权重…</p>' +
      '</div>';

    document.getElementById('set-key-save').addEventListener('click', saveApiKey);
    document.getElementById('set-defaults-save').addEventListener('click', saveDefaults);
    document.getElementById('set-weight-save').addEventListener('click', saveWeights);

    loadKeyStatus();
    loadDefaults();
    loadWeights();
  }

  /* ---- API 密钥 ---- */
  function loadKeyStatus() {
    ui.run(function () { return api.get('/api/config/api_key'); }, { toast: false })
      .then(function (body) {
        keyMask = body.mask;
        document.getElementById('set-key-status').textContent = body.configured
          ? '已配置：' + body.mask
          : '未配置密钥，AI 分析将提示缺少密钥。';
        if (body.configured) {
          document.getElementById('set-api-key').placeholder = body.mask;
        }
      })
      .catch(function () {
        document.getElementById('set-key-status').textContent = '密钥状态读取失败。';
      });
  }

  async function saveApiKey() {
    var value = document.getElementById('set-api-key').value.trim();
    if (!value) {
      ui.toast('请输入密钥后再保存', 'error');
      return;
    }
    try {
      var body = await ui.run(function () { return api.put('/api/config/api_key', { api_key: value }); });
      keyMask = body.mask;
      document.getElementById('set-key-status').textContent = '已配置：' + body.mask;
      document.getElementById('set-api-key').value = '';
      document.getElementById('set-api-key').placeholder = body.mask;
      ui.toast('密钥已保存', 'success');
    } catch (err) {
      /* ui.run 已 toast 后端中文错误 */
    }
  }

  /* 默认计算参数 */
  function defaultsHtml() {
    var rows = [];
    for (var i = 0; i < DEFAULTS_FIELDS.length; i += 3) {
      var group = DEFAULTS_FIELDS.slice(i, i + 3);
      var cells = group.map(function (f) {
        var label = '<label>' + f.label + (f.unit ? '（' + f.unit + '）' : '') + '</label>';
        if (f.type === 'select') {
          var opts = f.options.map(function (o) {
            return '<option value="' + o[0] + '">' + o[1] + '</option>';
          }).join('');
          return '<div class="form-group">' + label + '<select id="def-' + f.key + '">' + opts + '</select></div>';
        }
        return '<div class="form-group">' + label +
          '<input type="number" id="def-' + f.key + '" step="' + f.step + '"></div>';
      });
      rows.push('<div class="form-row">' + cells.join('') + '</div>');
    }
    return rows.join('');
  }

  function loadDefaults() {
    ui.run(function () { return api.get('/api/config/defaults'); }, { toast: false })
      .then(function (body) {
        document.getElementById('set-defaults-form').innerHTML = defaultsHtml();
        DEFAULTS_FIELDS.forEach(function (f) {
          var input = document.getElementById('def-' + f.key);
          if (input) {
            input.value = body[f.key];
          }
        });
        document.getElementById('set-defaults-status').textContent =
          '默认波长 ' + body.wavelength_min_nm + ' ~ ' + body.wavelength_max_nm +
          ' nm，极化 ' + body.polarization + '。';
      })
      .catch(function () {
        document.getElementById('set-defaults-status').textContent = '默认参数读取失败。';
      });
  }

  async function saveDefaults() {
    var payload = {};
    var invalid = false;
    DEFAULTS_FIELDS.forEach(function (f) {
      var input = document.getElementById('def-' + f.key);
      if (!input) {
        return;
      }
      if (input.value === '') {
        return; /* 留空字段不覆盖，保留原值 */
      }
      if (f.type === 'select') {
        payload[f.key] = input.value;
        return;
      }
      var raw = input.value.trim();
      var num = Number(raw);
      if (!isFinite(num)) {
        ui.toast(f.label + ' 不是有效数字', 'error');
        invalid = true;
        return;
      }
      payload[f.key] = num;
    });
    if (invalid) {
      return;
    }
    if (Object.keys(payload).length === 0) {
      ui.toast('没有可保存的改动', 'error');
      return;
    }
    try {
      await ui.run(function () { return api.put('/api/config/defaults', payload); });
      ui.toast('默认参数已保存', 'success');
      loadDefaults();
    } catch (err) {
      /* ui.run 已 toast 后端中文错误 */
    }
  }

  /* ---- 作物匹配权重 ---- */
  function loadWeights() {
    ui.run(function () { return api.get('/api/config/match_weights'); }, { toast: false })
      .then(function (body) {
        document.getElementById('set-weight-spectral').value = body.spectral;
        document.getElementById('set-weight-env').value = body.env;
        document.getElementById('set-weight-status').textContent =
          '当前：光谱 ' + body.spectral + '，环境 ' + body.env;
      })
      .catch(function () {
        document.getElementById('set-weight-status').textContent = '匹配权重读取失败。';
      });
  }

  async function saveWeights() {
    var spectral = Number(document.getElementById('set-weight-spectral').value);
    var env = Number(document.getElementById('set-weight-env').value);
    if (!isFinite(spectral) || !isFinite(env)) {
      ui.toast('请输入有效的权重数值', 'error');
      return;
    }
    if (Math.abs(spectral + env - 1) > 1e-9) {
      ui.toast('光谱与环境权重之和须为 1', 'error');
      return;
    }
    try {
      var body = await ui.run(function () {
        return api.put('/api/config/match_weights', { spectral: spectral, env: env });
      });
      document.getElementById('set-weight-status').textContent =
        '当前：光谱 ' + body.spectral + '，环境 ' + body.env;
      ui.toast('匹配权重已保存', 'success');
    } catch (err) {
      /* ui.run 已 toast 后端中文错误 */
    }
  }

  App.ui.registerTab('settings', { render: render });
})();
