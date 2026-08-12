/* Tab1 材料库（M8/T8.4）：列表/检索、新增/编辑（手动逐点 + 批量粘贴光学数据）、
   CSV 导入 + 模板下载、删除保护（内置/被引用提示）。 */
window.App = window.App || {};

(function () {
  'use strict';

  var ui = App.ui;
  var api = App.api;

  var container = null;
  var materialsCache = [];
  var editingId = null;
  var categoryNodes = [];

  function render(c) {
    container = c;
    container.innerHTML =
      ui.card('材料库', '') +
      '<div class="card">' +
      '  <div class="form-row">' +
      '    <input type="search" id="mat-search" placeholder="按名称/分类检索…" style="min-width:200px">' +
      '    <select id="mat-category"><option value="">全部分类</option></select>' +
      '    <button type="button" class="btn" id="mat-search-btn">检索</button>' +
      '    <button type="button" class="btn secondary" id="mat-adv-btn">高级筛选</button>' +
      '    <button type="button" class="btn secondary" id="mat-new-btn">＋ 新增材料</button>' +
      '    <button type="button" class="btn secondary" id="mat-import-btn">CSV 导入</button>' +
      '    <a class="btn secondary small" href="/api/materials/import/template" download>下载导入模板</a>' +
      '  </div>' +
      '  <div class="form-row" id="mat-adv" style="display:none">' +
      '    <span style="font-size:12.5px;color:var(--color-text-muted)">波长 nm</span>' +
      '    <input type="number" step="any" id="f-wl-min" placeholder="≥ 下限" style="width:90px">' +
      '    <span>—</span>' +
      '    <input type="number" step="any" id="f-wl-max" placeholder="≤ 上限" style="width:90px">' +
      '    <span style="font-size:12.5px;color:var(--color-text-muted)">折射率 n</span>' +
      '    <input type="number" step="any" id="f-n-min" placeholder="≥ 下限" style="width:90px">' +
      '    <span>—</span>' +
      '    <input type="number" step="any" id="f-n-max" placeholder="≤ 上限" style="width:90px">' +
      '    <span style="font-size:12.5px;color:var(--color-text-muted)">消光系数 k ≤</span>' +
      '    <input type="number" step="any" id="f-k-max" placeholder="上限" style="width:90px">' +
      '    <button type="button" class="btn small secondary" id="mat-adv-reset">重置</button>' +
      '  </div>' +
      '  <div id="mat-list"></div>' +
      '</div>' +
      '<div id="mat-modal"></div>' +
      '<div id="mat-import-modal"></div>';

    document.getElementById('mat-search').addEventListener('keydown', function (e) {
      if (e.key === 'Enter') {
        loadList();
      }
    });
    document.getElementById('mat-search-btn').addEventListener('click', loadList);
    document.getElementById('mat-category').addEventListener('change', loadList);
    document.getElementById('mat-adv-btn').addEventListener('click', function () {
      var panel = document.getElementById('mat-adv');
      panel.style.display = panel.style.display === 'none' ? 'flex' : 'none';
    });
    document.getElementById('mat-adv-reset').addEventListener('click', function () {
      ['f-wl-min', 'f-wl-max', 'f-n-min', 'f-n-max', 'f-k-max'].forEach(function (id) {
        document.getElementById(id).value = '';
      });
      document.getElementById('mat-search').value = '';
      document.getElementById('mat-category').value = '';
      loadList();
    });
    document.getElementById('mat-new-btn').addEventListener('click', function () {
      openForm(null);
    });
    document.getElementById('mat-import-btn').addEventListener('click', openImport);
    loadCategories();
    loadList();
  }

  async function loadCategories() {
    try {
      var nodes = await App.ui.run(function () { return api.get('/api/materials/categories'); });
      categoryNodes = nodes || [];
      document.getElementById('mat-category').innerHTML =
        '<option value="">全部分类</option>' + categoryOptionsHtml(nodes || [], 0);
    } catch (err) {
      // 分类加载失败不阻塞列表，保留"全部分类"选项
    }
  }

  function categoryOptionsHtml(nodes, depth) {
    var indent = new Array(depth + 1).join('　'); // 全角空格缩进表示层级
    return nodes.map(function (node) {
      var html = '<option value="' + ui.escapeHtml(node.path) + '">' +
        indent + ui.escapeHtml(node.name) + ' (' + node.count + ')</option>';
      if (node.children && node.children.length) {
        html += categoryOptionsHtml(node.children, depth + 1);
      }
      return html;
    }).join('');
  }

  function categoryDatalistHtml(nodes) {
    var out = [];
    function walk(list) {
      list.forEach(function (node) {
        out.push('<option value="' + ui.escapeHtml(node.path) + '"></option>');
        if (node.children && node.children.length) {
          walk(node.children);
        }
      });
    }
    walk(nodes || []);
    return out.join('');
  }

  function collectAdvFilters() {
    var nums = {
      min_wavelength_nm: 'f-wl-min',
      max_wavelength_nm: 'f-wl-max',
      n_min: 'f-n-min',
      n_max: 'f-n-max',
      k_max: 'f-k-max',
    };
    var parts = [];
    Object.keys(nums).forEach(function (key) {
      var raw = document.getElementById(nums[key]).value.trim();
      if (raw !== '') {
        parts.push(key + '=' + encodeURIComponent(raw));
      }
    });
    return parts.join('&');
  }

  async function loadList() {
    var params = [];
    var keyword = document.getElementById('mat-search').value.trim();
    if (keyword) {
      params.push('keyword=' + encodeURIComponent(keyword));
    }
    var cat = document.getElementById('mat-category').value;
    if (cat) {
      params.push('category_path=' + encodeURIComponent(cat));
    }
    var adv = collectAdvFilters();
    if (adv) {
      params.push(adv);
    }
    var path = params.length ? '/api/materials?' + params.join('&') : '/api/materials';
    try {
      var list = await App.ui.run(function () { return api.get(path); });
      materialsCache = list;
      renderList(list);
    } catch (err) {
      // 错误 toast 已由 run 处理
    }
  }

  function renderList(list) {
    var wrap = document.getElementById('mat-list');
    if (!list.length) {
      wrap.innerHTML = '<p class="empty-tip">暂无材料，点击"新增材料"或"CSV 导入"添加。</p>';
      return;
    }
    var rows = list.map(function (m) {
      var badge = m.builtin ? '<span class="badge builtin">内置</span>' : '';
      var density = m.density === null || m.density === undefined ? '—' : m.density.toFixed(1);
      var conduct = m.thermal_conductivity === null || m.thermal_conductivity === undefined
        ? '—' : m.thermal_conductivity.toFixed(3);
      var source = m.source ? ui.escapeHtml(m.source) : '<span style="color:#a05a10">未标注来源</span>';
      return (
        '<tr>' +
        '<td><strong>' + ui.escapeHtml(m.name) + '</strong>' + badge + '</td>' +
        '<td>' + ui.escapeHtml(m.category) + '</td>' +
        '<td>' + density + '</td>' +
        '<td>' + conduct + '</td>' +
        '<td>' + (m.optical ? m.optical.length : 0) + '</td>' +
        '<td style="font-size:12px;color:#5b6b7a">' + source + '</td>' +
        '<td style="white-space:nowrap">' +
        '  <button class="btn small secondary" data-act="edit" data-id="' + m.id + '">编辑</button> ' +
        '  <button class="btn small danger" data-act="del" data-id="' + m.id + '">删除</button>' +
        '</td>' +
        '</tr>'
      );
    }).join('');
    wrap.innerHTML =
      '<div class="table-wrap"><table class="data-table">' +
      '<thead><tr><th>名称</th><th>类别</th><th>密度 kg/m³</th><th>导热 W/(m·K)</th>' +
      '<th>光学点数</th><th>来源</th><th>操作</th></tr></thead>' +
      '<tbody>' + rows + '</tbody></table></div>';

    wrap.querySelectorAll('button[data-act]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var material = materialsCache.find(function (m) { return m.id === btn.dataset.id; });
        if (btn.dataset.act === 'edit') {
          openForm(material);
        } else {
          deleteMaterial(material);
        }
      });
    });
  }

  // ---- 新增/编辑表单 ----

  function opticalRowsHtml(optical) {
    var points = optical || [];
    if (!points.length) {
      points = [{ wavelength_nm: 400, n: 1.5, k: 0.001 }, { wavelength_nm: 800, n: 1.5, k: 0.001 }];
    }
    return points.map(function (p) {
      return (
        '<div class="form-row opt-row">' +
        '<input type="number" step="any" class="opt-wl" value="' + p.wavelength_nm + '" placeholder="波长 nm">' +
        '<input type="number" step="any" class="opt-n" value="' + p.n + '" placeholder="n">' +
        '<input type="number" step="any" class="opt-k" value="' + p.k + '" placeholder="k">' +
        '<button type="button" class="btn small danger opt-del">删除</button>' +
        '</div>'
      );
    }).join('');
  }

  function openForm(material) {
    editingId = material ? material.id : null;
    var m = material || {};
    var html =
      '<div class="modal-mask" id="mat-form">' +
      '<div class="modal">' +
      '<h3>' + (material ? '编辑材料' : '新增材料') + '</h3>' +
      '<div class="form-row">' +
      '  <div class="form-group"><label>名称 *</label><input type="text" id="m-name" value="' + ui.escapeHtml(m.name || '') + '"></div>' +
      '  <div class="form-group"><label>类别（层级路径，如 无机材料/半导体）</label><input type="text" id="m-category" list="m-cat-list" placeholder="如：无机材料/半导体" value="' + ui.escapeHtml(m.category || '') + '"></div>' +
      '</div>' +
      '<datalist id="m-cat-list"></datalist>' +
      '<div class="form-row">' +
      '  <div class="form-group"><label>密度 kg/m³</label><input type="number" step="any" id="m-density" value="' + (m.density === undefined || m.density === null ? '' : m.density) + '"></div>' +
      '  <div class="form-group"><label>导热系数 W/(m·K)</label><input type="number" step="any" id="m-conduct" value="' + (m.thermal_conductivity === undefined || m.thermal_conductivity === null ? '' : m.thermal_conductivity) + '"></div>' +
      '  <div class="form-group"><label>比热容 J/(kg·K)</label><input type="number" step="any" id="m-heat" value="' + (m.specific_heat === undefined || m.specific_heat === null ? '' : m.specific_heat) + '"></div>' +
      '</div>' +
      '<div class="form-group" style="margin-bottom:12px"><label>数据来源标注</label><input type="text" id="m-source" value="' + ui.escapeHtml(m.source || '') + '" placeholder="如：refractiveindex.info 引用"></div>' +
      '<div class="form-group" style="margin-bottom:12px"><label>备注</label><input type="text" id="m-note" value="' + ui.escapeHtml(m.note || '') + '"></div>' +
      '<h4>光学常数（n/k 光谱，至少 2 点）</h4>' +
      '<div class="form-row">' +
      '  <button type="button" class="btn small secondary" id="opt-paste-mode">批量粘贴</button>' +
      '  <button type="button" class="btn small secondary" id="opt-manual-mode">手动逐点</button>' +
      '  <button type="button" class="btn small" id="opt-add-row">＋ 添加行</button>' +
      '</div>' +
      '<div id="opt-area-manual">' + opticalRowsHtml(m.optical) + '</div>' +
      '<div id="opt-area-paste" style="display:none">' +
      '  <textarea id="opt-paste-text" rows="8" style="width:100%" placeholder="每行一个点：波长(nm), n, k&#10;400,1.5,0.001&#10;550,1.49,0.001&#10;800,1.5,0.002"></textarea>' +
      '</div>' +
      '<div class="form-row" style="justify-content:flex-end;margin-top:14px">' +
      '  <button type="button" class="btn secondary" id="m-cancel">取消</button>' +
      '  <button type="button" class="btn" id="m-save">保存</button>' +
      '</div>' +
      '</div></div>';
    container.insertAdjacentHTML('beforeend', html);
    document.getElementById('m-cat-list').innerHTML = categoryDatalistHtml(categoryNodes);

    document.getElementById('mat-form').addEventListener('click', function (e) {
      if (e.target.id === 'mat-form') {
        closeForm();
      }
    });
    document.getElementById('m-cancel').addEventListener('click', closeForm);
    document.getElementById('m-save').addEventListener('click', saveForm);
    document.getElementById('opt-add-row').addEventListener('click', function () {
      document.getElementById('opt-area-manual').insertAdjacentHTML(
        'beforeend',
        '<div class="form-row opt-row">' +
        '<input type="number" step="any" class="opt-wl" placeholder="波长 nm">' +
        '<input type="number" step="any" class="opt-n" placeholder="n">' +
        '<input type="number" step="any" class="opt-k" placeholder="k">' +
        '<button type="button" class="btn small danger opt-del">删除</button></div>'
      );
      bindOptDel();
    });
    document.getElementById('opt-paste-mode').addEventListener('click', function () {
      document.getElementById('opt-area-manual').style.display = 'none';
      document.getElementById('opt-area-paste').style.display = 'block';
    });
    document.getElementById('opt-manual-mode').addEventListener('click', function () {
      document.getElementById('opt-area-manual').style.display = 'block';
      document.getElementById('opt-area-paste').style.display = 'none';
    });
    bindOptDel();
  }

  function bindOptDel() {
    document.querySelectorAll('#mat-form .opt-del').forEach(function (btn) {
      btn.addEventListener('click', function () {
        btn.closest('.opt-row').remove();
      });
    });
  }

  function closeForm() {
    var node = document.getElementById('mat-form');
    if (node) {
      node.remove();
    }
    editingId = null;
  }

  function collectForm() {
    var name = document.getElementById('m-name').value.trim();
    if (!name) {
      throw new Error('请填写材料名称');
    }
    var num = function (id) {
      var raw = document.getElementById(id).value.trim();
      return raw === '' ? null : Number(raw);
    };
    // 手动逐点优先；否则解析批量粘贴
    var manualVisible = document.getElementById('opt-area-manual').style.display !== 'none';
    var optical;
    if (manualVisible) {
      var rows = document.querySelectorAll('#mat-form .opt-row');
      optical = Array.prototype.map.call(rows, function (row) {
        return {
          wavelength_nm: Number(row.querySelector('.opt-wl').value),
          n: Number(row.querySelector('.opt-n').value),
          k: Number(row.querySelector('.opt-k').value),
        };
      }).filter(function (p) {
        return isFinite(p.wavelength_nm) && isFinite(p.n) && isFinite(p.k);
      });
    } else {
      optical = parsePasteText(document.getElementById('opt-paste-text').value);
    }
    if (optical.length < 2) {
      throw new Error('光学常数至少需要 2 个有效数据点');
    }
    var payload = {
      name: name,
      category: document.getElementById('m-category').value.trim(),
      density: num('m-density'),
      thermal_conductivity: num('m-conduct'),
      specific_heat: num('m-heat'),
      source: document.getElementById('m-source').value.trim(),
      note: document.getElementById('m-note').value.trim(),
      optical: optical,
    };
    return payload;
  }

  function parsePasteText(text) {
    var lines = text.split(/\r?\n/);
    var points = [];
    lines.forEach(function (line, idx) {
      var parts = line.trim().split(/[,;\t]+/).map(function (s) { return s.trim(); });
      if (parts.length < 3) {
        return;
      }
      if (idx === 0 && isNaN(Number(parts[0]))) {
        return; // 跳过表头
      }
      var wl = Number(parts[0]);
      var n = Number(parts[1]);
      var k = Number(parts[2]);
      if (isFinite(wl) && isFinite(n) && isFinite(k)) {
        points.push({ wavelength_nm: wl, n: n, k: k });
      }
    });
    return points;
  }

  async function saveForm() {
    var payload;
    try {
      payload = collectForm();
    } catch (err) {
      ui.toast(err.message, 'error');
      return;
    }
    try {
      await ui.run(function () {
        return editingId
          ? api.put('/api/materials/' + editingId, payload)
          : api.post('/api/materials', payload);
      });
      ui.toast(editingId ? '材料已更新' : '材料已新增', 'success');
      closeForm();
      loadCategories();
      loadList();
    } catch (err) {
      // run 已提示
    }
  }

  // ---- CSV 导入 ----

  function openImport() {
    var html =
      '<div class="modal-mask" id="mat-import">' +
      '<div class="modal">' +
      '<h3>CSV 导入光学常数</h3>' +
      '<div class="form-group" style="margin-bottom:10px"><label>材料名称 *</label><input type="text" id="imp-name"></div>' +
      '<div class="form-group" style="margin-bottom:10px"><label>类别（层级路径，如 无机材料/半导体）</label><input type="text" id="imp-category" list="imp-cat-list" placeholder="如：无机材料/半导体" value=""></div>' +
      '<datalist id="imp-cat-list"></datalist>' +
      '<div class="form-group" style="margin-bottom:10px">' +
      '  <label>CSV 内容（表头 wavelength_nm,n,k，每行一个点；支持 # 注释行）</label>' +
      '  <textarea id="imp-csv" rows="8" style="width:100%" placeholder="wavelength_nm,n,k&#10;400,1.5,0.001&#10;550,1.49,0.001"></textarea>' +
      '</div>' +
      '<div id="imp-report"></div>' +
      '<div class="form-row" style="justify-content:flex-end">' +
      '  <button type="button" class="btn secondary" id="imp-cancel">取消</button>' +
      '  <button type="button" class="btn" id="imp-go">导入</button>' +
      '</div>' +
      '</div></div>';
    container.insertAdjacentHTML('beforeend', html);
    document.getElementById('imp-cat-list').innerHTML = categoryDatalistHtml(categoryNodes);

    document.getElementById('mat-import').addEventListener('click', function (e) {
      if (e.target.id === 'mat-import') {
        closeImport();
      }
    });
    document.getElementById('imp-cancel').addEventListener('click', closeImport);
    document.getElementById('imp-go').addEventListener('click', async function () {
      var name = document.getElementById('imp-name').value.trim();
      var csv = document.getElementById('imp-csv').value;
      if (!name) {
        ui.toast('请填写材料名称', 'error');
        return;
      }
      if (!csv.trim()) {
        ui.toast('请粘贴 CSV 内容', 'error');
        return;
      }
      try {
        var report = await ui.run(function () {
          return api.post('/api/materials/import', {
            name: name,
            category: document.getElementById('imp-category').value.trim(),
            csv: csv,
          });
        });
        var failureHtml = (report.failures || []).map(function (f) {
          return '<li>第 ' + f.line + ' 行：' + ui.escapeHtml(f.reason) + '</li>';
        }).join('');
        document.getElementById('imp-report').innerHTML =
          '<div class="card" style="margin:0"><p>成功导入 <strong>' + report.imported +
          '</strong> 点，失败 <strong>' + report.failed + '</strong> 点。</p>' +
          (failureHtml ? '<ul class="item-list">' + failureHtml + '</ul>' : '') +
          '</div>';
        ui.toast('导入完成', 'success');
        loadCategories();
        loadList();
      } catch (err) {
        // run 已提示
      }
    });
  }

  function closeImport() {
    var node = document.getElementById('mat-import');
    if (node) {
      node.remove();
    }
  }

  // ---- 删除 ----

  async function deleteMaterial(material) {
    if (material.builtin) {
      ui.toast('内置材料不可删除，可复制后另建自定义材料', 'error');
      return;
    }
    if (!window.confirm('确认删除材料「' + material.name + '」？')) {
      return;
    }
    try {
      await ui.run(function () { return api.del('/api/materials/' + material.id); });
      ui.toast('材料已删除', 'success');
      loadList();
    } catch (err) {
      // 409 被引用等错误 toast 已由 run 提示
    }
  }

  App.ui.registerTab('materials', { render: render });
})();
