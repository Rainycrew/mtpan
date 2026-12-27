/* views/targets.js —— 考研目标院校：学校 + 专业 + 档次 + 倒计时 */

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
  segmented,
  skeletonCards,
  toastErr,
  toastOk,
} from '../core/ui.js';

const TIERS = [
  { value: 'reach', label: '冲刺', tone: 'warn', hint: '分数要求最高，最想去的' },
  { value: 'match', label: '稳妥', tone: 'accent', hint: '和自己水平比较匹配' },
  { value: 'safe', label: '保底', tone: 'ok', hint: '把握比较大的兜底选择' },
];

const state = { items: [], tier: 'all', keyword: '', stats: null, admin: false };

const tierMeta = (value) => TIERS.find((item) => item.value === value) || TIERS[1];

/** 考试倒计时文案 */
function countdown(item) {
  if (!item.exam_date) return null;
  const days = item.days_left;
  if (days == null) return fmtDate(item.exam_date);
  if (days < 0) return `已过去 ${Math.abs(days)} 天`;
  if (days === 0) return '就是今天';
  if (days < 100) return `还有 ${days} 天`;
  if (days < 400) return `还有 ${days} 天 · 约 ${Math.round(days / 30)} 个月`;
  const years = Math.floor(days / 365);
  const months = Math.round((days % 365) / 30);
  return `还有 ${days} 天 · 约 ${years} 年${months ? ` ${months} 个月` : ''}`;
}

const visible = () =>
  state.items.filter((item) => {
    if (state.tier !== 'all' && item.tier !== state.tier) return false;
    if (state.keyword) {
      const text = `${item.school} ${item.major} ${item.city || ''} ${item.note || ''}`.toLowerCase();
      if (!text.includes(state.keyword.toLowerCase())) return false;
    }
    return true;
  });

function cardHTML(item) {
  const meta = tierMeta(item.tier);
  const left = countdown(item);
  return html`
    <article class="target-card" data-id="${item.id}" data-tier="${item.tier}">
      <div class="target-card__top">
        <span class="badge badge--${raw(meta.tone)}">${meta.label}</span>
        ${item.city ? html`<span class="tiny muted truncate">${item.city}</span>` : ''}
        ${state.admin
          ? html`
              <div class="target-card__actions">
                <button class="btn btn--icon btn--sm btn--ghost" data-act="edit" title="编辑">${icon('edit')}</button>
                <button class="btn btn--icon btn--sm btn--ghost" data-act="delete" title="删除">${icon('trash')}</button>
              </div>
            `
          : ''}
      </div>

      <h3 class="target-card__school">${item.school}</h3>
      <div class="target-card__major">${icon('cap')}<span>${item.major}</span></div>

      ${item.note ? html`<p class="target-card__note clamp-3">${item.note}</p>` : ''}

      <div class="target-card__foot">
        ${left
          ? html`<span class="badge badge--outline" title="${fmtDate(item.exam_date)} 考试">${icon('clock')}${left}</span>`
          : ''}
        ${item.link
          ? html`<a class="attach" href="${item.link}" target="_blank" rel="noopener" data-act="stop">${icon('external')}<span>招生简章</span></a>`
          : ''}
        <span class="tiny muted" style="margin-left:auto">更新于 ${relTime(item.updated_at)}</span>
      </div>
    </article>
  `;
}

function statsHTML() {
  const stats = state.stats || { total: 0, by_tier: {} };
  const byTier = stats.by_tier || {};
  return html`
    <section class="card card--pad" style="margin-bottom:var(--sp-5)">
      <div class="paper-overview">
        <div class="target-hero">
          <span class="target-hero__num mono">${stats.next_exam_days == null ? '—' : stats.next_exam_days}</span>
          <span class="target-hero__unit">天后考试</span>
          <span class="tiny muted">${stats.next_exam_date ? fmtDate(stats.next_exam_date) : '还没填考试日期'}</span>
        </div>
        <div class="paper-overview__body">
          <div class="card__title">目标分布</div>
          <p class="small muted" style="margin:4px 0 12px">共 ${stats.total} 所目标院校，按「冲刺 → 稳妥 → 保底」规划</p>
          <div class="paper-stats">
            ${TIERS.map(
              (tier) => html`
                <div class="paper-stat">
                  <span class="paper-stat__n" style="color:var(--${tier.tone === 'warn' ? 'warn' : tier.tone === 'ok' ? 'ok' : 'accent'})">
                    ${byTier[tier.value] || 0}
                  </span>
                  <span class="paper-stat__l">${tier.label}</span>
                </div>
              `
            )}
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
    ? `共 ${state.items.length} 所目标院校 · 冲刺 ${(state.stats && state.stats.by_tier.reach) || 0} · 稳妥 ${
        (state.stats && state.stats.by_tier.match) || 0
      } · 保底 ${(state.stats && state.stats.by_tier.safe) || 0}`
    : '还没有添加目标院校';

  $('[data-stats]', root).innerHTML = String(state.items.length ? statsHTML() : '');

  const seg = $('[data-segmented]', root);
  if (seg) {
    const byTier = (state.stats && state.stats.by_tier) || {};
    seg.outerHTML = String(
      segmented({
        items: [
          { value: 'all', label: '全部', count: state.items.length },
          ...TIERS.map((tier) => ({ value: tier.value, label: tier.label, count: byTier[tier.value] || 0 })),
        ],
        active: state.tier,
      })
    );
    bindSegmentPill(root, state.tier);
  }

  if (!items.length) {
    host.innerHTML = emptyHTML({
      iconName: 'cap',
      title: state.keyword || state.tier !== 'all' ? '这个筛选下没有目标' : '还没有目标院校',
      text:
        state.keyword || state.tier !== 'all'
          ? '换个筛选条件看看。'
          : state.admin
            ? '添加时只要填「学校 + 专业」，其他都可以后面慢慢补。'
            : '还没有公开的目标院校。',
      action: state.admin && !state.keyword && state.tier === 'all' ? '添加第一所目标院校' : '',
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
    { name: 'school', label: '学校', required: true, maxlength: 80, placeholder: '例如：华中科技大学' },
    { name: 'major', label: '专业', required: true, maxlength: 80, placeholder: '例如：计算机科学与技术' },
    {
      name: 'tier',
      label: '档次',
      type: 'select',
      options: TIERS.map((tier) => ({ value: tier.value, label: `${tier.label}（${tier.hint}）` })),
      value: item.tier || 'match',
      full: true,
    },
    { name: 'city', label: '城市', maxlength: 40, placeholder: '例如：武汉' },
    {
      name: 'exam_date',
      label: '考试日期（选填）',
      type: 'date',
      value: item.exam_date ? String(item.exam_date).slice(0, 10) : '',
      help: '大一入学 2026.9 的话，考研通常是 2029 年 12 月（例如 2029-12-22）',
    },
    { name: 'link', label: '招生简章 / 官网链接', maxlength: 500, placeholder: 'https://...' },
    { name: 'note', label: '备注（分数线 / 参考书 / 为什么想去）', type: 'textarea', rows: 4, maxlength: 2000 },
    { name: 'is_public', label: '可见性', type: 'switch', switchLabel: '在前台展示这所目标院校', value: item.is_public === 0 ? 0 : 1 },
  ];
}

async function createTarget(root) {
  const created = await openForm({
    title: '添加目标院校',
    sub: '填学校 + 专业就行，其他可以以后补',
    fields: formFields(),
    submitText: '添加',
    successMessage: '目标院校已添加',
    onSubmit: (values) => api.post('/targets', values),
  });
  if (created) await refresh(root, { isNewId: created.id });
}

async function editTarget(root, item) {
  const result = await openForm({
    title: '编辑目标院校',
    fields: formFields(item),
    values: { ...item, is_public: item.is_public ? 1 : 0 },
    submitText: '保存修改',
    successMessage: '已更新',
    extraFooter: html`<button class="btn btn--danger" data-act="delete-target">${icon('trash')}<span>删除</span></button>`,
    onMount: (handle) => {
      $('[data-act="delete-target"]', handle.root).addEventListener('click', async () => {
        const ok = await confirmDialog({
          title: '删除目标院校',
          message: `确定删除「${item.school} · ${item.major}」吗？`,
          confirmText: '删除',
        });
        if (!ok) return;
        try {
          await api.del(`/targets/${item.id}`);
          toastOk('已删除');
          handle.close('deleted');
        } catch (error) {
          toastErr(error.message);
        }
      });
    },
    onSubmit: (values) => api.put(`/targets/${item.id}`, values),
  });
  if (result) await refresh(root);
}

function openDetail(root, item) {
  const meta = tierMeta(item.tier);
  const left = countdown(item);
  const handle = openModal({
    title: `${item.school} · ${item.major}`,
    sub: `${meta.label}${item.city ? ' · ' + item.city : ''}`,
    size: 'wide',
    body: html`
      <div class="stack">
        <div class="row" style="gap:10px;flex-wrap:wrap">
          <span class="badge badge--${raw(meta.tone)}">${meta.label}</span>
          ${left ? html`<span class="badge badge--outline">${icon('clock')}${left}</span>` : ''}
          ${item.exam_date ? html`<span class="badge badge--muted">考试 ${fmtDate(item.exam_date)}</span>` : ''}
        </div>
        <div class="divider"></div>
        <div>
          <div class="eyebrow">备注</div>
          <p style="margin-top:8px;white-space:pre-wrap">${item.note || '还没有填写备注。'}</p>
        </div>
        ${item.link
          ? html`<a class="attach" href="${item.link}" target="_blank" rel="noopener">${icon('external')}<span>${item.link}</span></a>`
          : ''}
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
      editTarget(root, item);
    }
    if (button.dataset.act === 'delete') {
      handle.close();
      const ok = await confirmDialog({ title: '删除目标院校', message: `确定删除「${item.school}」吗？`, confirmText: '删除' });
      if (!ok) return;
      try {
        await api.del(`/targets/${item.id}`);
        toastOk('已删除');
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
    const { items, meta } = await api.list('/targets');
    state.items = items;
    state.stats = meta.stats || null;
    paint(root, options);
  } catch (error) {
    host.innerHTML = errorHTML(error.message);
    on(root, 'click', '[data-act="retry"]', () => refresh(root));
  }
}

function wire(root) {
  on(root, 'click', '[data-act="create"]', () => createTarget(root));
  on(root, 'click', '[data-act="refresh"]', () => refresh(root));

  on(root, 'click', '[data-act="filter"]', (event, button) => {
    state.tier = button.dataset.value;
    paint(root);
  });

  on(root, 'click', '[data-act="edit"]', (event, button) => {
    event.stopPropagation();
    const item = state.items.find((entry) => String(entry.id) === button.closest('[data-id]').dataset.id);
    if (item) editTarget(root, item);
  });

  on(root, 'click', '[data-act="delete"]', async (event, button) => {
    event.stopPropagation();
    const item = state.items.find((entry) => String(entry.id) === button.closest('[data-id]').dataset.id);
    if (!item) return;
    const ok = await confirmDialog({
      title: '删除目标院校',
      message: `确定删除「${item.school} · ${item.major}」吗？`,
      confirmText: '删除',
    });
    if (!ok) return;
    try {
      await api.del(`/targets/${item.id}`);
      toastOk('已删除');
      await refresh(root);
    } catch (error) {
      toastErr(error.message);
    }
  });

  on(root, 'click', '[data-act="stop"]', (event) => event.stopPropagation());

  on(root, 'click', '.target-card', (event, card) => {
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
  state.tier = 'all';
  state.keyword = '';
  state.stats = null;
  state.admin = admin;

  root.innerHTML = html`
    <div class="view">
      <div class="page-head">
        <div>
          <div class="eyebrow">Targets</div>
          <h1 class="page-head__title">考研目标院校</h1>
          <p class="page-head__sub" data-stat>正在加载…</p>
        </div>
        ${admin
          ? html`
              <div class="page-head__actions">
                <button class="btn btn--ghost" data-act="refresh">${icon('refresh')}<span class="hide-sm">刷新</span></button>
                <button class="btn btn--primary" data-act="create">${icon('plus')}<span>添加目标</span></button>
              </div>
            `
          : ''}
      </div>

      <div data-stats></div>

      <div class="toolbar">
        <div class="search-wrap">${icon('search')}<input class="input input--search" placeholder="搜索学校 / 专业 / 城市" data-search style="width:250px" /></div>
        <div class="scroll-x">${segmented({ items: [{ value: 'all', label: '全部' }, ...TIERS.map((t) => ({ value: t.value, label: t.label }))], active: state.tier })}</div>
      </div>

      <div class="target-grid" data-list>${skeletonCards(3)}</div>
    </div>
  `;

  bindSegmentPill(root, state.tier);
  wire(root);
  await refresh(root);
  return () => {};
}
