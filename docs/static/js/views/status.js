/* views/status.js —— 个人状态卡片（首页顶部使用，可独立复用） */

import { api } from '../core/api.js';
import { html, raw, icon, on } from '../core/dom.js';
import { greeting, relTime } from '../core/format.js';
import { toastErr, toastOk } from '../core/ui.js';

export const STATUS_PRESETS = [
  { type: 'study', label: '正在学习', icon: 'book' },
  { type: 'sleep', label: '睡觉中', icon: 'moon' },
  { type: 'game', label: '打游戏', icon: 'game' },
  { type: 'free', label: '空闲', icon: 'leaf' },
  { type: 'custom', label: '自定义', icon: 'sparkle' },
];

export const TYPE_LABELS = {
  study: '学习',
  sleep: '睡觉',
  game: '游戏',
  free: '空闲',
  custom: '自定义',
  default: '未设置',
};

export const typeIcon = (type) => (STATUS_PRESETS.find((item) => item.type === type) || {}).icon || 'sparkle';

export function statusCardHTML(status, { admin = false } = {}) {
  const type = status && status.is_set ? status.status_type || 'custom' : 'default';
  const text = status && status.is_set ? status.status_text : null;
  const updated = status && status.updated_at;

  return html`
    <section class="card status-card" data-tone="${type}" data-status-card style="padding:var(--sp-6)">
      <div class="status-card__inner">
        <div class="status-card__tile">${raw(icon(typeIcon(type)))}</div>
        <div style="min-width:0;flex:1">
          <div class="status-card__meta">
            <span class="badge badge--tone badge--dot"><span class="live-dot"></span>${text ? TYPE_LABELS[type] || '自定义' : '未设置'}</span>
            ${admin ? '' : html`<span class="small muted">${greeting()}</span>`}
          </div>
          <h2 class="status-card__text ${raw(text ? '' : 'status-card__text--empty')}" data-status-text>
            ${text || '暂无状态'}
          </h2>
          <div class="status-card__time">
            ${raw(icon('clock'))}
            <span data-status-time data-stamp="${updated || ''}">${updated ? `更新于 ${relTime(updated)}` : '还没有设置过状态'}</span>
          </div>
        </div>
        ${admin ? html`<button class="btn btn--sm btn--ghost hide-sm" data-act="status-custom">${raw(icon('edit'))}<span>改状态</span></button>` : ''}
      </div>

      ${admin
        ? html`
            <div class="status-quick">
              ${STATUS_PRESETS.map(
                (preset) => raw(html`
                  <button class="status-quick__btn ${raw(type === preset.type ? 'is-active' : '')}"
                          data-act="status-set" data-type="${preset.type}" data-label="${preset.label}">
                    ${raw(icon(preset.icon))}<span>${preset.label}</span>
                  </button>
                `)
              )}
            </div>

            <div class="status-editor hidden" data-status-editor>
              <input class="input" maxlength="60" placeholder="写点什么，例如：正在赶开题报告，勿扰" data-status-input />
              <button class="btn btn--primary" data-act="status-save">保存</button>
              <button class="btn btn--ghost" data-act="status-cancel">取消</button>
            </div>
          `
        : ''}
    </section>
  `;
}

/** 局部更新卡片内容 + 切换动画 */
function paint(card, status) {
  const type = status && status.is_set ? status.status_type || 'custom' : 'default';
  card.dataset.tone = type;
  card.classList.add('is-switching');
  setTimeout(() => card.classList.remove('is-switching'), 520);

  const textNode = card.querySelector('[data-status-text]');
  const timeNode = card.querySelector('[data-status-time]');
  const tile = card.querySelector('.status-card__tile');
  const badge = card.querySelector('.badge--tone');

  textNode.textContent = status && status.is_set ? status.status_text : '暂无状态';
  textNode.classList.toggle('status-card__text--empty', !(status && status.is_set));
  timeNode.textContent = status && status.updated_at ? `更新于 ${relTime(status.updated_at)}` : '还没有设置过状态';
  timeNode.dataset.stamp = (status && status.updated_at) || '';
  tile.innerHTML = icon(typeIcon(type));
  badge.innerHTML = html`<span class="live-dot"></span>${status && status.is_set ? TYPE_LABELS[type] || '自定义' : '未设置'}`;

  card.querySelectorAll('.status-quick__btn').forEach((button) => {
    button.classList.toggle('is-active', button.dataset.type === type && Boolean(status && status.is_set));
  });
}

/**
 * 绑定状态卡片的交互（仅后台模式可编辑）。
 * @returns {Function} cleanup：清理定时刷新
 */
export function wireStatusCard(card, { onUpdate, admin = false } = {}) {
  if (!card) return () => {};
  if (!admin) {
    // 前台只读：只让「更新于 x 分钟前」自己走动
    const timer = setInterval(() => {
      const node = card.querySelector('[data-status-time]');
      if (!node || !node.dataset.stamp) return;
      node.textContent = `更新于 ${relTime(node.dataset.stamp)}`;
    }, 30000);
    return () => clearInterval(timer);
  }

  const editor = card.querySelector('[data-status-editor]');
  const input = card.querySelector('[data-status-input]');

  const save = async (statusText, statusType) => {
    try {
      const status = await api.put('/status', { status_text: statusText, status_type: statusType });
      paint(card, status);
      toastOk(status.is_set ? `状态已更新为「${status.status_text}」` : '状态已清空');
      if (onUpdate) onUpdate(status);
    } catch (error) {
      toastErr(error.message);
    }
  };

  on(card, 'click', '[data-act="status-set"]', (event, button) => {
    const { type, label } = button.dataset;
    if (type === 'custom') {
      editor.classList.remove('hidden');
      input.value = '';
      input.focus();
      return;
    }
    save(label, type);
  });

  on(card, 'click', '[data-act="status-custom"]', () => {
    editor.classList.toggle('hidden');
    if (!editor.classList.contains('hidden')) {
      input.value = '';
      input.focus();
    }
  });

  on(card, 'click', '[data-act="status-save"]', () => {
    const text = input.value.trim();
    if (!text) {
      toastErr('请输入状态文字，或直接清空以取消');
      input.focus();
      return;
    }
    save(text, 'custom');
    editor.classList.add('hidden');
  });

  on(card, 'click', '[data-act="status-cancel"]', () => editor.classList.add('hidden'));
  input.addEventListener('keydown', (event) => {
    if (event.key === 'Enter') card.querySelector('[data-act="status-save"]').click();
  });

  // 让「更新于 x 分钟前」自己走起来
  const timer = setInterval(() => {
    const node = card.querySelector('[data-status-time]');
    if (!node || !node.dataset.stamp) return;
    node.textContent = `更新于 ${relTime(node.dataset.stamp)}`;
  }, 30000);

  return () => clearInterval(timer);
}
