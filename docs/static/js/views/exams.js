/* views/exams.js —— 考试节点：垂直时间轴 + 倒计时 */

import { api } from '../core/api.js';
import { $, $$, html, icon, on, stagger, debounce } from '../core/dom.js';
import { countdownText, daysShort, daysText, weekdayLabel } from '../core/format.js';
import {
  bindRipples,
  bindSegmentPill,
  confirmDialog,
  emptyHTML,
  errorHTML,
  openForm,
  segmented,
  skeletonList,
  tick,
  toastErr,
  toastOk,
} from '../core/ui.js';

const FILTERS = [
  { value: 'all', label: '全部' },
  { value: 'upcoming', label: '待考' },
  { value: 'past', label: '已过期' },
];

const state = { items: [], scope: 'all', keyword: '', meta: {}, timers: [], admin: false };

const STATE_LABEL = { upcoming: '未开始', ongoing: '进行中', finished: '已完成' };

function stateBadge(item) {
  if (item.state === 'expired') return html`<span class="badge badge--muted">已结束</span>`;
  if (item.state === 'finished') return html`<span class="badge badge--ok">已完成</span>`;
  if (item.state === 'today') return html`<span class="badge badge--danger">就在今天</span>`;
  if (item.days_left <= 3) return html`<span class="badge badge--warn">${daysText(item.days_left)}</span>`;
  return html`<span class="badge badge--accent">${daysText(item.days_left)}</span>`;
}

const visible = () =>
  state.items.filter((item) => {
    if (state.scope === 'upcoming' && ['expired', 'finished'].includes(item.state)) return false;
    if (state.scope === 'past' && !['expired', 'finished'].includes(item.state)) return false;
    if (state.keyword) {
      const text = `${item.name} ${item.note || ''}`.toLowerCase();
      if (!text.includes(state.keyword.toLowerCase())) return false;
    }
    return true;
  });

function nodeHTML(item, isNext) {
  const cls = ['exam-node', item.state === 'expired' || item.state === 'finished' ? 'is-expired' : '', isNext ? 'is-next' : '']
    .filter(Boolean)
    .join(' ');
  const showLive = isNext && item.has_time && item.days_left >= 0;

  return html`
    <div class="timeline__item ${item.state === 'expired' || item.state === 'finished' ? 'is-expired' : isNext ? 'is-next' : ''}">
      <span class="timeline__marker"></span>
      <article class="${cls}" data-id="${item.id}">
        <div class="exam-node__main">
          <div class="exam-node__top">
            <h3 class="exam-node__name">${item.name}</h3>
            ${stateBadge(item)}
            ${item.status === 'ongoing' ? html`<span class="badge badge--muted">${STATE_LABEL[item.status]}</span>` : ''}
            ${state.admin
              ? html`
                  <div class="exam-node__actions">
                    <button class="btn btn--icon btn--sm btn--ghost" data-act="edit" title="编辑">${icon('edit')}</button>
                    <button class="btn btn--icon btn--sm btn--ghost" data-act="delete" title="删除">${icon('trash')}</button>
                  </div>
                `
              : ''}
          </div>

          <div class="exam-node__date">
            <span>${icon('calendar')} ${item.date_display} · ${weekdayLabel(item.date)}${item.time_display ? ` ${item.time_display}` : ''}</span>
            ${showLive ? html`<span class="badge badge--outline" data-live data-target="${item.date}">${icon('clock')}<span data-live-text>计算中…</span></span>` : ''}
          </div>

          ${item.note ? html`<p class="exam-node__note">${item.note}</p>` : ''}
        </div>

        ${item.state === 'expired' || item.state === 'finished'
          ? ''
          : html`
              <div class="exam-node__count">
                <span class="mono" data-days>${daysShort(item.days_left)}</span>
                <span class="exam-node__count-unit">${item.days_left === 0 ? '就是今天' : '天后'}</span>
              </div>
            `}
      </article>
    </div>
  `;
}

function paint(root) {
  const host = $('[data-list]', root);
  const items = visible();
  const live = state.items.filter((item) => !['expired', 'finished'].includes(item.state));
  const next = live[0];

  $('[data-stat]', root).textContent = state.items.length
    ? `共 ${state.items.length} 场考试 · 待考 ${live.length} 场 · 已结束 ${state.items.length - live.length} 场`
    : '还没有考试安排';

  const seg = $('[data-segmented]', root);
  if (seg) {
    seg.outerHTML = String(
      segmented({
        items: FILTERS.map((item) => ({
          ...item,
          count: item.value === 'upcoming' ? live.length : item.value === 'past' ? state.items.length - live.length : state.items.length,
        })),
        active: state.scope,
      })
    );
    bindSegmentPill(root, state.scope);
  }

  if (!items.length) {
    host.innerHTML = emptyHTML({
      iconName: 'target',
      title: state.items.length ? '这个筛选下没有考试' : '还没有考试安排',
      text: state.items.length
        ? '换一个筛选条件看看。'
        : state.admin
          ? '录入考试名称和日期，首页就会按时间从近到远提示倒计时。'
          : '还没有安排考试。',
      action: state.admin && !state.items.length ? '添加考试' : '',
      actionAct: 'create',
    });
    return;
  }

  // 待考在前（由近到远），已结束在后（按时间倒序）
  const ordered = [
    ...items.filter((item) => !['expired', 'finished'].includes(item.state)),
    ...items.filter((item) => ['expired', 'finished'].includes(item.state)).reverse(),
  ];

  host.innerHTML = html`<div class="timeline">${ordered.map((item) => nodeHTML(item, next && item.id === next.id))}</div>`;
  stagger(host, 0.7);
  bindRipples(host);
  // 每次刷新让倒计时数字轻微跳动一下
  $$('[data-days]', root).forEach((node) => tick(node));
  startTicker(root);
}

function startTicker(root) {
  state.timers.splice(0).forEach(clearInterval);
  const liveNodes = root.querySelectorAll('[data-live]');
  if (!liveNodes.length) return;

  const update = () => {
    liveNodes.forEach((node) => {
      const info = countdownText(node.dataset.target, new Date());
      const text = node.querySelector('[data-live-text]');
      if (!info || !text) return;
      text.textContent = info.text;
    });
  };
  update();
  state.timers.push(setInterval(update, 1000));
}

function formFields(item = {}) {
  return [
    { name: 'name', label: '考试名称', required: true, maxlength: 120, placeholder: '例如：随机过程期末', full: true },
    { name: 'date', label: '日期', type: 'date', required: true, value: item.date ? String(item.date).slice(0, 10) : '' },
    { name: 'time', label: '时间（选填）', placeholder: '例如：14:30', maxlength: 5 },
    {
      name: 'status',
      label: '状态',
      type: 'select',
      options: [
        { value: 'upcoming', label: '未开始' },
        { value: 'ongoing', label: '进行中' },
        { value: 'finished', label: '已完成' },
      ],
      value: item.status || 'upcoming',
    },
    { name: 'note', label: '备注', type: 'textarea', rows: 3, maxlength: 500, placeholder: '考场、座位号、可带资料…' },
  ];
}

function toPayload(values) {
  const payload = { ...values };
  delete payload.time;
  if (values.time) payload.date = `${values.date}T${values.time}`;
  return payload;
}

async function createExam(root) {
  const created = await openForm({
    title: '添加考试',
    sub: '按时间从近到远自动排序',
    fields: formFields(),
    submitText: '添加',
    successMessage: '考试已添加',
    onSubmit: (values) => api.post('/exams', toPayload(values)),
  });
  if (created) await refresh(root);
}

async function editExam(root, item) {
  const initial = { ...item, date: String(item.date).slice(0, 10), time: item.time_display || '' };
  const result = await openForm({
    title: '编辑考试',
    fields: formFields(initial),
    values: initial,
    submitText: '保存修改',
    successMessage: '考试已更新',
    extraFooter: html`<button class="btn btn--danger" data-act="delete-exam">${icon('trash')}<span>删除</span></button>`,
    onMount: (handle) => {
      $('[data-act="delete-exam"]', handle.root).addEventListener('click', async () => {
        const ok = await confirmDialog({
          title: '删除考试',
          message: `确定删除「${item.name}」吗？`,
          confirmText: '删除考试',
        });
        if (!ok) return;
        try {
          await api.del(`/exams/${item.id}`);
          toastOk('考试已删除');
          handle.close('deleted');
        } catch (error) {
          toastErr(error.message);
        }
      });
    },
    onSubmit: (values) => api.put(`/exams/${item.id}`, toPayload(values)),
  });
  if (result) await refresh(root);
}

async function refresh(root) {
  const host = $('[data-list]', root);
  if (!state.items.length) host.innerHTML = skeletonList(4);
  try {
    const { items, meta } = await api.list('/exams');
    state.items = items;
    state.meta = meta;
    paint(root);
  } catch (error) {
    host.innerHTML = errorHTML(error.message);
    on(root, 'click', '[data-act="retry"]', () => refresh(root));
  }
}

function wire(root) {
  on(root, 'click', '[data-act="create"]', () => createExam(root));
  on(root, 'click', '[data-act="refresh"]', () => refresh(root));

  on(root, 'click', '[data-act="filter"]', (event, button) => {
    state.scope = button.dataset.value;
    paint(root);
  });

  on(root, 'click', '[data-act="edit"]', (event, button) => {
    const item = state.items.find((entry) => String(entry.id) === button.closest('[data-id]').dataset.id);
    if (item) editExam(root, item);
  });

  on(root, 'click', '[data-act="delete"]', async (event, button) => {
    const item = state.items.find((entry) => String(entry.id) === button.closest('[data-id]').dataset.id);
    if (!item) return;
    const ok = await confirmDialog({ title: '删除考试', message: `确定删除「${item.name}」吗？`, confirmText: '删除' });
    if (!ok) return;
    try {
      await api.del(`/exams/${item.id}`);
      toastOk('考试已删除');
      await refresh(root);
    } catch (error) {
      toastErr(error.message);
    }
  });

  const search = $('[data-search]', root);
  search.addEventListener(
    'input',
    debounce(() => {
      state.keyword = search.value.trim();
      paint(root);
    }, 180)
  );
}

export async function mount(root, { admin = false } = {}) {
  state.items = [];
  state.scope = 'all';
  state.keyword = '';
  state.admin = admin;
  state.timers.splice(0).forEach(clearInterval);

  root.innerHTML = html`
    <div class="view">
      <div class="page-head">
        <div>
          <div class="eyebrow">Exams</div>
          <h1 class="page-head__title">考试节点</h1>
          <p class="page-head__sub" data-stat>正在加载…</p>
        </div>
        ${admin
          ? html`
              <div class="page-head__actions">
                <button class="btn btn--ghost" data-act="refresh">${icon('refresh')}<span class="hide-sm">刷新</span></button>
                <button class="btn btn--primary" data-act="create">${icon('plus')}<span>添加考试</span></button>
              </div>
            `
          : ''}
      </div>

      <div class="toolbar">
        <div class="search-wrap">${icon('search')}<input class="input input--search" placeholder="搜索考试名称或备注" data-search style="width:240px" /></div>
        <div class="scroll-x">${segmented({ items: FILTERS, active: state.scope })}</div>
      </div>

      <div data-list>${skeletonList(4)}</div>
    </div>
  `;

  bindSegmentPill(root, state.scope);
  wire(root);
  await refresh(root);

  return () => state.timers.splice(0).forEach(clearInterval);
}
