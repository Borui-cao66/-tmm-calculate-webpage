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

  /** 转义后按行处理，防止注入 */
  function escapeLine(line) {
    return escapeHtml(line);
  }

  /** 行内语法：加粗 / 斜体 / 行内代码 / 链接（文本已转义，安全） */
  function inlineMarkdown(s) {
    return s
      .replace(/`([^`]+)`/g, '<code>$1</code>')
      .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
      .replace(/(^|[^*])\*([^*\s][^*]*)\*/g, '$1<em>$2</em>')
      .replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>');
  }

  /** 是否为 GFM 表格分隔行（如 |---|:--:|---:|） */
  function isTableSeparator(line) {
    if (line.indexOf('|') < 0) {
      return false;
    }
    var cells = line.split('|').filter(function (c) { return c.trim() !== ''; });
    return cells.length > 0 && cells.every(function (c) {
      return /^:?-{1,}:?$/.test(c.trim());
    });
  }

  function tableRowCells(line) {
    return line.split('|').map(function (c) { return c.trim(); })
      .filter(function (c, idx, arr) { return !(c === '' && (idx === 0 || idx === arr.length - 1)); });
  }

  /** 轻量 Markdown → HTML：标题/表格/列表/引用/分隔线/代码块/段落/行内样式 */
  function renderMarkdown(src) {
    if (!src) {
      return '';
    }
    var text = String(src).replace(/\r\n?/g, '\n');
    var lines = text.split('\n');
    var out = [];
    var i = 0;
    var para = [];
    var listType = null;
    var listItems = [];

    function flushPara() {
      if (para.length) {
        out.push('<p>' + para.map(inlineMarkdown).join('<br>') + '</p>');
        para = [];
      }
    }

    function flushList() {
      if (listType) {
        out.push('<' + listType + '>' + listItems.map(function (item) {
          return '<li>' + inlineMarkdown(item) + '</li>';
        }).join('') + '</' + listType + '>');
        listType = null;
        listItems = [];
      }
    }

    function pushHeading(line) {
      var m = line.match(/^(#{1,4})\s+(.*)$/);
      if (!m) {
        return false;
      }
      var level = m[1].length;
      out.push('<h' + level + '>' + inlineMarkdown(m[2]) + '</h' + level + '>');
      return true;
    }

    while (i < lines.length) {
      var line = lines[i];

      // 代码块
      if (/^```/.test(line.trim())) {
        flushPara();
        flushList();
        var buf = [];
        i += 1;
        while (i < lines.length && !/^```/.test(lines[i].trim())) {
          buf.push(escapeLine(lines[i]));
          i += 1;
        }
        i += 1; // 跳过结束围栏
        out.push('<pre><code>' + buf.join('\n') + '</code></pre>');
        continue;
      }

      var trimmed = line.trim();

      // 空行：结束段落与列表
      if (trimmed === '') {
        flushPara();
        flushList();
        i += 1;
        continue;
      }

      // 标题
      if (pushHeading(line)) {
        flushPara();
        flushList();
        i += 1;
        continue;
      }

      // 分隔线
      if (/^(-{3,}|\*{3,}|_{3,})$/.test(trimmed)) {
        flushPara();
        flushList();
        out.push('<hr>');
        i += 1;
        continue;
      }

      // GFM 表格：本行为表头且下一行为分隔行
      if (line.indexOf('|') >= 0 && i + 1 < lines.length && isTableSeparator(lines[i + 1])) {
        flushPara();
        flushList();
        var headCells = tableRowCells(line);
        var bodyRows = [];
        i += 2;
        while (i < lines.length && lines[i].trim() !== '' && lines[i].indexOf('|') >= 0) {
          bodyRows.push(tableRowCells(lines[i]).map(function (c) { return '<td>' + inlineMarkdown(c) + '</td>'; }).join(''));
          i += 1;
        }
        var headHtml = headCells.map(function (c) { return '<th>' + inlineMarkdown(c) + '</th>'; }).join('');
        out.push(
          '<div class="md-table-wrap"><table>' +
          '<thead><tr>' + headHtml + '</tr></thead>' +
          '<tbody>' + bodyRows.map(function (r) { return '<tr>' + r + '</tr>'; }).join('') + '</tbody>' +
          '</table></div>'
        );
        continue;
      }

      // 引用
      if (/^>\s?/.test(trimmed)) {
        flushPara();
        flushList();
        var quote = [];
        while (i < lines.length && /^>\s?/.test(lines[i].trim())) {
          quote.push(inlineMarkdown(lines[i].replace(/^>\s?/, '')));
          i += 1;
        }
        out.push('<blockquote>' + quote.join('<br>') + '</blockquote>');
        continue;
      }

      // 列表
      var ulMatch = line.match(/^\s*[-*+]\s+(.*)$/);
      var olMatch = line.match(/^\s*\d+[.)]\s+(.*)$/);
      if (ulMatch || olMatch) {
        flushPara();
        var nextType = ulMatch ? 'ul' : 'ol';
        if (listType && listType !== nextType) {
          flushList();
        }
        listType = nextType;
        listItems.push((ulMatch || olMatch)[1]);
        i += 1;
        continue;
      }

      // 普通段落行
      flushList();
      para.push(escapeLine(line));
      i += 1;
    }
    flushPara();
    flushList();
    return out.join('\n');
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
    renderMarkdown: renderMarkdown,
  };
})();

document.addEventListener('DOMContentLoaded', function () {
  App.ui.initTabs();
});
