/* pages.js —— 独立多页面外壳：每个 .html 页面挂载一个视图

   前台是纯展示站点：视图一律以只读模式挂载，不请求任何管理接口。
*/

import { $ } from './core/dom.js';
import { errorHTML, toastErr } from './core/ui.js';
import { startShell } from './core/shell.js';
import { TITLES, VIEWS } from './views/index.js';

const key = document.body.dataset.view;
const root = $('#view-root');

async function boot() {
  startShell();

  if (!key || !VIEWS[key]) {
    root.innerHTML = String(errorHTML(`未知的视图：${key || '未指定'}`));
    return;
  }

  document.title = `${TITLES[key]} · 研途面板`;

  try {
    await VIEWS[key].mount(root, { admin: false });
  } catch (error) {
    console.error(error);
    root.innerHTML = String(errorHTML(error.message || '页面加载失败'));
    toastErr(error.message || '页面加载失败');
  }
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', boot);
} else {
  boot();
}
