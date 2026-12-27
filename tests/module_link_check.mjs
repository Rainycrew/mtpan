/**
 * 前端模块链接自检：不做 DOM 渲染，只验证所有 ES 模块的导入/导出能正确解析，
 * 顺便确认浏览器端用到的路径（static/...）都存在。
 *
 * 用法： node tests/module_link_check.mjs
 */

import { pathToFileURL } from 'node:url';
import { readFileSync, existsSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const jsRoot = resolve(here, '..', 'static', 'js');

// 这些模块在导入时会触碰 document，给它一个最小替身
const listeners = [];
globalThis.window = {
  addEventListener() {},
  location: { pathname: '/' },
  history: { pushState() {} },
};
globalThis.document = {
  readyState: 'loading', // 让 app.js / pages.js 只注册监听、不立刻启动
  body: { dataset: { view: 'dashboard', mode: 'spa' }, appendChild() {} },
  addEventListener(type, handler) {
    listeners.push([type, handler]);
  },
  querySelector: () => null,
  querySelectorAll: () => [],
  createElement: () => ({ innerHTML: '', content: { firstElementChild: null }, style: {}, classList: { add() {}, remove() {} } }),
  fonts: undefined,
};

const targets = [
  'core/dom.js',
  'core/api.js',
  'core/format.js',
  'core/ui.js',
  'core/shell.js',
  'views/status.js',
  'views/dashboard.js',
  'views/notifications.js',
  'views/schedule.js',
  'views/exams.js',
  'views/todos.js',
  'views/papers.js',
  'views/index.js',
  'app.js',
  'pages.js',
  'admin.js',
];

let failed = 0;
for (const relative of targets) {
  const absolute = resolve(jsRoot, relative);
  try {
    await import(pathToFileURL(absolute).href);
    const size = readFileSync(absolute, 'utf8').split('\n').length;
    console.log(`  PASS  ${relative.padEnd(26)} ${size} 行`);
  } catch (error) {
    failed += 1;
    console.log(`  FAIL  ${relative}\n        ${error.message}`);
  }
}

// 视图注册表必须覆盖六个模块
const registry = await import(pathToFileURL(resolve(jsRoot, 'views/index.js')).href);
const expected = ['dashboard', 'notifications', 'schedule', 'exams', 'todos', 'papers', 'projects', 'targets'];
const missing = expected.filter((key) => !registry.VIEWS[key] || typeof registry.VIEWS[key].mount !== 'function');
if (missing.length) {
  failed += 1;
  console.log(`  FAIL  视图注册表缺少 mount()：${missing.join(', ')}`);
} else {
  console.log('  PASS  八个视图都导出了 mount()');
}

// 模板里引用的静态资源必须存在
const staticFiles = [
  'css/base.css',
  'css/components.css',
  'css/views.css',
  'js/app.js',
  'js/pages.js',
];
for (const relative of staticFiles) {
  const absolute = resolve(here, '..', 'static', relative);
  if (!existsSync(absolute)) {
    failed += 1;
    console.log(`  FAIL  静态资源缺失：static/${relative}`);
  }
}

console.log(failed ? `\n结果：${failed} 项失败` : '\n结果：全部模块链接正常');
process.exit(failed ? 1 : 0);
