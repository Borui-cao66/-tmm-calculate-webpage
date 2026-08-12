/* 统一 fetch 封装（M8/T8.3）。
   所有请求经 App.api 发起：JSON 序列化、错误解析（后端中文 message）、
   网络异常归一化为 ApiError，由调用方决定提示方式。 */
window.App = window.App || {};

(function () {
  'use strict';

  class ApiError extends Error {
    constructor(message, code, status, detail) {
      super(message);
      this.name = 'ApiError';
      this.code = code || 'UNKNOWN';
      this.status = status || 0;
      this.detail = detail || null;
    }
  }

  async function request(method, path, body) {
    const init = { method: method, headers: {} };
    if (body !== undefined && body !== null) {
      init.headers['Content-Type'] = 'application/json';
      init.body = JSON.stringify(body);
    }
    let resp;
    try {
      resp = await fetch(path, init);
    } catch (err) {
      throw new ApiError('网络请求失败，请确认服务已启动', 'NETWORK', 0);
    }
    let data = null;
    const contentType = resp.headers.get('content-type') || '';
    if (contentType.includes('application/json')) {
      try {
        data = await resp.json();
      } catch (err) {
        data = null;
      }
    }
    if (!resp.ok) {
      const message = (data && data.message) || '请求失败（HTTP ' + resp.status + '）';
      throw new ApiError(message, data && data.code, resp.status, data && data.detail);
    }
    return data;
  }

  App.api = {
    get: function (path) {
      return request('GET', path);
    },
    post: function (path, body) {
      return request('POST', path, body);
    },
    put: function (path, body) {
      return request('PUT', path, body);
    },
    del: function (path) {
      return request('DELETE', path);
    },
  };
})();
