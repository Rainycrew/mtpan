/* format.js —— 时间与文案格式化 */

const pad = (n) => String(n).padStart(2, '0');

/** 把后端返回的 ISO（带 Z）或 "YYYY-MM-DD" 解析成 Date */
export function parseISO(value) {
  if (!value) return null;
  if (value instanceof Date) return value;
  const text = String(value).trim();
  if (/^\d{4}-\d{2}-\d{2}$/.test(text)) {
    const [y, m, d] = text.split('-').map(Number);
    return new Date(y, m - 1, d);
  }
  const normalized = text.includes('T') || text.endsWith('Z') ? text : text.replace(' ', 'T') + 'Z';
  const date = new Date(normalized);
  return Number.isNaN(date.getTime()) ? null : date;
}

export const fmtDate = (value) => {
  const date = parseISO(value);
  if (!date) return '—';
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
};

export const fmtTime = (value) => {
  const date = parseISO(value);
  if (!date) return '';
  return `${pad(date.getHours())}:${pad(date.getMinutes())}`;
};

export const fmtDateTime = (value) => {
  const date = parseISO(value);
  if (!date) return '—';
  return `${fmtDate(date)} ${fmtTime(date)}`;
};

export const monthDay = (value) => {
  const date = parseISO(value);
  if (!date) return '—';
  return `${date.getMonth() + 1}月${date.getDate()}日`;
};

const WEEKDAYS = ['周日', '周一', '周二', '周三', '周四', '周五', '周六'];
export const weekdayLabel = (value) => {
  const date = parseISO(value);
  return date ? WEEKDAYS[date.getDay()] : '';
};

/** 相对时间：刚刚 / 3 分钟前 / 2 小时前 / 昨天 09:12 / 3 天前 / 2026-01-05 */
export function relTime(value) {
  const date = parseISO(value);
  if (!date) return '—';
  const diff = Date.now() - date.getTime();
  const minute = 60 * 1000;
  const hour = 60 * minute;
  const day = 24 * hour;

  if (diff < 0) {
    const ahead = -diff;
    if (ahead < minute) return '即将开始';
    if (ahead < hour) return `${Math.round(ahead / minute)} 分钟后`;
    if (ahead < day) return `${Math.round(ahead / hour)} 小时后`;
    return `${Math.round(ahead / day)} 天后`;
  }
  if (diff < 45 * 1000) return '刚刚';
  if (diff < hour) return `${Math.max(1, Math.round(diff / minute))} 分钟前`;
  if (diff < day) return `${Math.round(diff / hour)} 小时前`;

  const today = new Date();
  const startOfToday = new Date(today.getFullYear(), today.getMonth(), today.getDate()).getTime();
  if (date.getTime() >= startOfToday - day) return `昨天 ${fmtTime(date)}`;
  if (diff < 7 * day) return `${Math.round(diff / day)} 天前`;
  if (date.getFullYear() === today.getFullYear()) return `${date.getMonth() + 1}月${date.getDate()}日`;
  return fmtDate(date);
}

/** 倒计时文案 */
export function daysText(days) {
  if (days == null) return '待定';
  if (days === 0) return '就在今天';
  if (days > 0) return `还有 ${days} 天`;
  return `已过 ${Math.abs(days)} 天`;
}

export function daysShort(days) {
  if (days == null) return '—';
  if (days === 0) return '今天';
  return days > 0 ? `${days}` : `${Math.abs(days)}`;
}

/** 距某个时刻的精确倒计时：3 天 04:12:33 */
export function countdownText(target, now = new Date()) {
  const date = parseISO(target);
  if (!date) return null;
  let diff = date.getTime() - now.getTime();
  const past = diff < 0;
  diff = Math.abs(diff);
  const days = Math.floor(diff / 86400000);
  const hours = Math.floor((diff % 86400000) / 3600000);
  const minutes = Math.floor((diff % 3600000) / 60000);
  const seconds = Math.floor((diff % 60000) / 1000);
  const clock = `${pad(hours)}:${pad(minutes)}:${pad(seconds)}`;
  return {
    past,
    days,
    clock,
    text: `${past ? '已过 ' : ''}${days > 0 ? `${days} 天 ` : ''}${clock}`,
  };
}

/** 早上好 / 下午好 … */
export function greeting(now = new Date()) {
  const hour = now.getHours();
  if (hour < 6) return '夜深了';
  if (hour < 11) return '早上好';
  if (hour < 14) return '中午好';
  if (hour < 18) return '下午好';
  if (hour < 23) return '晚上好';
  return '夜深了';
}

export const clamp = (value, min, max) => Math.min(max, Math.max(min, value));

export const percent = (value, total) => (total > 0 ? clamp(Math.round((value / total) * 100), 0, 100) : 0);
