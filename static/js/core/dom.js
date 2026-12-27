/* dom.js —— 极简 DOM 工具：安全的模板字符串、查询、事件委托 */

export const $ = (selector, root = document) => root.querySelector(selector);
export const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));

const ESCAPES = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };
export const esc = (value) => (value == null ? '' : String(value).replace(/[&<>"']/g, (c) => ESCAPES[c]));

class Raw {
  constructor(value) {
    this.value = value;
  }
  toString() {
    return this.value;
  }
}

/** 标记一段「已经是 HTML」的内容，模板插值时不再转义 */
export const raw = (value) => new Raw(value == null ? '' : value);

const flatten = (value) => {
  if (value == null || value === false) return '';
  if (value instanceof Raw) return value.value;
  if (Array.isArray(value)) return value.map(flatten).join('');
  return esc(value);
};

/**
 * 安全的模板字符串：所有插值默认转义，需要插入 HTML 时用 raw() 包裹。
 * 返回值是 Raw（已是 HTML），因此可以安全地嵌套在另一个 html`` 里。
 *   html`<p class="t">${userText}</p>`
 */
export const html = (strings, ...values) =>
  new Raw(strings.reduce((acc, chunk, index) => acc + chunk + (index < values.length ? flatten(values[index]) : ''), ''));

/** 由 HTML 字符串创建元素 */
export function el(markup) {
  const template = document.createElement('template');
  template.innerHTML = String(markup).trim();
  return template.content.firstElementChild;
}

/** 事件委托：on(root, 'click', '[data-act="edit"]', handler) */
export function on(root, type, selector, handler, options) {
  root.addEventListener(
    type,
    (event) => {
      const target = event.target.closest(selector);
      if (target && root.contains(target)) handler(event, target);
    },
    options
  );
}

export function setHTML(target, content) {
  target.innerHTML = content == null ? '' : String(content);
  return target;
}

/** 给容器（或一组元素）依次设置 --i，实现 stagger 入场 */
export function stagger(target, step = 1) {
  const nodes = Array.isArray(target) ? target : target ? Array.from(target.children) : [];
  nodes.forEach((child, index) => {
    child.style.setProperty('--i', String(index * step));
  });
}

export const icon = (name, cls = '') =>
  new Raw(`<svg class="ic ${esc(cls)}" aria-hidden="true" focusable="false"><use href="#i-${esc(name)}"></use></svg>`);

/** 课程颜色：由课程名生成稳定的低饱和色相 */
export function courseHue(name) {
  const text = String(name || '');
  let hash = 0;
  for (let i = 0; i < text.length; i += 1) {
    hash = (hash * 31 + text.charCodeAt(i)) % 360;
  }
  const palette = [212, 168, 28, 268, 152, 330, 190, 42];
  return palette[hash % palette.length];
}

export const debounce = (fn, wait = 220) => {
  let timer = null;
  return (...args) => {
    clearTimeout(timer);
    timer = setTimeout(() => fn(...args), wait);
  };
};

export const uid = (prefix = 'u') => `${prefix}-${Math.random().toString(36).slice(2, 9)}`;
