/* ui.js —— Toast、弹窗、表单、骨架屏、空状态等交互组件 */

import { api, ApiError } from './api.js';
import { $, $$, html, raw, el, esc, icon, uid, stagger } from './dom.js';

/* ============================== Toast ============================== */

let toastHost = null;

function ensureToastHost() {
  if (!toastHost) {
    toastHost = el('<div class="toast-host" role="status" aria-live="polite"></div>');
    document.body.appendChild(toastHost);
  }
  return toastHost;
}

const TOAST_ICONS = { success: 'check-plain', error: 'alert', warn: 'alert', info: 'info' };

export function toast(message, { type = 'info', title = '', duration } = {}) {
  const host = ensureToastHost();
  const node = el(html`
    <div class="toast toast--${raw(type)}">
      <span class="toast__icon">${raw(icon(TOAST_ICONS[type] || 'info'))}</span>
      <span class="toast__text">
        ${title ? raw(html`<strong class="toast__title">${title}</strong>`) : ''}${message || ''}
      </span>
    </div>
  `);
  host.appendChild(node);

  while (host.children.length > 4) host.firstElementChild.remove();

  const life = duration || (type === 'error' ? 5200 : 3200);
  const close = () => {
    node.classList.add('is-leaving');
    setTimeout(() => node.remove(), 220);
  };
  const timer = setTimeout(close, life);
  node.addEventListener('click', () => {
    clearTimeout(timer);
    close();
  });
  return close;
}

export const toastOk = (message, opts) => toast(message, { type: 'success', ...opts });
export const toastErr = (message, opts) => toast(message, { type: 'error', ...opts });

/* ============================== 弹窗 ============================== */

const FOCUSABLE = 'a[href], button:not([disabled]), input:not([disabled]), select, textarea, [tabindex]:not([tabindex="-1"])';

export function openModal({ title = '', sub = '', body = '', footer = '', size = '', onClose = null, closable = true } = {}) {
  // 防御：同一时间只允许存在一个弹窗，避免异常路径下叠出好几个
  document.querySelectorAll('.modal-host').forEach((node) => node.remove());

  const host = el(html`
    <div class="modal-host" role="presentation">
      <div class="modal-backdrop"></div>
      <div class="modal ${raw(size ? `modal--${size}` : '')}" role="dialog" aria-modal="true">
        <div class="modal__head">
          <div>
            <div class="modal__title">${title}</div>
            ${sub ? raw(html`<div class="modal__sub">${sub}</div>`) : ''}
          </div>
          ${closable ? raw(html`<button class="btn btn--icon btn--ghost modal__close" data-act="close" aria-label="关闭">${raw(icon('close'))}</button>`) : ''}
        </div>
        <div class="modal__body"></div>
        ${footer ? raw('<div class="modal__foot"></div>') : ''}
      </div>
    </div>
  `);

  const modal = $('.modal', host);
  $('.modal__body', host).innerHTML = body == null ? '' : String(body);
  if (footer) $('.modal__foot', host).innerHTML = String(footer);

  let closed = false;
  let resolveClosed;
  const closedPromise = new Promise((resolve) => {
    resolveClosed = resolve;
  });

  function close(result) {
    if (closed) return;
    closed = true;
    host.style.transition = 'opacity .18s ease';
    host.style.opacity = '0';
    setTimeout(() => {
      host.remove();
      document.removeEventListener('keydown', onKeydown);
      if (onClose) onClose(result);
      resolveClosed(result);
    }, 170);
  }

  function onKeydown(event) {
    if (event.key === 'Escape' && closable) close();
    if (event.key === 'Tab') {
      const items = $$(FOCUSABLE, modal).filter((node) => node.offsetParent !== null);
      if (!items.length) return;
      const first = items[0];
      const last = items[items.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    }
  }

  document.addEventListener('keydown', onKeydown);
  host.addEventListener('click', (event) => {
    if (!closable) return;
    if (event.target.classList.contains('modal-backdrop')) close();
    if (event.target.closest('[data-act="close"]')) close();
  });

  document.body.appendChild(host);
  stagger($('.modal__body', host));
  const firstField = $('input, textarea, select, button', modal);
  if (firstField) setTimeout(() => firstField.focus(), 60);

  return { root: host, modal, close, closed: closedPromise, body: $('.modal__body', host), foot: $('.modal__foot', host) };
}

export function confirmDialog({ title = '确认操作', message = '', confirmText = '确认', cancelText = '取消', danger = true } = {}) {
  return new Promise((resolve) => {
    const handle = openModal({
      title,
      size: 'narrow',
      body: html`<p class="muted">${message}</p>`,
      footer: html`
        <button class="btn" data-act="cancel">${cancelText}</button>
        <div class="spacer"></div>
        <button class="btn ${raw(danger ? 'btn--danger' : 'btn--primary')}" data-act="confirm">${confirmText}</button>
      `,
      onClose: () => resolve(false),
    });
    handle.root.addEventListener('click', (event) => {
      if (event.target.closest('[data-act="confirm"]')) {
        resolve(true);
        handle.close(true);
      } else if (event.target.closest('[data-act="cancel"]')) {
        handle.close(false);
      }
    });
  });
}

/* ============================== 表单 ============================== */

function fieldControl(field) {
  const name = field.name;
  const value = field.value == null ? '' : field.value;
  const attrs = [
    `name="${name}"`,
    field.required ? 'required' : '',
    field.maxlength ? `maxlength="${field.maxlength}"` : '',
    field.placeholder ? `placeholder="${esc(field.placeholder)}"` : '',
    field.min != null ? `min="${field.min}"` : '',
    field.max != null ? `max="${field.max}"` : '',
  ]
    .filter(Boolean)
    .join(' ');

  switch (field.type) {
    case 'textarea':
      return html`<textarea class="textarea" rows="${field.rows || 3}" ${raw(attrs)}>${value}</textarea>`;
    case 'select':
      return html`<select class="select" ${raw(attrs)}>
        ${(field.options || []).map(
          (option) => raw(html`<option value="${option.value}" ${raw(String(option.value) === String(value) ? 'selected' : '')}>${option.label}</option>`)
        )}
      </select>`;
    case 'number':
      return html`<input class="input" type="number" ${raw(attrs)} value="${value}">`;
    case 'date':
      return html`<input class="input" type="date" ${raw(attrs)} value="${escAttr(value)}">`;
    case 'datetime':
      return html`<input class="input" type="datetime-local" ${raw(attrs)} value="${escAttr(value)}">`;
    case 'switch':
      return html`<label class="switch">
        <input type="checkbox" name="${name}" ${raw(value ? 'checked' : '')}>
        <span class="switch__track"></span>
        <span class="switch__label">${field.switchLabel || ''}</span>
      </label>`;
    case 'upload':
      return html`
        <div class="row" data-upload>
          <input type="hidden" name="${name}" value="${value}">
          <input type="file" hidden ${raw(field.accept ? `accept="${field.accept}"` : '')}>
          <button type="button" class="btn btn--sm" data-act="pick">${raw(icon('upload'))}<span>选取文件</span></button>
          <span class="attach" data-preview ${raw(value ? '' : 'hidden')}>
            ${raw(icon('clip'))}<span data-name>${value ? value.split('/').pop() : ''}</span>
          </span>
          <button type="button" class="btn btn--sm btn--ghost" data-act="clear" ${raw(value ? '' : 'hidden')}>移除</button>
        </div>
      `;
    default:
      return html`<input class="input" type="text" ${raw(attrs)} value="${value}">`;
  }
}

const escAttr = (value) => String(value == null ? '' : value);

function fieldHTML(field) {
  const full = field.full || field.type === 'textarea' || field.type === 'upload' || field.type === 'switch';
  return html`
    <div class="field ${raw(full ? 'field--full' : '')}" data-field="${field.name}">
      ${field.label ? raw(html`<span class="field__label">${field.label}${field.required ? raw('<span class="req">*</span>') : ''}</span>`) : ''}
      ${raw(fieldControl(field))}
      ${field.help ? raw(html`<span class="field__help">${field.help}</span>`) : ''}
      <span class="field__error"></span>
    </div>
  `;
}

function collectValues(form, fields) {
  const values = {};
  fields.forEach((field) => {
    const node = form.querySelector(`[name="${field.name}"]`);
    if (!node) return;
    if (field.type === 'switch') {
      values[field.name] = node.checked ? 1 : 0;
    } else if (field.type === 'number') {
      values[field.name] = node.value === '' ? null : Number(node.value);
    } else {
      values[field.name] = node.value.trim ? node.value.trim() : node.value;
    }
  });
  return values;
}

function validate(form, fields) {
  let firstBad = null;
  fields.forEach((field) => {
    const wrap = form.querySelector(`[data-field="${field.name}"]`);
    if (!wrap) return;
    const node = form.querySelector(`[name="${field.name}"]`);
    const errorNode = wrap.querySelector('.field__error');
    let message = '';
    const value = node ? node.value.trim() : '';

    if (field.required && !value) message = `请填写${field.label || '该项'}`;
    else if (field.maxlength && value.length > field.maxlength) message = `最多 ${field.maxlength} 个字符`;
    else if (field.type === 'number' && value !== '') {
      const number = Number(value);
      if (Number.isNaN(number)) message = '请填写数字';
      else if (field.min != null && number < field.min) message = `不能小于 ${field.min}`;
      else if (field.max != null && number > field.max) message = `不能大于 ${field.max}`;
    }

    wrap.classList.toggle('has-error', Boolean(message));
    if (errorNode) errorNode.textContent = message;
    if (message && !firstBad) firstBad = node;
  });
  if (firstBad) firstBad.focus();
  return !firstBad;
}

function wireUploads(form) {
  $$('[data-upload]', form).forEach((wrap) => {
    const hidden = $('input[type="hidden"]', wrap);
    const file = $('input[type="file"]', wrap);
    const preview = $('[data-preview]', wrap);
    const clear = $('[data-act="clear"]', wrap);
    const pick = $('[data-act="pick"]', wrap);

    pick.addEventListener('click', () => file.click());
    file.addEventListener('change', async () => {
      const chosen = file.files && file.files[0];
      if (!chosen) return;
      const original = pick.innerHTML;
      pick.innerHTML = html`<span class="spinner"></span><span>上传中</span>`;
      pick.disabled = true;
      try {
        const result = await api.upload(chosen);
        hidden.value = result.url;
        $('[data-name]', preview).textContent = result.original_name || result.filename;
        preview.hidden = false;
        clear.hidden = false;
        toastOk(`已上传：${result.original_name || result.filename}`);
      } catch (error) {
        toastErr(error.message || '上传失败');
        file.value = '';
      } finally {
        pick.disabled = false;
        pick.innerHTML = original;
      }
    });

    clear.addEventListener('click', () => {
      hidden.value = '';
      file.value = '';
      preview.hidden = true;
      clear.hidden = true;
    });
  });
}

/**
 * 通用表单弹窗。
 * fields: [{name,label,type,required,placeholder,help,options,value,full,maxlength,min,max,accept,switchLabel}]
 * onSubmit(values, handle) 可返回 Promise；抛错时保留弹窗并提示。
 */
export function openForm({
  title,
  sub = '',
  fields = [],
  values = {},
  submitText = '保存',
  successMessage = '已保存',
  size = '',
  onSubmit,
  onMount,
  extraFooter = '',
}) {
  const prepared = fields.map((field) => ({ ...field, value: values[field.name] !== undefined ? values[field.name] : field.value }));

  const handle = openModal({
    title,
    sub,
    size,
    body: html`<form class="form-grid" novalidate>${prepared.map((field) => raw(fieldHTML(field)))}</form>`,
    footer: html`
      ${raw(extraFooter)}
      <button class="btn" data-act="cancel">取消</button>
      <div class="spacer"></div>
      <button class="btn btn--primary" data-act="submit">${submitText}</button>
    `,
  });

  const form = $('form', handle.root);
  const submitBtn = $('[data-act="submit"]', handle.root);
  wireUploads(form);
  if (onMount) onMount(handle, form);

  return new Promise((resolve) => {
    let settled = false;

    handle.root.addEventListener('click', (event) => {
      if (event.target.closest('[data-act="cancel"]')) handle.close();
      if (event.target.closest('[data-act="submit"]')) form.requestSubmit();
    });

    form.addEventListener('submit', async (event) => {
      event.preventDefault();
      if (settled) return;
      if (!validate(form, prepared)) {
        toastErr('请检查表单中标红的字段');
        return;
      }
      const payload = collectValues(form, prepared);
      submitBtn.disabled = true;
      const original = submitBtn.innerHTML;
      submitBtn.innerHTML = html`<span class="spinner"></span><span>处理中</span>`;
      try {
        const result = await onSubmit(payload, handle);
        settled = true;
        if (successMessage) toastOk(successMessage);
        handle.close(result);
        resolve(result);
      } catch (error) {
        const message = error instanceof ApiError ? error.message : '操作失败，请稍后重试';
        if (!(error instanceof ApiError)) console.error(error);
        toastErr(message);
        submitBtn.disabled = false;
        submitBtn.innerHTML = original;
      }
    });

    handle.closed.then((result) => {
      if (!settled) resolve(result);
    });
  });
}

/* ============================== 骨架屏 / 空状态 ============================== */

export const skeletonCards = (count = 3, cls = 'skeleton--card') =>
  html`${Array.from({ length: count }, () => raw(html`<div class="skeleton ${raw(cls)}"></div>`))}`;

export const skeletonList = (count = 4) => html`
  <div class="list">
    ${Array.from(
      { length: count },
      () => raw(html`
        <div class="skeleton" style="height:64px;border-radius:16px"></div>
      `)
    )}
  </div>
`;

export const skeletonBento = () => html`
  <div class="bento">
    <div class="bento__status skeleton" style="height:230px;border-radius:28px"></div>
    <div class="bento__summary skeleton" style="height:230px;border-radius:28px"></div>
    <div class="bento__schedule skeleton" style="height:250px;border-radius:28px"></div>
    <div class="bento__exams skeleton" style="height:250px;border-radius:28px"></div>
    <div class="bento__todos skeleton" style="height:250px;border-radius:28px"></div>
    <div class="bento__papers skeleton" style="height:250px;border-radius:28px"></div>
  </div>
`;

export const emptyHTML = ({ iconName = 'inbox', title = '暂无数据', text = '', action = '', actionAct = 'create', actionHref = '', compact = false } = {}) => html`
  <div class="empty ${compact ? 'empty--compact' : ''}">
    <div class="empty__art">${icon(iconName)}</div>
    <div class="empty__title">${title}</div>
    ${text ? html`<p class="empty__text">${text}</p>` : ''}
    ${action
      ? actionHref
        ? html`<a class="btn btn--soft" href="${actionHref}" data-route>${icon('plus')}<span>${action}</span></a>`
        : html`<button class="btn btn--soft" data-act="${actionAct}">${icon('plus')}<span>${action}</span></button>`
      : ''}
  </div>
`;

export const errorHTML = (message, retryAct = 'retry') => html`
  <div class="empty">
    <div class="empty__art" style="background:var(--danger-soft);color:var(--danger);border-color:#f0d5d2">${raw(icon('alert'))}</div>
    <div class="empty__title">加载失败</div>
    <p class="empty__text">${message || '请稍后重试'}</p>
    <button class="btn btn--soft" data-act="${retryAct}">${raw(icon('refresh'))}<span>重新加载</span></button>
  </div>
`;

/* ============================== 小交互 ============================== */

export function ripple(event) {
  const button = event.currentTarget;
  if (!button || button.dataset.noRipple === '1') return;
  const rect = button.getBoundingClientRect();
  const size = Math.max(rect.width, rect.height);
  const node = el('<span class="ripple"></span>');
  node.style.width = `${size}px`;
  node.style.height = `${size}px`;
  node.style.left = `${event.clientX - rect.left - size / 2}px`;
  node.style.top = `${event.clientY - rect.top - size / 2}px`;
  button.appendChild(node);
  setTimeout(() => node.remove(), 560);
}

export const bindRipples = (root = document) => {
  $$('.btn', root).forEach((button) => button.addEventListener('click', ripple));
};

export function tick(node) {
  if (!node) return;
  node.classList.remove('count-tick');
  void node.offsetWidth;
  node.classList.add('count-tick');
}

export function animateNumber(node, to, duration = 700) {
  if (!node) return;
  const from = Number(String(node.textContent).replace(/[^\d.-]/g, '')) || 0;
  if (from === to) return;
  const start = performance.now();
  const step = (now) => {
    const progress = Math.min(1, (now - start) / duration);
    const eased = 1 - Math.pow(1 - progress, 3);
    node.textContent = String(Math.round(from + (to - from) * eased));
    if (progress < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}

/** 圆环进度：设置 stroke-dashoffset */
export function ringSVG({ size = 92, stroke = 8, value = 0, tone = '', label = '', unit = '' } = {}) {
  const radius = (size - stroke) / 2;
  const circumference = 2 * Math.PI * radius;
  const offset = circumference * (1 - Math.max(0, Math.min(100, value)) / 100);
  return html`
    <div class="ring ${raw(tone ? `ring--${tone}` : '')}" style="width:${size}px;height:${size}px">
      <svg width="${size}" height="${size}" viewBox="0 0 ${size} ${size}">
        <circle class="ring__track" cx="${size / 2}" cy="${size / 2}" r="${radius}" fill="none" stroke-width="${stroke}"></circle>
        <circle
          class="ring__value"
          cx="${size / 2}" cy="${size / 2}" r="${radius}" fill="none" stroke-width="${stroke}"
          stroke-dasharray="${circumference.toFixed(1)}"
          stroke-dashoffset="${offset.toFixed(1)}"
        ></circle>
      </svg>
      <div class="ring__label">
        <span class="ring__num">${label}</span>
        ${unit ? raw(html`<span class="ring__unit">${unit}</span>`) : ''}
      </div>
    </div>
  `;
}

/** 阶段节点条：选题 → 开题 → 初稿 → 修改 → 定稿 */
export const STAGES = ['选题', '开题', '初稿', '修改', '定稿'];

export function stepper(currentStage, { small = false } = {}) {
  const currentIndex = STAGES.indexOf(currentStage);
  return html`
    <div class="stepper ${raw(small ? 'stepper--sm' : '')}">
      ${STAGES.map((stage, index) => {
        const done = index < currentIndex;
        const current = index === currentIndex;
        const cls = done ? 'is-done' : current ? 'is-done is-current' : '';
        return raw(html`
          <div class="stepper__node ${raw(cls)}">
            <div class="stepper__dot-row">
              <span class="stepper__dot"></span>
              ${index < STAGES.length - 1 ? raw('<span class="stepper__line"></span>') : ''}
            </div>
            <span class="stepper__label">${stage}</span>
          </div>
        `);
      })}
    </div>
  `;
}

/** 带滑动药丸的分段筛选器 */
export function segmented({ items, active, act = 'filter' }) {
  return html`
    <div class="segmented" data-segmented>
      <span class="segmented__pill"></span>
      ${items.map(
        (item) => raw(html`
          <button class="segmented__item ${raw(item.value === active ? 'is-active' : '')}" data-act="${act}" data-value="${item.value}">
            ${item.label}${item.count != null ? raw(html`<span class="segmented__count">${item.count}</span>`) : ''}
          </button>
        `)
      )}
    </div>
  `;
}

export function syncSegmented(root, active) {  const wrap = root.querySelector('[data-segmented]');
  if (!wrap) return;
  const buttons = $$('.segmented__item', wrap);
  const pill = $('.segmented__pill', wrap);
  let target = null;
  buttons.forEach((button) => {
    const isActive = button.dataset.value === String(active);
    button.classList.toggle('is-active', isActive);
    if (isActive) target = button;
  });
  if (!target || !pill) return;
  pill.style.width = `${target.offsetWidth}px`;
  pill.style.transform = `translateX(${target.offsetLeft - 3}px)`;
}

/* 分段筛选器药丸的定位注册表：共用一个 resize 监听，视图卸载后自动清理 */
const pillRegistry = new Set();
let pillListenerBound = false;

function refreshPills() {
  pillRegistry.forEach((entry) => {
    if (!document.contains(entry.el)) pillRegistry.delete(entry);
    else entry.run();
  });
}

export const bindSegmentPill = (root, active) => {
  const run = () => syncSegmented(root, active);
  pillRegistry.add({ el: root, run });
  if (!pillListenerBound) {
    window.addEventListener('resize', refreshPills, { passive: true });
    pillListenerBound = true;
  }
  requestAnimationFrame(run);
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(run);
};

export { stagger, el, $, $$, html, raw, icon, uid, debounce } from './dom.js';
