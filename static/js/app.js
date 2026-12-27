/* app.js —— 单页应用外壳：路由、导航高亮、视图切换淡入淡出

   前台是纯展示站点：所有视图一律以只读模式挂载，页面上没有任何管理入口。
*/

import { $, $$, on } from './core/dom.js';
import { errorHTML, toastErr } from './core/ui.js';
import { startShell } from './core/shell.js';
import { PATHS, ROUTES, TITLES, VIEWS } from './views/index.js';

const SITE_NAME = '研途面板';

let cleanup = null;
let rendering = false;

const delay = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

const keyFor = (path) => ROUTES[path.replace(/\/+$/, '') || '/'] || 'dashboard';

function setActiveNav(key) {
  $$('.nav__link').forEach((link) => {
    link.classList.toggle('is-active', link.getAttribute('href') === PATHS[key]);
  });
}

async function render(path, { push = true } = {}) {
  if (rendering) return;
  rendering = true;

  const key = keyFor(path);
  const root = $('#view-root');

  const old = root.firstElementChild;
  if (old) {
    old.classList.add('is-leaving');
    await delay(110);
  }

  if (typeof cleanup === 'function') {
    try {
      cleanup();
    } catch (error) {
      console.warn('视图清理时出错', error);
    }
    cleanup = null;
  }

  root.innerHTML = '';
  document.body.dataset.view = key;
  document.title = `${TITLES[key]} · ${SITE_NAME}`;
  setActiveNav(key);

  try {
    // 前台一律只读：视图内部的编辑入口（admin 分支）全部关闭
    cleanup = (await VIEWS[key].mount(root, { admin: false })) || null;
  } catch (error) {
    console.error(error);
    root.innerHTML = String(errorHTML(error.message || '页面加载失败'));
    toastErr(error.message || '页面加载失败');
  }

  rendering = false;
}

async function boot() {
  startShell();

  on(document, 'click', 'a[data-route]', (event, link) => {
    const href = link.getAttribute('href');
    if (!href || href.startsWith('http') || link.target === '_blank' || event.metaKey || event.ctrlKey) return;
    event.preventDefault();
    if (href === window.location.pathname) return;
    window.history.pushState({}, '', href);
    render(href, { push: false });
  });

  window.addEventListener('popstate', () => render(window.location.pathname, { push: false }));
  render(window.location.pathname, { push: false });
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', boot);
} else {
  boot();
}
