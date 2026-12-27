/* core/shell.js —— 顶栏时钟、全局按压反馈（前台是纯展示站点，不含任何管理入口） */

import { $, $$ } from './dom.js';
import { bindRipples } from './ui.js';

const WEEKDAYS = ['周日', '周一', '周二', '周三', '周四', '周五', '周六'];
const pad = (n) => String(n).padStart(2, '0');

/** 顶栏时钟 + 日期，每 15 秒走一次 */
export function startClock() {
  const clock = $('[data-clock]');
  const date = $('[data-clock-date]');
  if (!clock && !date) return () => {};

  const tick = () => {
    const now = new Date();
    if (clock) clock.textContent = `${pad(now.getHours())}:${pad(now.getMinutes())}`;
    if (date) date.textContent = `${now.getMonth() + 1} 月 ${now.getDate()} 日 ${WEEKDAYS[now.getDay()]}`;
  };
  tick();
  const timer = setInterval(tick, 15000);
  return () => clearInterval(timer);
}

/** 移动端悬浮按钮：代理当前视图的「新增」按钮 */
export function startFab() {
  const fab = $('[data-fab]');
  if (!fab) return () => {};
  const update = () => {
    const target = $('#view-root [data-act="create"]');
    fab.style.display = target ? '' : 'none';
    fab.onclick = () => {
      if (target) target.click();
    };
  };
  update();
  return update;
}

export function startShell() {
  const stopClock = startClock();
  bindRipples(document);
  return () => {
    stopClock();
  };
}
