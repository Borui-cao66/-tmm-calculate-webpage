/* Tab6 AI 分析（M8/T8.9）：一键分析 + 追问对话（DeepSeek，OpenAI 兼容）。
   失败提示按后端错误分类（无密钥/无效/限流/网络）直接展示中文 message；
   分析/对话条目写入 App.state.aiEntries 供保存记录与报告引用。 */
window.App = window.App || {};

(function () {
  'use strict';

  var ui = App.ui;
  var api = App.api;

  var container = null;
  var chatHistory = []; // {role, content}

  var ERROR_CODE_HINTS = {
    AI_KEY_MISSING: '未配置 API 密钥',
    AI_KEY_INVALID: 'API 密钥无效',
    AI_RATE_LIMIT: '请求受限或额度不足',
    AI_NETWORK: '网络错误或服务超时',
  };

  function render(c) {
    container = c;
    App.state = App.state || {};
    container.innerHTML =
      ui.card('一键分析', '基于当前计算结果与匹配结果，调用 DeepSeek 生成结构化的专业分析结论（Markdown）。') +
      '<div class="card">' +
      '  <div class="form-row">' +
      '    <div class="form-group"><label>分析语言</label><select id="ai-lang">' +
      '      <option value="zh">中文</option><option value="en">English</option>' +
      '    </select></div>' +
      '    <div class="form-group"><label>　</label><button type="button" class="btn" id="ai-analyze">生成分析</button></div>' +
      '  </div>' +
      '  <div id="ai-analysis-out"><p class="empty-tip">尚未生成分析。</p></div>' +
      '</div>' +
      ui.card('追问对话', '针对当前计算结果继续提问（自动注入结果摘要为上下文）。') +
      '<div class="card">' +
      '  <div id="ai-chat-log"><p class="empty-tip">暂无对话。</p></div>' +
      '  <div class="form-row" style="margin-top:10px">' +
      '    <input type="text" id="ai-question" placeholder="输入问题，如：如何提升 PAR 透过率？" style="flex:1">' +
      '    <button type="button" class="btn" id="ai-send">发送</button>' +
      '  </div>' +
      '</div>';

    document.getElementById('ai-analyze').addEventListener('click', analyze);
    document.getElementById('ai-send').addEventListener('click', sendChat);
    document.getElementById('ai-question').addEventListener('keydown', function (e) {
      if (e.key === 'Enter') {
        sendChat();
      }
    });
  }

  function requireContext() {
    if (!(App.state && App.state.currentCalc)) {
      throw new Error('暂无当前计算结果，请先在「性能计算」页计算');
    }
  }

  function buildData() {
    var calc = App.state.currentCalc;
    return {
      layers: calc.layers,
      config: calc.config,
      thermal: calc.result.thermal,
      longwave: calc.result.longwave,
      par: calc.result.par,
      spectral_summary: calc.result.spectral_summary,
      degraded: calc.result.degraded,
    };
  }

  function matchResults() {
    if (App.state.matchResult && App.state.matchResult.results) {
      return App.state.matchResult.results;
    }
    return null;
  }

  function lang() {
    return document.getElementById('ai-lang').value;
  }

  function errorHint(code) {
    return ERROR_CODE_HINTS[code] || '';
  }

  function appendAiEntry(type, question, answer) {
    App.state.aiEntries = App.state.aiEntries || [];
    App.state.aiEntries.push({
      type: type,
      language: lang(),
      question: question,
      answer: answer,
      created_at: new Date().toISOString().slice(0, 19),
    });
  }

  async function analyze() {
    try {
      requireContext();
    } catch (err) {
      ui.toast(err.message, 'error');
      return;
    }
    var payload = {
      data: buildData(),
      match_results: matchResults(),
      language: lang(),
    };
    try {
      var resp = await ui.run(function () { return api.post('/api/ai/analyze', payload); });
      document.getElementById('ai-analysis-out').innerHTML =
        '<div class="markdown-body">' + ui.escapeHtml(resp.analysis) + '</div>';
      appendAiEntry('analyze', null, resp.analysis);
      ui.toast('分析完成', 'success');
    } catch (err) {
      ui.toast(err.message + (errorHint(err.code) ? '（' + errorHint(err.code) + '）' : ''), 'error');
    }
  }

  function addChatLine(role, content) {
    var log = document.getElementById('ai-chat-log');
    var empty = log.querySelector('.empty-tip');
    if (empty) {
      empty.remove();
    }
    var block = ui.el(
      '<div class="card" style="margin:6px 0;padding:10px 12px">' +
      '<div class="ai-q" style="font-weight:600;color:' + (role === 'user' ? '#2f6690' : '#1f7a5c') + '">' +
      (role === 'user' ? '问：' : '答：') + '</div>' +
      '<div class="markdown-body" style="margin-top:4px"></div></div>'
    );
    block.querySelector('.ai-q').textContent = (role === 'user' ? '问：' : '答：') + content;
    block.querySelector('.markdown-body').textContent = content;
    log.appendChild(block);
    log.scrollTop = log.scrollHeight;
  }

  async function sendChat() {
    var question = document.getElementById('ai-question').value.trim();
    if (!question) {
      ui.toast('请输入问题', 'error');
      return;
    }
    try {
      requireContext();
    } catch (err) {
      ui.toast(err.message, 'error');
      return;
    }
    var payload = {
      data: buildData(),
      history: chatHistory,
      question: question,
      language: lang(),
    };
    addChatLine('user', question);
    document.getElementById('ai-question').value = '';
    try {
      var resp = await ui.run(function () { return api.post('/api/ai/chat', payload); });
      addChatLine('assistant', resp.answer);
      chatHistory.push({ role: 'user', content: question });
      chatHistory.push({ role: 'assistant', content: resp.answer });
      appendAiEntry('chat', question, resp.answer);
    } catch (err) {
      ui.toast(err.message + (errorHint(err.code) ? '（' + errorHint(err.code) + '）' : ''), 'error');
    }
  }

  App.ui.registerTab('ai', { render: render });
})();
