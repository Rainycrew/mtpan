/* views/todos.js —— 待办清单 */

import { api } from '../core/api.js';
import { $, $$, html, raw, icon, on, stagger, debounce } from '../core/dom.js';
import { relTime } from '../core/format.js';
import {
  bindRipples,
  bindSegmentPill,
  confirmDialog,
  emptyHTML,
  errorHTML,
  openForm,
  segmented,
  skeletonList,
  toastErr,
  toastOk,
} from '../core/ui.js';

const state = { items: [], filter: 'all', keyword: '', counts: { total: 0, done: 0, pending: 0 }, admin: false };

const FILTERS = [
  { value: 'all', label: '全部' },
  { value: 'pending', label: '未完成' },
  { value: 'done', label: '已完成' },
];

const visible = () =>
  state.items.filter((item) => {
    if (state.filter === 'pending' && item.done) return false;
    if (state.filter === 'done' && !item.done) return false;
    if (state.keyword && !item.title.toLowerCase().includes(state.keyword.toLowerCase())) return false;
    return true;
  });

function recount() {
  const done = state.items.filter((item) => item.done).length;
  state.counts = { total: state.items.length, done, pending: state.items.length - done };
}

function rowHTML(item, isNew = false) {
  const checkInner = html`
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round">
      <path d="M5.5 12.6l4.2 4.2 8.8-9"></path>
    </svg>
  `;
  return html`
    <li class="todo-row ${item.done ? 'is-done' : ''} ${isNew ? 'is-new' : ''}" data-id="${item.id}">
      ${state.admin
        ? html`<button class="check ${item.done ? 'is-done' : ''}" data-act="toggle" aria-label="${item.done ? '标记为未完成' : '标记为完成'}">${checkInner}</button>`
        : html`<span class="check ${item.done ? 'is-done' : ''}" aria-hidden="true">${checkInner}</span>`}
      <div style="min-width:0;flex:1">
        <span class="todo-row__title">${item.title}</span>
        <div class="todo-row__meta">
          <span>${item.done ? '已完成' : '创建于'} ${relTime(item.created_at)}</span>
        </div>
      </div>
      ${state.admin
        ? html`
            <div class="todo-row__actions">
              <button class="btn btn--icon btn--sm btn--ghost" data-act="edit" title="编辑">${icon('edit')}</button>
              <button class="btn btn--icon btn--sm btn--ghost" data-act="delete" title="删除">${icon('trash')}</button>
            </div>
          `
        : ''}
    </li>
  `;
}

function paint(root, { isNewId = null, animate = true } = {}) {
  const host = $('[data-list]', root);
  const items = visible();

  $('[data-stat]', root).textContent = state.counts.total
    ? `共 ${state.counts.total} 项 · 未完成 ${state.counts.pending} 项 · 已完成 ${state.counts.done} 项`
    : '还没有待办';

  const seg = $('[data-segmented]', root);
  if (seg) {
    seg.outerHTML = String(
      segmented({
        items: FILTERS.map((item) => ({
          ...item,
          count: item.value === 'all' ? state.counts.total : item.value === 'done' ? state.counts.done : state.counts.pending,
        })),
        active: state.filter,
      })
    );
    bindSegmentPill(root, state.filter);
  }

  const clearBtn = $('[data-act="clear-done"]', root);
  if (clearBtn) clearBtn.classList.toggle('hidden', state.counts.done === 0);

  if (!items.length) {
    host.innerHTML = emptyHTML({
      iconName: 'check',
      title: state.keyword || state.filter !== 'all' ? '这里空空的' : '还没有待办',
      text:
        state.keyword || state.filter !== 'all'
          ? '换个筛选条件，或者回到「全部」看看。'
          : state.admin
            ? '在上方输入框写下要做的事，回车即可添加。'
            : '待办清单还是空的。',
      action: '',
    });
    return;
  }

  host.innerHTML = html`<ul class="list list--narrow ${raw(animate ? 'todo-filters' : '')}">${items.map((item) => rowHTML(item, item.id === isNewId))}</ul>`;
  stagger($$('.todo-row', host), 0.6);
  bindRipples(host);
}

async function refresh(root, options = {}) {
  const host = $('[data-list]', root);
  if (!state.items.length) host.innerHTML = skeletonList(5);
  try {
    const { items, meta } = await api.list('/todos');
    state.items = items;
    state.counts = meta.counts || { total: items.length, done: items.filter((i) => i.done).length, pending: 0 };
    recount();
    paint(root, options);
  } catch (error) {
    host.innerHTML = errorHTML(error.message);
    on(root, 'click', '[data-act="retry"]', () => refresh(root));
  }
}

async function addTodo(root) {
  const input = $('[data-new-todo]', root);
  const title = input.value.trim();
  if (!title) {
    input.focus();
    return;
  }
  try {
    const created = await api.post('/todos', { title });
    state.items.unshift(created);
    recount();
    input.value = '';
    paint(root, { isNewId: created.id });
    toastOk('待办已添加');
  } catch (error) {
    toastErr(error.message);
  }
}

async function toggleTodo(root, item, row) {
  const check = $('.check', row);
  check.classList.toggle('is-done');
  row.classList.toggle('is-done');
  try {
    const updated = await api.post(`/todos/${item.id}/toggle`);
    item.done = updated.done;
    recount();
    row.classList.add('is-just-done');
    setTimeout(() => {
      // 完成后若当前筛选不包含它，则淡出并重绘
      paint(root, { animate: false });
    }, 420);
    if (updated.done) toastOk('已完成，继续保持');
  } catch (error) {
    check.classList.toggle('is-done');
    row.classList.toggle('is-done');
    toastErr(error.message);
  }
}

function formFields(item = {}) {
  return [
    { name: 'title', label: '待办内容', required: true, maxlength: 160, placeholder: '例如：把开题报告发给导师', full: true },
    { name: 'done', label: '状态', type: 'switch', switchLabel: '已完成', value: item.done ? 1 : 0 },
  ];
}

function wire(root) {
  on(root, 'click', '[data-act="add"]', () => addTodo(root));
  on(root, 'keydown', '[data-new-todo]', (event) => {
    if (event.key === 'Enter') addTodo(root);
  });
  on(root, 'click', '[data-act="refresh"]', () => refresh(root));

  on(root, 'click', '[data-act="filter"]', (event, button) => {
    state.filter = button.dataset.value;
    paint(root);
  });

  on(root, 'click', '[data-act="toggle"]', (event, button) => {
    const row = button.closest('.todo-row');
    const item = state.items.find((entry) => String(entry.id) === row.dataset.id);
    if (item) toggleTodo(root, item, row);
  });

  on(root, 'click', '[data-act="edit"]', (event, button) => {
    const row = button.closest('.todo-row');
    const item = state.items.find((entry) => String(entry.id) === row.dataset.id);
    if (!item) return;
    openForm({
      title: '编辑待办',
      fields: formFields(item),
      values: { title: item.title, done: item.done ? 1 : 0 },
      submitText: '保存',
      successMessage: '待办已更新',
      onSubmit: async (values) => {
        await api.put(`/todos/${item.id}`, values);
        await refresh(root, { animate: false });
      },
    });
  });

  on(root, 'click', '[data-act="delete"]', async (event, button) => {
    const row = button.closest('.todo-row');
    const item = state.items.find((entry) => String(entry.id) === row.dataset.id);
    if (!item) return;
    const ok = await confirmDialog({ title: '删除待办', message: `确定删除「${item.title}」吗？`, confirmText: '删除' });
    if (!ok) return;
    try {
      row.classList.add('is-leaving');
      await api.del(`/todos/${item.id}`);
      state.items = state.items.filter((entry) => entry.id !== item.id);
      recount();
      setTimeout(() => paint(root, { animate: false }), 180);
      toastOk('待办已删除');
    } catch (error) {
      row.classList.remove('is-leaving');
      toastErr(error.message);
    }
  });

  on(root, 'click', '[data-act="clear-done"]', async () => {
    const ok = await confirmDialog({
      title: '清除已完成',
      message: `将删除 ${state.counts.done} 条已完成的待办，确定继续吗？`,
      confirmText: '清除',
    });
    if (!ok) return;
    try {
      const result = await api.del('/todos/completed');
      toastOk(`已清除 ${result.removed} 条待办`);
      await refresh(root, { animate: false });
    } catch (error) {
      toastErr(error.message);
    }
  });

  const search = $('[data-search]', root);
  search.addEventListener(
    'input',
    debounce(() => {
      state.keyword = search.value.trim();
      paint(root, { animate: false });
    }, 180)
  );
}

export async function mount(root, { admin = false } = {}) {
  state.items = [];
  state.filter = 'all';
  state.keyword = '';
  state.admin = admin;

  root.innerHTML = html`
    <div class="view">
      <div class="page-head">
        <div>
          <div class="eyebrow">Todos</div>
          <h1 class="page-head__title">待办清单</h1>
          <p class="page-head__sub" data-stat>正在加载…</p>
        </div>
        <div class="page-head__actions">
          ${admin ? html`<button class="btn btn--ghost hidden" data-act="clear-done">${icon('trash')}<span>清除已完成</span></button>` : ''}
          <button class="btn btn--ghost" data-act="refresh">${icon('refresh')}<span class="hide-sm">刷新</span></button>
        </div>
      </div>

      <div class="toolbar">
        <div class="search-wrap">${icon('search')}<input class="input input--search" placeholder="搜索待办" data-search style="width:200px" /></div>
        <div class="scroll-x">${segmented({ items: FILTERS, active: state.filter })}</div>
        <div class="spacer"></div>
        ${admin
          ? html`
              <div class="row" style="gap:8px;flex:1;min-width:260px;max-width:420px">
                <input class="input" placeholder="写下要做的事，回车添加" data-new-todo maxlength="160" />
                <button class="btn btn--primary" data-act="add">${icon('plus')}<span class="hide-sm">添加</span></button>
              </div>
            `
          : ''}
      </div>

      <div data-list>${skeletonList(5)}</div>
    </div>
  `;

  bindSegmentPill(root, state.filter);
  wire(root);
  await refresh(root);
  return () => {};
}
