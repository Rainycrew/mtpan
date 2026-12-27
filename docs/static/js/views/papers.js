/* views/papers.js —— 论文进度：瀑布流卡片 + 阶段节点条 */

import { api } from '../core/api.js';
import { $, html, raw, icon, on, stagger, debounce } from '../core/dom.js';
import { relTime, fmtDateTime } from '../core/format.js';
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
  stepper,
  STAGES,
  toastErr,
  toastOk,
} from '../core/ui.js';

const state = { items: [], stage: 'all', keyword: '', stats: null, admin: false };

const stageTone = (stage) => `data-stage="${stage}"`;

const fileName = (url) => {
  const raw = String(url || '').split('/').pop() || '附件';
  try {
    return decodeURIComponent(raw);
  } catch (error) {
    return raw;
  }
};

const visible = () =>
  state.items.filter((item) => {
    if (state.stage !== 'all' && item.stage !== state.stage) return false;
    if (state.keyword) {
      const text = `${item.topic || ''} ${item.direction || ''} ${item.note || ''}`.toLowerCase();
      if (!text.includes(state.keyword.toLowerCase())) return false;
    }
    return true;
  });

function cardHTML(item) {
  return html`
    <article class="paper-card" data-id="${item.id}">
      <div class="paper-card__top">
        <span class="stage-tag" ${raw(stageTone(item.stage))}>${item.stage}</span>
        <span class="paper-card__direction truncate">${item.direction || '未填写方向'}</span>
        ${state.admin
          ? html`
              <div class="paper-card__actions">
                <button class="btn btn--icon btn--sm btn--ghost" data-act="edit" title="编辑">${icon('edit')}</button>
                <button class="btn btn--icon btn--sm btn--ghost" data-act="delete" title="删除">${icon('trash')}</button>
              </div>
            `
          : ''}
      </div>

      <h3 class="paper-card__topic">${item.topic || '未命名论文'}</h3>
      ${item.note ? html`<p class="paper-card__note clamp-2">${item.note}</p>` : ''}

      <div class="paper-card__foot">
        <span class="paper-card__time">${icon('clock')}更新于 ${relTime(item.updated_at)}</span>
        ${item.has_attachment
          ? html`<a class="attach" href="${item.file_url}" target="_blank" rel="noopener" data-act="stop">${icon('clip')}<span>${fileName(item.file_url)}</span></a>`
          : ''}
      </div>

      <div class="paper-card__steps">
        ${stepper(item.stage, { small: true })}
        <div class="row" style="margin-top:8px;gap:8px">
          <div class="progress progress--thin" style="flex:1"><div class="progress__value" style="--p:${item.stage_percent}%"></div></div>
          <span class="tiny mono muted">${item.stage_percent}%</span>
        </div>
      </div>
    </article>
  `;
}

function statsHTML() {
  const stats = state.stats || { total: 0, by_stage: {}, overall_percent: 0 };
  const byStage = stats.by_stage || {};
  const furthest = [...STAGES].reverse().find((stage) => (byStage[stage] || 0) > 0) || STAGES[0];
  const finished = byStage['定稿'] || 0;

  return html`
    <section class="card card--pad" style="margin-bottom:var(--sp-5)">
      <div class="paper-overview">
        ${ringSVG({ value: stats.overall_percent, size: 108, stroke: 10, label: `${stats.overall_percent}%`, unit: '整体进度' })}

        <div class="paper-overview__body">
          <div class="card__title">阶段分布</div>
          <p class="small muted" style="margin:4px 0 12px">共 ${stats.total} 篇论文，按「选题 → 开题 → 初稿 → 修改 → 定稿」推进</p>
          <div class="paper-stats">
            ${STAGES.map(
              (stage) => html`
                <div class="paper-stat">
                  <span class="paper-stat__n" ${raw(stageTone(stage))} style="color:var(--tone)">${byStage[stage] || 0}</span>
                  <span class="paper-stat__l">${stage}</span>
                </div>
              `
            )}
          </div>
        </div>

        <div class="paper-overview__body">
          <div class="eyebrow">阶段推进 · 最远到达 ${furthest}</div>
          <div style="margin:16px 0 20px">${stepper(furthest)}</div>
          <div class="row" style="gap:var(--sp-6);flex-wrap:wrap">
            <div class="metric"><span class="metric__value">${finished}</span><span class="metric__label">已定稿</span></div>
            <div class="metric"><span class="metric__value">${stats.total - finished}</span><span class="metric__label">推进中</span></div>
            <div class="metric"><span class="metric__value">${stats.total}</span><span class="metric__label">论文总数</span></div>
          </div>
        </div>
      </div>
    </section>
  `;
}

function paint(root, { isNewId = null } = {}) {
  const host = $('[data-list]', root);
  const items = visible();

  $('[data-stat]', root).textContent = state.items.length
    ? `共 ${state.items.length} 篇 · 覆盖 ${new Set(state.items.map((item) => item.stage)).size} 个阶段`
    : '还没有论文记录';

  $('[data-stats]', root).innerHTML = String(statsHTML());

  const seg = $('[data-segmented]', root);
  if (seg) {
    const byStage = (state.stats && state.stats.by_stage) || {};
    seg.outerHTML = String(
      segmented({
        items: [{ value: 'all', label: '全部', count: state.items.length }, ...STAGES.map((stage) => ({ value: stage, label: stage, count: byStage[stage] || 0 }))],
        active: state.stage,
      })
    );
    bindSegmentPill(root, state.stage);
  }

  if (!items.length) {
    host.innerHTML = emptyHTML({
      iconName: 'paper',
      title: state.items.length ? '这个阶段还没有论文' : '还没有论文记录',
      text: state.items.length
        ? '换一个阶段看看，或新增一篇论文。'
        : state.admin
          ? '添加论文后，这里会用瀑布流卡片和节点条展示推进情况。'
          : '还没有论文记录。',
      action: state.admin && !state.items.length ? '添加论文' : '',
      actionAct: 'create',
    });
    return;
  }

  host.innerHTML = html`${items.map((item) => cardHTML(item))}`;
  stagger(host, 0.8);
  bindRipples(host);
}

function formFields(item = {}) {
  return [
    { name: 'topic', label: '论文题目', required: true, maxlength: 200, placeholder: '例如：面向小样本的图神经网络节点分类', full: true },
    { name: 'direction', label: '研究方向', maxlength: 80, placeholder: '例如：图机器学习' },
    {
      name: 'stage',
      label: '当前阶段',
      type: 'select',
      options: STAGES.map((stage) => ({ value: stage, label: stage })),
      value: item.stage || STAGES[0],
    },
    { name: 'note', label: '进展 / 备注', type: 'textarea', rows: 4, maxlength: 2000, placeholder: '已完成的部分、遇到的问题、下一步计划…' },
    { name: 'file_url', label: '附件', type: 'upload', accept: '.pdf,.doc,.docx,.tex,.zip,.png,.jpg,.jpeg', help: '可选，可上传初稿、开题报告等文件' },
    { name: 'is_public', label: '可见性', type: 'switch', switchLabel: '在站点中公开展示', value: item.is_public === 0 ? 0 : 1 },
  ];
}

async function createPaper(root) {
  const created = await openForm({
    title: '添加论文',
    sub: '阶段决定首页节点条的推进位置',
    fields: formFields(),
    submitText: '添加论文',
    successMessage: '论文已添加',
    onSubmit: (values) => api.post('/papers', values),
  });
  if (created) await refresh(root, { isNewId: created.id });
}

async function editPaper(root, item) {
  const result = await openForm({
    title: '编辑论文',
    sub: `创建于 ${fmtDateTime(item.created_at)}`,
    fields: formFields(item),
    values: { ...item, is_public: item.is_public ? 1 : 0 },
    submitText: '保存修改',
    successMessage: '论文已更新',
    extraFooter: html`<button class="btn btn--danger" data-act="delete-paper">${icon('trash')}<span>删除</span></button>`,
    onMount: (handle) => {
      $('[data-act="delete-paper"]', handle.root).addEventListener('click', async () => {
        const ok = await confirmDialog({
          title: '删除论文',
          message: `确定删除「${item.topic || '未命名论文'}」吗？该操作不可撤销。`,
          confirmText: '删除论文',
        });
        if (!ok) return;
        try {
          await api.del(`/papers/${item.id}`);
          toastOk('论文已删除');
          handle.close('deleted');
        } catch (error) {
          toastErr(error.message);
        }
      });
    },
    onSubmit: (values) => api.put(`/papers/${item.id}`, values),
  });
  if (result) await refresh(root);
}

function openDetail(root, item) {
  const handle = openModal({
    title: item.topic || '未命名论文',
    sub: `${item.direction || '未填写方向'} · 当前阶段 ${item.stage}`,
    size: 'wide',
    body: html`
      <div class="stack">
        <div>${stepper(item.stage)}</div>
        <div class="row" style="gap:12px">
          <div class="progress" style="flex:1"><div class="progress__value" style="--p:${item.stage_percent}%"></div></div>
          <span class="mono small">${item.stage_percent}%</span>
        </div>
        <div class="divider"></div>
        <div>
          <div class="eyebrow">进展 / 备注</div>
          <p style="margin-top:8px;white-space:pre-wrap">${item.note || '还没有填写备注。'}</p>
        </div>
        ${item.has_attachment
          ? html`<a class="attach" href="${item.file_url}" target="_blank" rel="noopener">${icon('download')}<span>${fileName(item.file_url)}</span></a>`
          : ''}
        <div class="tiny muted">创建于 ${fmtDateTime(item.created_at)} · 更新于 ${fmtDateTime(item.updated_at)}</div>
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
      editPaper(root, item);
    }
    if (button.dataset.act === 'delete') {
      handle.close();
      const ok = await confirmDialog({ title: '删除论文', message: `确定删除「${item.topic}」吗？`, confirmText: '删除' });
      if (!ok) return;
      try {
        await api.del(`/papers/${item.id}`);
        toastOk('论文已删除');
        await refresh(root);
      } catch (error) {
        toastErr(error.message);
      }
    }
  });
  return handle;
}

async function refresh(root, options = {}) {
  const host = $('[data-list]', root);
  if (!state.items.length) host.innerHTML = skeletonCards(3);
  try {
    const { items, meta } = await api.list('/papers');
    state.items = items;
    state.stats = meta.stats || null;
    paint(root, options);
  } catch (error) {
    host.innerHTML = errorHTML(error.message);
    on(root, 'click', '[data-act="retry"]', () => refresh(root));
  }
}

function wire(root) {
  on(root, 'click', '[data-act="create"]', () => createPaper(root));
  on(root, 'click', '[data-act="refresh"]', () => refresh(root));

  on(root, 'click', '[data-act="filter"]', (event, button) => {
    state.stage = button.dataset.value;
    paint(root);
  });

  on(root, 'click', '[data-act="edit"]', (event, button) => {
    event.stopPropagation();
    const item = state.items.find((entry) => String(entry.id) === button.closest('[data-id]').dataset.id);
    if (item) editPaper(root, item);
  });

  on(root, 'click', '[data-act="delete"]', async (event, button) => {
    event.stopPropagation();
    const item = state.items.find((entry) => String(entry.id) === button.closest('[data-id]').dataset.id);
    if (!item) return;
    const ok = await confirmDialog({
      title: '删除论文',
      message: `确定删除「${item.topic || '未命名论文'}」吗？该操作不可撤销。`,
      confirmText: '删除',
    });
    if (!ok) return;
    try {
      await api.del(`/papers/${item.id}`);
      toastOk('论文已删除');
      await refresh(root);
    } catch (error) {
      toastErr(error.message);
    }
  });

  on(root, 'click', '[data-act="stop"]', (event) => event.stopPropagation());

  on(root, 'click', '.paper-card', (event, card) => {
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
  state.stage = 'all';
  state.keyword = '';
  state.stats = null;
  state.admin = admin;

  root.innerHTML = html`
    <div class="view">
      <div class="page-head">
        <div>
          <div class="eyebrow">Papers</div>
          <h1 class="page-head__title">论文进度</h1>
          <p class="page-head__sub" data-stat>正在加载…</p>
        </div>
        ${admin
          ? html`
              <div class="page-head__actions">
                <button class="btn btn--ghost" data-act="refresh">${icon('refresh')}<span class="hide-sm">刷新</span></button>
                <button class="btn btn--primary" data-act="create">${icon('plus')}<span>添加论文</span></button>
              </div>
            `
          : ''}
      </div>

      <div data-stats></div>

      <div class="toolbar">
        <div class="search-wrap">${icon('search')}<input class="input input--search" placeholder="搜索题目 / 方向 / 备注" data-search style="width:250px" /></div>
        <div class="scroll-x">${segmented({ items: [{ value: 'all', label: '全部' }, ...STAGES.map((stage) => ({ value: stage, label: stage }))], active: state.stage })}</div>
      </div>

      <div class="masonry" data-list>${skeletonCards(3)}</div>
    </div>
  `;

  bindSegmentPill(root, state.stage);
  wire(root);
  await refresh(root);
  return () => {};
}
