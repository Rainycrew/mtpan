/* api.js —— 后端接口封装（统一响应体 { ok, data } | { ok, error }） */

const BASE = '/api';
const TOKEN_KEY = 'mtpan_admin_token';

export const getAdminToken = () => {
  try {
    return window.localStorage.getItem(TOKEN_KEY) || '';
  } catch (error) {
    return '';
  }
};

export const setAdminToken = (token) => {
  try {
    if (token) window.localStorage.setItem(TOKEN_KEY, token);
    else window.localStorage.removeItem(TOKEN_KEY);
  } catch (error) {
    /* 隐私模式下 localStorage 不可用，忽略 */
  }
};

export const clearAdminToken = () => setAdminToken('');

export class ApiError extends Error {
  constructor(message, { status = 0, code = 'error' } = {}) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
  }
}

function buildQuery(params) {
  if (!params) return '';
  const search = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value === undefined || value === null || value === '') return;
    search.append(key, value);
  });
  const text = search.toString();
  return text ? `?${text}` : '';
}

async function requestPayload(path, { method = 'GET', body, params, formData, timeout = 20000 } = {}) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeout);
  const headers = { Accept: 'application/json' };
  const token = getAdminToken();
  if (token) headers['X-Admin-Token'] = token;
  const options = { method, headers, signal: controller.signal };

  if (formData) {
    options.body = formData;
  } else if (body !== undefined) {
    options.headers['Content-Type'] = 'application/json';
    options.body = JSON.stringify(body);
  }

  let response;
  try {
    response = await fetch(BASE + path + buildQuery(params), options);
  } catch (error) {
    clearTimeout(timer);
    if (error.name === 'AbortError') throw new ApiError('请求超时，请检查服务是否在运行', { code: 'timeout' });
    throw new ApiError('无法连接服务器，请确认 Flask 服务已启动', { code: 'network' });
  }
  clearTimeout(timer);

  const text = await response.text();
  let payload = null;
  if (text) {
    try {
      payload = JSON.parse(text);
    } catch (error) {
      payload = null;
    }
  }

  if (!payload || typeof payload !== 'object') {
    throw new ApiError(response.ok ? '服务返回了非预期内容' : `请求失败（HTTP ${response.status}）`, {
      status: response.status,
      code: 'bad_response',
    });
  }

  if (!response.ok || payload.ok === false) {
    const info = payload.error || {};
    throw new ApiError(info.message || `请求失败（HTTP ${response.status}）`, {
      status: response.status,
      code: info.code || 'error',
    });
  }

  // 写操作成功后通知外壳刷新侧栏计数/顶栏周次，避免后台改完数据后计数要等 60 秒才更新。
  if (String(method || 'GET').toUpperCase() !== 'GET') {
    try {
      window.dispatchEvent(new CustomEvent('mtpan:mutated', { detail: { method, path } }));
    } catch (error) {
      /* 旧浏览器没有 CustomEvent 构造函数时忽略 */
    }
  }

  return payload;
}

const request = async (path, options) => {
  const payload = await requestPayload(path, options);
  return payload.data === undefined ? null : payload.data;
};

export const api = {
  request,
  /** 列表接口：同时拿到数据与 meta（作息表、统计等） */
  list: async (path, params) => {
    const payload = await requestPayload(path, { params });
    return { items: payload.data == null ? [] : payload.data, meta: payload.meta || {} };
  },
  get: (path, params) => request(path, { params }),
  post: (path, body) => request(path, { method: 'POST', body }),
  put: (path, body) => request(path, { method: 'PUT', body }),
  patch: (path, body) => request(path, { method: 'PATCH', body }),
  del: (path, body) => request(path, { method: 'DELETE', body }),

  upload(file) {
    const form = new FormData();
    form.append('file', file);
    return request('/upload', { method: 'POST', formData: form, timeout: 120000 });
  },
};
