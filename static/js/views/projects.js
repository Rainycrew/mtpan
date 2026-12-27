/* views/projects.js —— 在做项目：状态 + 进度 + 起止时间 */

import { api } from '../core/api.js';
import { $, html, raw, icon, on, stagger, debounce } from '../core/dom.js';
import { fmtDate, relTime } from '../core/format.js';
import {
  bindRipples,
  bindSegmentPill,
  confirmDialog,
  emptyHTML,
  errorHTML,
  openForm,
  openModal,
  ringSVG,
  segmented,
  skeletonCards,
  toastErr,
  toastOk,
} from '../core/ui.js';

const STATUSES = [
  { value: 'active', label: '进行中', tone: 'accent' },
  { value: 'paused', label: '已搁置', tone: 'warn' },
  { value: 'done', label: '已完成', tone: 'ok' },
];

const state = { items: [], status: 'all', keyword: '', stats: null, admin: false };

const statusMeta = (value) => STATUSES.find((item) => item.value === value) || STATUSES[0];

const visible = () =>
  state.items.filter((item) => {
    if (state.status !== 'all' && item.status !== state.status) return false;
    if (state.keyword) {
      const text = `${item.name} ${item.summary || ''} ${item.note || ''} ${item.role || ''}`.toLowerCase();
      if (!text.includes(state.keyword.toLowerCase())) return false;
    }
    return true;
  });

const dueText = (item) => {
  if (!item.due_date) return null;
  if (item.status === 'done') return `完成于 ${fmtDate(item.due_date)}`;
  const days = item.days_left;
  if (days == null) return fmtDate(item.due_date);
  if (days < 0) return `已逾期 ${Math.abs(days)} 天`;
  if (days === 0) return '今天截止';
  return `还剩 ${days} 天`;
};

function cardHTML(item) {
  const meta = statusMeta(item.status);
  const due = dueText(item);
  const overdue = item.status !== 'done' && item.days_left != null && item.days_left < 0;

  return html`
    <article class="project-card" data-id="${item.id}">
      <div class="project-card__top">
        <span class="badge badge--${raw(meta.tone)}">${meta.label}</span>
        ${item.role ? html`<span class="tiny muted truncate">${item.role}</span>` : ''}
        ${state.admin
          ? html`
              <div class="project-card__actions">
                <button class="btn btn--icon btn--sm btn--ghost" data-act="edit" title="编辑">${icon('edit')}</button>
                <button class="btn btn--icon btn--sm btn--ghost" data-act="delete" title="删除">${icon('trash')}</button>
              </div>
            `
          : ''}
      </div>

      <h3 class="project-card__name">${item.name}</h3>
      ${item.summary ? html`<p class="project-card__summary clamp-2">${item.summary}</p>` : ''}

      <div class="project-card__progress">
        <div class="progress ${item.status === 'done' ? 'progress--ok' : ''}">
          <div class="progress__value ${item.status === 'done' ? 'progress__value--ok' : ''}" style="--p:${item.progress}%"></div>
        </div>
        <span class="mono small">${item.progress}%</span>
      </div>

      <div class="project-card__foot">
        ${item.start_date || item.due_date
          ? html`<span class="tiny muted">${item.start_date ? fmtDate(item.start_date) : '未填开始'} → ${item.due_date ? fmtDate(item.due_date) : '未定截止'}</span>`
          : ''}
        ${due ? html`<span class="badge ${overdue ? 'badge--danger' : 'badge--muted'}">${due}</span>` : ''}
        ${item.link
          ? html`<a class="attach" href="${item.link}" target="_blank" rel="noopener" data-act="stop">${icon('external')}<span>链接</span></a>`
          : ''}
        <span class="tiny muted" style="margin-left:auto">更新于 ${relTime(item.updated_at)}</span>
      </div>
    </article>
  `;
}

function statsHTML() {
  const stats = state.stats || { total: 0, average_progress: 0, by_status: {} };
  const byStatus = stats.by_status || {};
  const nearest = state.items
    .filter((item) => item.status !== 'done' && item.days_left != null && item.days_left >= 0)
    .sort((a, b) => a.days_left - b.days_left)[0];

  return html`
    <section class="card card--pad" style="margin-bottom:var(--sp-5)">
      <div class="paper-overview">
        ${ringSVG({ value: stats.average_progress, size: 104, stroke: 10, label: `${stats.average_progress}%`, unit: '平均进度' })}
        <div class="paper-overview__body">
          <div class="card__title">项目概况</div>
          <p class="small muted" style="margin:4px 0 12px">共 ${stats.total} 个项目</p>
          <div class="paper-stats">
            ${STATUSES.map(
              (item) => html`
                <div class="paper-stat">
                  <span class="paper-stat__n">${byStatus[item.value] || 0}</span>
                  <span class="paper-stat__l">${item.label}</span>
                </div>
              `
            )}
          </div>
        </div>
        <div class="paper-overview__body">
          <div class="eyebrow">最近的截止</div>
          ${nearest
            ? html`
                <p style="margin:10px 0 6px;font-weight:600">${nearest.name}</p>
                <p class="small muted">${fmtDate(nearest.due_date)} · ${dueText(nearest)}</p>
              `
            : html`<p class="small muted" style="margin-top:10px">没有快到期的项目</p>`}
        </div>
      </div>
    </section>
  `;
}

function paint(root, { isNewId = null } = {}) {
  const host = $('[data-list]', root);
  const items = visible();

  $('[data-stat]', root).textContent = state.items.length
    ? `共 ${state.items.length} 个项目 · 进行中 ${(state.stats && state.stats.by_status.active) || 0} 个 · 平均进度 ${
        (state.stats && state.stats.average_progress) || 0
      }%`
    : '还没有项目';

  $('[data-stats]', root).innerHTML = String(items.length || state.items.length ? statsHTML() : '');

  const seg = $('[data-segmented]', root);
  if (seg) {
    const byStatus = (state.stats && state.stats.by_status) || {};
    seg.outerHTML = String(
      segmented({
        items: [
          { value: 'all', label: '全部', count: state.items.length },
          ...STATUSES.map((item) => ({ value: item.value, label: item.label, count: byStatus[item.value] || 0 })),
        ],
        active: state.status,
      })
    );
    bindSegmentPill(root, state.status);
  }

  if (!items.length) {
    host.innerHTML = emptyHTML({
      iconName: 'cube',
      title: state.keyword || state.status !== 'all' ? '这个筛选下没有项目' : '还没有项目',
      text:
        state.keyword || state.status !== 'all'
          ? '换个筛选条件看看。'
          : state.admin
            ? '添加项目后，这里会用进度条展示现在做到哪了。'
            : '还没有公开的项目。',
      action: state.admin && !state.keyword && state.status === 'all' ? '添加第一个项目' : '',
      actionAct: 'create',
    });
    return;
  }

  host.innerHTML = html`${items.map((item) => cardHTML(item, item.id === isNewId))}`;
  stagger(host, 0.7);
  bindRipples(host);
}

function formFields(item = {}) {
  return [
    { name: 'name', label: '项目名称', required: true, maxlength: 120, placeholder: '例如：异构图节点分类复现', full: true },
    { name: 'summary', label: '一句话简介', maxlength: 300, placeholder: '这个项目在做什么', full: true },
    {
      name: 'status',
      label: '状态',
      type: 'select',
      options: STATUSES.map((status) => ({ value: status.value, label: status.label })),
      value: item.status || 'active',
    },
    { name: 'progress', label: '进度（%）', type: 'number', min: 0, max: 100, value: item.progress == null ? 0 : item.progress },
    { name: 'role', label: '我的角色', maxlength: 60, placeholder: '例如：负责人 / 核心开发' },
    { name: 'link', label: '相关链接', maxlength: 500, placeholder: 'GitHub / 文档地址' },
    { name: 'start_date', label: '开始日期', type: 'date', value: item.start_date ? String(item.start_date).slice(0, 10) : '' },
    { name: 'due_date', label: '截止日期', type: 'date', value: item.due_date ? String(item.due_date).slice(0, 10) : '' },
    { name: 'note', label: '进展 / 下一步', type: 'textarea', rows: 4, maxlength: 2000, placeholder: '已经做完什么、卡在哪、接下来做什么' },
    { name: 'is_public', label: '可见性', type: 'switch', switchLabel: '在前台展示这个项目', value: item.is_public === 0 ? 0 : 1 },
  ];
}

async function createProject(root) {
  const created = await openForm({
    title: '添加项目',
    sub: '进度会显示成进度条，前台也能看到',
    fields: formFields(),
    submitText: '添加项目',
    successMessage: '项目已添加',
    onSubmit: (values) => api.post('/projects', values),
  });
  if (created) await refresh(root, { isNewId: created.id });
}

async function editProject(root, item) {
  const result = await openForm({
    title: '编辑项目',
    fields: formFields(item),
    values: { ...item, is_public: item.is_public ? 1 : 0 },
    submitText: '保存修改',
    successMessage: '项目已更新',
    extraFooter: html`<button class="btn btn--danger" data-act="delete-project">${icon('trash')}<span>删除</span></button>`,
    onMount: (handle) => {
      $('[data-act="delete-project"]', handle.root).addEventListener('click', async () => {
        const ok = await confirmDialog({
          title: '删除项目',
          message: `确定删除「${item.name}」吗？该操作不可撤销。`,
          confirmText: '删除项目',
        });
        if (!ok) return;
        try {
          await api.del(`/projects/${item.id}`);
          toastOk('项目已删除');
          handle.close('deleted');
        } catch (error) {
          toastErr(error.message);
        }
      });
    },
    onSubmit: (values) => api.put(`/projects/${item.id}`, values),
  });
  if (result) await refresh(root);
}

function openDetail(root, item) {
  const handle = openModal({
    title: item.name,
    sub: `${item.status_label}${item.role ? ' · ' + item.role : ''}`,
    size: 'wide',
    body: html`
      <div class="stack">
        <div class="row" style="gap:12px">
          <div class="progress" style="flex:1"><div class="progress__value" style="--p:${item.progress}%"></div></div>
          <span class="mono small">${item.progress}%</span>
        </div>
        ${item.summary ? html`<p>${item.summary}</p>` : ''}
        <div class="divider"></div>
        <div>
          <div class="eyebrow">进展 / 下一步</div>
          <p style="margin-top:8px;white-space:pre-wrap">${item.note || '还没有填写进展。'}</p>
        </div>
        <div class="row" style="gap:12px;flex-wrap:wrap">
          ${item.start_date ? html`<span class="badge badge--muted">开始 ${fmtDate(item.start_date)}</span>` : ''}
          ${item.due_date ? html`<span class="badge badge--muted">截止 ${fmtDate(item.due_date)} · ${dueText(item) || ''}</span>` : ''}
          ${item.link ? html`<a class="attach" href="${item.link}" target="_blank" rel="noopener">${icon('external')}<span>${item.link}</span></a>` : ''}
        </div>
        <div class="tiny muted">创建于 ${relTime(item.created_at)} · 更新于 ${relTime(item.updated_at)}</div>
      </div>
    `,
    footer: state.admin
      ? html`
          <button class="btn" data-act="edit">${icon('edit')}<span>编辑</span></button>
          <button class="btn btn--danger" data-act="delete">${icon('trash')}<span>删除</span></button>
        `
      : '',
  });

  handle.root.addEventListener('click', async (event) => {
    const button = event.target.closest('[data-act]');
    if (!button) return;
    if (button.dataset.act === 'edit') {
      handle.close();
      editProject(root, item);
    }
    if (button.dataset.act === 'delete') {
      handle.close();
      const ok = await confirmDialog({ title: '删除项目', message: `确定删除「${item.name}」吗？`, confirmText: '删除' });
      if (!ok) return;
      try {
        await api.del(`/projects/${item.id}`);
        toastOk('项目已删除');
        await refresh(root);
      } catch (error) {
        toastErr(error.message);
      }
    }
  });
}

async function refresh(root, options = {}) {
  const host = $('[data-list]', root);
  if (!state.items.length) host.innerHTML = skeletonCards(3);
  try {
    const { items, meta } = await api.list('/projects');
    state.items = items;
    state.stats = meta.stats || null;
    paint(root, options);
  } catch (error) {
    host.innerHTML = errorHTML(error.message);
    on(root, 'click', '[data-act="retry"]', () => refresh(root));
  }
}

function wire(root) {
  on(root, 'click', '[data-act="create"]', () => createProject(root));
  on(root, 'click', '[data-act="refresh"]', () => refresh(root));

  on(root, 'click', '[data-act="filter"]', (event, button) => {
    state.status = button.dataset.value;
    paint(root);
  });

  on(root, 'click', '[data-act="edit"]', (event, button) => {
    event.stopPropagation();
    const item = state.items.find((entry) => String(entry.id) === button.closest('[data-id]').dataset.id);
    if (item) editProject(root, item);
  });

  on(root, 'click', '[data-act="delete"]', async (event, button) => {
    event.stopPropagation();
    const item = state.items.find((entry) => String(entry.id) === button.closest('[data-id]').dataset.id);
    if (!item) return;
    const ok = await confirmDialog({
      title: '删除项目',
      message: `确定删除「${item.name}」吗？该操作不可撤销。`,
      confirmText: '删除',
    });
    if (!ok) return;
    try {
      await api.del(`/projects/${item.id}`);
      toastOk('项目已删除');
      await refresh(root);
    } catch (error) {
      toastErr(error.message);
    }
  });

  on(root, 'click', '[data-act="stop"]', (event) => event.stopPropagation());

  on(root, 'click', '.project-card', (event, card) => {
    if (event.target.closest('[data-act]')) return;
    const item = state.items.find((entry) => String(entry.id) === card.dataset.id);
    if (item) openDetail(root, item);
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
  state.status = 'all';
  state.keyword = '';
  state.stats = null;
  state.admin = admin;

  root.innerHTML = html`
    <div class="view">
      <div class="page-head">
        <div>
          <div class="eyebrow">Projects</div>
          <h1 class="page-head__title">在做项目</h1>
          <p class="page-head__sub" data-stat>正在加载…</p>
        </div>
        ${admin
          ? html`
              <div class="page-head__actions">
                <button class="btn btn--ghost" data-act="refresh">${icon('refresh')}<span class="hide-sm">刷新</span></button>
                <button class="btn btn--primary" data-act="create">${icon('plus')}<span>添加项目</span></button>
              </div>
            `
          : ''}
      </div>

      <div data-stats></div>

      <div class="toolbar">
        <div class="search-wrap">${icon('search')}<input class="input input--search" placeholder="搜索项目 / 角色 / 进展" data-search style="width:250px" /></div>
        <div class="scroll-x">${segmented({ items: [{ value: 'all', label: '全部' }, ...STATUSES.map((s) => ({ value: s.value, label: s.label }))], active: state.status })}</div>
      </div>

      <div class="project-grid" data-list>${skeletonCards(3)}</div>
    </div>
  `;

  bindSegmentPill(root, state.status);
  wire(root);
  await refresh(root);
  return () => {};
}
