/* admin.js —— 后台管理外壳：口令锁屏、侧栏路由、各模块复用前台视图（admin 模式） */

import { $, $$, html, raw, icon, on, stagger } from './core/dom.js';
import { api, clearAdminToken, getAdminToken, setAdminToken } from './core/api.js';
import { errorHTML, openForm, toastErr, toastOk } from './core/ui.js';
import { startShell } from './core/shell.js';
import { VIEWS } from './views/index.js';
import { statusCardHTML, wireStatusCard, TYPE_LABELS } from './views/status.js';
import { relTime } from './core/format.js';

const MODULES = [
  { key: 'overview', label: '总览', icon: 'grid', path: '/admin' },
  { key: 'status', label: '个人状态', icon: 'sparkle', path: '/admin/status' },
  { key: 'notifications', label: '通知中心', icon: 'bell', path: '/admin/notifications' },
  { key: 'schedule', label: '课表', icon: 'calendar', path: '/admin/schedule' },
  { key: 'exams', label: '考试节点', icon: 'target', path: '/admin/exams' },
  { key: 'todos', label: '待办清单', icon: 'check', path: '/admin/todos' },
  { key: 'papers', label: '论文进度', icon: 'paper', path: '/admin/papers' },
  { key: 'projects', label: '在做项目', icon: 'cube', path: '/admin/projects' },
  { key: 'targets', label: '考研目标', icon: 'cap', path: '/admin/targets' },
  { key: 'settings', label: '学期设置', icon: 'route', path: '/admin/settings' },
];

const state = { module: 'overview', session: null, settings: null, cleanup: null, rendering: false };
let chromeRefreshTimer = null;

function scheduleChromeRefresh() {
  if (chromeRefreshTimer) window.clearTimeout(chromeRefreshTimer);
  chromeRefreshTimer = window.setTimeout(() => {
    chromeRefreshTimer = null;
    void refreshChrome();
  }, 160);
}

const moduleOf = (path) => {
  const match = String(path || '').replace(/\/+$/, '').match(/^\/admin(?:\/([a-z]+))?$/);
  const key = match && match[1] ? match[1] : 'overview';
  return MODULES.some((item) => item.key === key) ? key : 'overview';
};

const viewRoot = () => $('[data-admin-view]');

/* ------------------------------ 锁屏 ------------------------------ */

function renderLock(reason = '') {
  const root = viewRoot();
  root.innerHTML = html`
    <div class="lock">
      <div class="card card--pad anim-fade-up">
        <div class="lock__art">${icon('target')}</div>
        <h1 class="page-head__title" style="font-size:var(--fs-xl)">需要管理口令</h1>
        <p class="muted small" style="margin-top:8px">
          ${reason || '这个站点配置了 ADMIN_TOKEN，输入口令后才能在后台修改内容。口令只保存在本机浏览器里。'}
        </p>
        <div class="field" style="margin-top:var(--sp-5)">
          <label class="field__label" for="admin-token-input">管理口令</label>
          <div class="lock__secret">
            <input class="input" id="admin-token-input" type="password" placeholder="请输入后台管理口令" data-token-input autocomplete="current-password" />
            <button class="btn btn--sm btn--ghost lock__reveal" type="button" data-act="toggle-token" aria-label="显示口令" aria-pressed="false">显示</button>
          </div>
          <span class="field__error"></span>
        </div>
        <button class="btn btn--primary btn--block" style="margin-top:var(--sp-4)" data-act="token-submit">
          ${icon('check-plain')}<span>进入后台</span>
        </button>
      </div>
    </div>
  `;

  const submit = async () => {
    const input = $('[data-token-input]', root);
    const value = input.value.trim();
    if (!value) {
      input.focus();
      return;
    }
    setAdminToken(value);
    const session = await api.get('/admin/session').catch(() => null);
    if (session && session.authenticated) {
      state.session = session;
      toastOk('口令正确，已进入后台');
      boot({ skipCheck: true });
    } else {
      clearAdminToken();
      toastErr('口令不正确');
      input.select();
    }
  };

  on(root, 'click', '[data-act="token-submit"]', submit);
  const input = $('[data-token-input]', root);
  const reveal = $('[data-act="toggle-token"]', root);
  if (reveal) {
    reveal.addEventListener('click', () => {
      const show = input.type === 'password';
      input.type = show ? 'text' : 'password';
      reveal.textContent = show ? '隐藏' : '显示';
      reveal.setAttribute('aria-pressed', show ? 'true' : 'false');
      reveal.setAttribute('aria-label', show ? '隐藏口令' : '显示口令');
      input.focus();
    });
  }
  input.addEventListener('keydown', (event) => {
    if (event.key === 'Enter') submit();
  });
  setTimeout(() => input.focus(), 80);
}

/* ------------------------------ 侧栏 ------------------------------ */

function renderNav(active, counts = {}) {
  const nav = $('[data-admin-nav]');
  const general = MODULES.filter((item) => item.key !== 'overview' && item.key !== 'settings');
  nav.innerHTML = html`
    <a class="admin__nav-item ${active === 'overview' ? 'is-active' : ''}" href="/admin" data-admin-route>
      ${icon('grid')}<span>总览</span>
    </a>
    <div class="admin__nav-sep">内容</div>
    ${general.map(
      (item) => html`
        <a class="admin__nav-item ${active === item.key ? 'is-active' : ''}" href="${item.path}" data-admin-route>
          ${icon(item.icon)}<span>${item.label}</span>
          ${counts[item.key] != null ? html`<span class="admin__nav-count">${counts[item.key]}</span>` : ''}
        </a>
      `
    )}
    <div class="admin__nav-sep">设置</div>
    <a class="admin__nav-item ${active === 'settings' ? 'is-active' : ''}" href="/admin/settings" data-admin-route>
      ${icon('route')}<span>学期设置</span>
    </a>
  `;
}

function renderTopbar(session, settings) {
  const mode = $('[data-admin-mode]');
  mode.className = `badge ${session.mode === 'token' ? 'badge--ok' : 'badge--muted'}`;
  mode.textContent = session.mode === 'token' ? '口令保护已开启' : '仅本机可管理';
  $('[data-act="admin-logout"]').hidden = session.mode !== 'token';

  const week = $('[data-admin-week]');
  if (settings && settings.current_week) {
    week.textContent = `第 ${settings.current_week} 周（${settings.current_week_parity === 'odd' ? '单周' : '双周'}）· 学期开始 ${
      settings.semester_start || '未设置'
    }`;
  } else if (settings) {
    week.textContent = '还没设置学期开始日期，课表不会按单双周过滤';
  }
}

/* ------------------------------ 总览 ------------------------------ */

const STAT_ITEMS = [
  { key: 'notifications', label: '通知', icon: 'bell', path: '/admin/notifications' },
  { key: 'schedule', label: '课程安排', icon: 'calendar', path: '/admin/schedule' },
  { key: 'exams', label: '考试', icon: 'target', path: '/admin/exams' },
  { key: 'todos', label: '待办', icon: 'check', path: '/admin/todos', hint: (data) => `未完成 ${data.counts.todos_pending} 项` },
  { key: 'papers', label: '论文', icon: 'paper', path: '/admin/papers' },
  { key: 'projects', label: '项目', icon: 'cube', path: '/admin/projects' },
  { key: 'targets', label: '考研目标', icon: 'cap', path: '/admin/targets' },
];

async function renderOverview(root, session) {
  root.innerHTML = html`<div class="skeleton" style="height:220px;border-radius:22px"></div>`;
  let summary;
  let current;
  try {
    summary = await api.get('/admin/summary');
    current = await api.get('/status');
  } catch (error) {
    root.innerHTML = String(errorHTML(error.message));
    on(root, 'click', '[data-act="retry"]', () => renderOverview(root, session));
    return;
  }

  state.settings = { ...(state.settings || {}), ...summary };

  root.innerHTML = html`
    <div class="view">
      <div class="page-head">
        <div>
          <div class="eyebrow">Admin</div>
          <h1 class="page-head__title">总览</h1>
          <p class="page-head__sub">
            ${summary.current_week
              ? `今天是第 ${summary.current_week} 周（${summary.current_week_parity === 'odd' ? '单周' : '双周'}），${summary.today}`
              : `今天 ${summary.today}，还没设置学期开始日期`}
          </p>
        </div>
      </div>

      <div class="admin-stats" data-stats>
        ${STAT_ITEMS.map(
          (item) => html`
            <a class="admin-stat" href="${item.path}" data-admin-route>
              <span class="admin-stat__top">${icon(item.icon)}${item.label}</span>
              <span class="admin-stat__n">${summary.counts[item.key] != null ? summary.counts[item.key] : 0}</span>
              <span class="admin-stat__hint">${item.hint ? item.hint(summary) : '点击进入管理'}</span>
            </a>
          `
        )}
      </div>

      <div class="admin-grid" style="margin-top:var(--sp-5)">
        <section class="card admin-panel" data-status-panel>
          <div class="card__title" style="margin-bottom:var(--sp-4)">个人状态（前台展示的内容）</div>
          ${statusCardHTML(current, { admin: true })}
        </section>

        <section class="card admin-panel">
          <div class="card__title">学期设置</div>
          <p class="small muted" style="margin:6px 0 16px">
            学期开始日期决定「今天是第几周」，课表按周次和单双周自动过滤。
          </p>
          ${settingsForm(state.settings)}
          ${pathsBlock(state.settings)}
        </section>
      </div>
    </div>
  `;

  stagger($('[data-stats]', root), 0.6);
  state.cleanup = wireStatusCard($('[data-status-panel] [data-status-card]', root), { admin: true });
  wireSettingsForm(root);
}

/* ------------------------------ 学期设置 ------------------------------ */

const settingsForm = (settings = {}) => html`
  <form class="stack" data-settings-form>
    <div class="field">
      <span class="field__label">学期第一周的周一</span>
      <input class="input" type="date" name="semester_start" value="${settings.semester_start || ''}" />
      <span class="field__help">例如 2026-09-07；填哪一天都行，会归到那一周的周一</span>
      <span class="field__error"></span>
    </div>
    <div class="field">
      <span class="field__label">姓名（显示在站点左上角）</span>
              <input class="input" name="student_name" maxlength="40" value="${settings.student_name || ''}" placeholder="例如：你的名字（留空显示站点名）" />
      <span class="field__error"></span>
    </div>
    <div class="row">
      <button class="btn btn--primary" type="submit">${icon('check-plain')}<span>保存设置</span></button>
      <span class="small muted" data-settings-hint></span>
    </div>
  </form>
`;

const formatSize = (bytes) => {
  const value = Number(bytes) || 0;
  if (value < 1024) return `${value} B`;
  if (value < 1024 * 1024) return `${(value / 1024).toFixed(1)} KB`;
  return `${(value / 1024 / 1024).toFixed(1)} MB`;
};

/** 附件与数据库的实际存放位置（就是项目文件夹里，方便直接去翻） */
const pathsBlock = (settings = {}) => {
  const paths = settings.paths || {};
  const uploads = settings.uploads || {};
  return html`
    <div class="divider"></div>
    <div class="eyebrow">存放位置</div>
    <div class="path-list">
      <div class="path-row">
        <span class="path-row__label">附件目录</span>
        <code class="path-row__value">${paths.upload_dir || '—'}</code>
      </div>
      <div class="path-row">
        <span class="path-row__label">数据库文件</span>
        <code class="path-row__value">${paths.database || '—'}</code>
      </div>
      <div class="path-row">
        <span class="path-row__label">已存附件</span>
        <span class="path-row__value">${uploads.count || 0} 个 · ${formatSize(uploads.size)}</span>
      </div>
      ${(uploads.latest || []).length
        ? html`
            <div class="path-row">
              <span class="path-row__label">最近文件</span>
              <span class="path-row__value tiny">${(uploads.latest || []).join('、')}</span>
            </div>
          `
        : ''}
    </div>
  `;
};

function wireSettingsForm(root) {
  const form = $('[data-settings-form]', root);
  if (!form) return;
  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    const values = {
      semester_start: form.semester_start.value,
      student_name: form.student_name.value.trim(),
    };
    const button = $('button[type="submit"]', form);
    button.disabled = true;
    try {
      const result = await api.put('/settings', values);
      state.settings = { ...(state.settings || {}), ...result, ...(result.changed || {}) };
      toastOk('设置已保存');
      await refreshChrome();
    } catch (error) {
      toastErr(error.message);
    } finally {
      button.disabled = false;
    }
  });
}

async function renderSettings(root) {
  const settings = await api.get('/settings').catch(() => ({}));
  state.settings = { ...(state.settings || {}), ...settings };
  root.innerHTML = html`
    <div class="view">
      <div class="page-head">
        <div>
          <div class="eyebrow">Settings</div>
          <h1 class="page-head__title">学期设置</h1>
          <p class="page-head__sub">决定课表按第几周、单周还是双周展示</p>
        </div>
      </div>
      <div class="admin-grid">
        <section class="card admin-panel">${settingsForm(settings)}</section>
        <section class="card admin-panel">
          <div class="card__title">当前状态</div>
          <div class="summary-list" style="margin-top:8px">
            <div class="summary-row">
              <span class="summary-row__label">学期开始</span>
              <span class="summary-row__value mono">${settings.semester_start || '未设置'}</span>
            </div>
            <div class="summary-row">
              <span class="summary-row__label">当前周次</span>
              <span class="summary-row__value mono">
                ${settings.current_week ? `第 ${settings.current_week} 周` : '—'}
              </span>
            </div>
            <div class="summary-row">
              <span class="summary-row__label">本周单双周</span>
              <span class="summary-row__value">
                ${settings.current_week_parity === 'odd' ? '单周' : settings.current_week_parity === 'even' ? '双周' : '—'}
              </span>
            </div>
            <div class="summary-row">
              <span class="summary-row__label">学期总周数</span>
              <span class="summary-row__value mono">${settings.total_weeks || 20} 周</span>
            </div>
          </div>
          ${pathsBlock(state.settings)}
          <p class="small muted" style="margin-top:16px">
            总周数在 config.py 的 SEMESTER_WEEKS 调整；作息时间用 PERIOD_TIMES 调整，改完重启生效。
          </p>
        </section>
      </div>
    </div>
  `;
  wireSettingsForm(root);
}

/* ------------------------------ 状态页 ------------------------------ */

async function renderStatus(root) {
  const current = await api.get('/status').catch(() => null);
  root.innerHTML = html`
    <div class="view">
      <div class="page-head">
        <div>
          <div class="eyebrow">Status</div>
          <h1 class="page-head__title">个人状态</h1>
          <p class="page-head__sub">这里改的内容会立刻显示在首页状态卡上（访客只能看，不能改）</p>
        </div>
      </div>
      <section class="card admin-panel" data-status-panel>
        ${statusCardHTML(current, { admin: true })}
      </section>
    </div>
  `;
  state.cleanup = wireStatusCard($('[data-status-panel] [data-status-card]', root), { admin: true });
}

/* ------------------------------ 路由 ------------------------------ */

async function render(path, { push = true } = {}) {
  if (state.rendering) return;
  state.rendering = true;

  const key = moduleOf(path);
  state.module = key;
  if (push) window.history.pushState({}, '', key === 'overview' ? '/admin' : `/admin/${key}`);

  if (typeof state.cleanup === 'function') {
    try {
      state.cleanup();
    } catch (error) {
      console.warn(error);
    }
    state.cleanup = null;
  }

  renderNav(key, state.counts || {});
  const root = viewRoot();
  root.innerHTML = '<div class="skeleton" style="height:220px;border-radius:22px"></div>';

  try {
    if (key === 'overview') await renderOverview(root, state.session);
    else if (key === 'settings') await renderSettings(root);
    else if (key === 'status') await renderStatus(root);
    else {
      const module = VIEWS[key];
      if (!module) throw new Error(`未知模块：${key}`);
      state.cleanup = (await module.mount(root, { admin: true })) || null;
    }
  } catch (error) {
    console.error(error);
    root.innerHTML = String(errorHTML(error.message || '加载失败'));
  }

  state.rendering = false;
}

async function refreshChrome() {
  const [settings, summary] = await Promise.all([
    api.get('/settings').catch(() => null),
    api.get('/admin/summary').catch(() => null),
  ]);
  if (summary) {
    // 概览接口里还带着附件目录/数据库路径、附件数量、周次信息
    state.counts = summary.counts;
    state.settings = { ...(state.settings || {}), ...summary };
  }
  if (settings) state.settings = { ...(state.settings || {}), ...settings };
  renderTopbar(state.session, state.settings);
  renderNav(state.module, state.counts || {});
}

/* ------------------------------ 启动 ------------------------------ */

async function boot({ skipCheck = false } = {}) {
  startShell();

  if (!skipCheck) {
    let session;
    try {
      session = await api.get('/admin/session');
    } catch (error) {
      viewRoot().innerHTML = String(errorHTML(error.message));
      return;
    }
    state.session = session;
    if (!session.authenticated) {
      if (session.need_token) {
        renderLock();
        return;
      }
      viewRoot().innerHTML = String(
        errorHTML('当前来源没有管理权限：未配置 ADMIN_TOKEN 时，后台仅限本机访问。')
      );
      return;
    }
  }

  renderTopbar(state.session, null);
  await refreshChrome();
  await render(window.location.pathname, { push: false });

  on(document, 'click', '[data-admin-route]', (event, link) => {
    const href = link.getAttribute('href');
    if (!href || event.metaKey || event.ctrlKey) return;
    event.preventDefault();
    render(href);
  });

  on(document, 'click', '[data-act="admin-logout"]', () => {
    clearAdminToken();
    toastOk('已退出口令');
    setTimeout(() => window.location.reload(), 400);
  });

  window.addEventListener('mtpan:mutated', scheduleChromeRefresh);
  window.addEventListener('popstate', () => render(window.location.pathname, { push: false }));

  // 定时刷新顶栏的周次信息
  setInterval(() => refreshChrome(), 60000);
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', () => boot());
} else {
  boot();
}
