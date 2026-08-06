/* 通用 UI 工具与 Tab 切换（M8/T8.3）。 */
window.App = window.App || {};

(function () {
  'use strict';

  var tabs = {};

  function escapeHtml(value) {
    return String(value === null || value === undefined ? '' : value)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function el(html) {
    var template = document.createElement('template');
    template.innerHTML = html.trim();
    return template.content.firstElementChild;
  }

  function toast(message, type, duration) {
    var container = document.getElementById('toast-container');
    var node = el('<div class="toast ' + (type || 'info') + '"></div>');
    node.textContent = message;
    container.appendChild(node);
    var ms = duration || 3500;
    setTimeout(function () {
      node.style.opacity = '0';
      node.style.transition = 'opacity 0.3s';
      setTimeout(function () { node.remove(); }, 320);
    }, ms);
  }

  function formatNum(value, digits) {
    if (value === null || value === undefined || value === '') {
      return '—';
    }
    var n = Number(value);
    if (!isFinite(n)) {
      return '—';
    }
    if (digits === undefined || digits === null) {
      return String(n);
    }
    return n.toFixed(digits);
  }

  var loadingCount = 0;

  function loading(show, text) {
    if (show) {
      loadingCount += 1;
      if (loadingCount === 1) {
        var overlay = el('<div class="loading-overlay"><div class="spinner"></div></div>');
        overlay.id = 'global-loading';
        document.body.appendChild(overlay);
      }
    } else {
      loadingCount = Math.max(0, loadingCount - 1);
      if (loadingCount === 0) {
        var current = document.getElementById('global-loading');
        if (current) {
          current.remove();
        }
      }
    }
  }

  /** 带 loading 的异步执行：自动包裹 toast 错误提示。 */
  async function run(task, opts) {
    var options = opts || {};
    if (options.loading !== false) {
      loading(true);
    }
    try {
      return await task();
    } catch (err) {
      if (options.toast !== false) {
        toast(err && err.message ? err.message : '操作失败', 'error');
      }
      throw err;
    } finally {
      if (options.loading !== false) {
        loading(false);
      }
    }
  }

  function card(title, innerHtml, tip) {
    var tipHtml = tip ? '<p class="section-tip">' + escapeHtml(tip) + '</p>' : '';
    return (
      '<div class="card"><h3>' + escapeHtml(title) + '</h3>' + tipHtml +
      '<div class="card-body">' + (innerHtml || '') + '</div></div>'
    );
  }

  function registerTab(id, module) {
    tabs[id] = module;
  }

  function switchTab(id) {
    document.querySelectorAll('.tab-btn').forEach(function (btn) {
      var active = btn.dataset.tab === id;
      btn.classList.toggle('active', active);
      btn.setAttribute('aria-selected', String(active));
    });
    document.querySelectorAll('.tab-panel').forEach(function (panel) {
      panel.classList.toggle('active', panel.id === 'tab-' + id);
    });
    var module = tabs[id];
    if (module && !module.rendered) {
      module.rendered = true;
      module.render(document.getElementById('tab-' + id));
    }
  }

  function initTabs() {
    document.querySelectorAll('.tab-btn').forEach(function (btn) {
      btn.addEventListener('click', function () {
        switchTab(btn.dataset.tab);
      });
    });
    var first = document.querySelector('.tab-btn.active');
    if (first) {
      switchTab(first.dataset.tab);
    }
  }

  // 图表静态 URL 附加时间戳，强制浏览器绕过磁盘缓存获取最新文件
  function cacheBust(url) {
    return url + (url.indexOf('?') < 0 ? '?' : '&') + 't=' + Date.now();
  }

  App.ui = {
    escapeHtml: escapeHtml,
    el: el,
    toast: toast,
    formatNum: formatNum,
    loading: loading,
    run: run,
    card: card,
    registerTab: registerTab,
    switchTab: switchTab,
    initTabs: initTabs,
    cacheBust: cacheBust,
  };
})();

document.addEventListener('DOMContentLoaded', function () {
  App.ui.initTabs();
});
