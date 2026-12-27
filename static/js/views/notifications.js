/* views/notifications.js —— 通知中心 */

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
  segmented,
  skeletonCards,
  toastErr,
  toastOk,
} from '../core/ui.js';

const FILTERS = [
  { value: 'all', label: '全部' },
  { value: 'pinned', label: '置顶' },
  { value: 'file', label: '带附件' },
];

const TYPE_LABEL = { text: '文本', preview: '正文预览', link: '链接', file: '附件', image: '图片', markdown: '文档' };

const TYPE_ICON = { text: 'list', preview: 'paper', link: 'link', file: 'clip', image: 'layers', markdown: 'paper' };

const IMAGE_EXT = ['png', 'jpg', 'jpeg', 'gif', 'webp', 'svg', 'bmp'];

const fileName = (url) => {
  const base = String(url || '').split('/').pop() || '附件';
  try {
    return decodeURIComponent(base);
  } catch (error) {
    return base;
  }
};

const fileExt = (url) => {
  const clean = String(url || '').split('?')[0].split('#')[0];
  return clean.includes('.') ? clean.split('.').pop().toLowerCase() : '';
};

/** 正文预览：PDF / 图片直接嵌在通知正文里（默认收成"封面"，点一次展开全文） */
function previewHTML(item) {
  const url = item.file_url || '';
  const ext = fileExt(url);
  const isImage = IMAGE_EXT.includes(ext);
  const isPdf = ext === 'pdf';

  return html`
    <div class="notice__preview" data-preview>
      <div class="notice__preview-bar">
        <span class="attach">${icon(isPdf ? 'paper' : 'layers')}<span>${fileName(url)}</span></span>
        <div class="spacer"></div>
        <button class="btn btn--sm btn--ghost" data-act="expand-preview">
          ${icon('chevron-down')}<span data-expand-label>展开全文</span>
        </button>
        <a class="btn btn--sm btn--ghost" href="${url}" target="_blank" rel="noopener">${icon('external')}<span class="hide-sm">新窗口</span></a>
        <a class="btn btn--sm btn--ghost" href="${url}" download>${icon('download')}<span class="hide-sm">下载</span></a>
      </div>
      <div class="notice__preview-body">
        ${isImage
          ? html`<img class="notice__image" src="${url}" alt="${item.title}" loading="lazy" />`
          : isPdf
            ? html`<iframe class="notice__frame" src="${url}#view=FitH" title="${item.title}" loading="lazy"></iframe>`
            : html`<div class="notice__nopreview">${icon('info')}<span>该格式不支持内嵌预览，请下载后查看</span></div>`}
        <span class="notice__preview-fade"></span>
      </div>
    </div>
  `;
}

const state = { items: [], filter: 'all', keyword: '', meta: {}, admin: false };

function toolbar() {
  return html`
    <div class="toolbar">
      <div class="search-wrap">
        ${icon('search')}
        <input class="input input--search" placeholder="搜索标题或内容" data-search style="width:240px" />
      </div>
      <div class="scroll-x">${segmented({ items: FILTERS.map((item) => ({ ...item, count: countOf(item.value) })), active: state.filter })}</div>
      <div class="spacer"></div>
      <button class="btn btn--ghost" data-act="refresh">${icon('refresh')}<span class="hide-sm">刷新</span></button>
      ${state.admin ? html`<button class="btn btn--primary" data-act="create">${icon('plus')}<span>新建通知</span></button>` : ''}
    </div>
  `;
}

function countOf(value) {
  if (value === 'pinned') return state.items.filter((item) => item.pinned).length;
  if (value === 'file') return state.items.filter((item) => item.has_attachment).length;
  return state.items.length;
}

function visibleItems() {
  return state.items.filter((item) => {
    if (state.filter === 'pinned' && !item.pinned) return false;
    if (state.filter === 'file' && !item.has_attachment) return false;
    if (state.keyword) {
      const text = `${item.title} ${item.content || ''}`.toLowerCase();
      if (!text.includes(state.keyword.toLowerCase())) return false;
    }
    return true;
  });
}

const attachmentChip = (item) => {
  if (!item.file_url) return '';
  if (item.type === 'link') {
    return html`<a class="attach" href="${item.file_url}" target="_blank" rel="noopener" title="${item.file_url}">
      ${icon('external')}<span>打开链接</span>
    </a>`;
  }
  return html`<a class="attach" href="${item.file_url}" target="_blank" rel="noopener" title="打开附件">
    ${icon('download')}<span>${fileName(item.file_url)}</span>
  </a>`;
};

function noticeCard(item, isNew = false) {
  const isPreview = item.type === 'preview' && item.file_url;
  const canExpand = Boolean(item.content) && !isPreview;

  return html`
    <article class="notice ${item.pinned ? 'is-pinned' : ''} ${isNew ? 'is-new' : ''}" data-id="${item.id}">
      <div class="notice__head">
        <div style="min-width:0;flex:1">
          <div class="row" style="gap:8px;flex-wrap:wrap">
            ${item.pinned ? html`<span class="badge badge--pin">${icon('pin')}置顶</span>` : ''}
            <span class="badge ${isPreview ? 'badge--accent' : 'badge--muted'}">${icon(TYPE_ICON[item.type] || 'list')}${TYPE_LABEL[item.type] || item.type}</span>
            ${item.has_attachment && !isPreview ? html`<span class="badge badge--accent">${icon('clip')}附件</span>` : ''}
          </div>
          <h3 class="notice__title" style="margin-top:10px" ${canExpand ? raw('data-act="toggle"') : ''}>${item.title}</h3>
        </div>
      </div>

      ${item.content && !isPreview
        ? html`<p class="notice__excerpt ${item.content.length > 60 ? 'clamp-2' : ''}" data-act="toggle">${item.content}</p>`
        : ''}

      ${isPreview ? previewHTML(item) : ''}

      ${canExpand
        ? html`
            <div class="notice__detail"><div>
              <div class="notice__detail-inner">
                ${item.content}
                <div class="tiny muted" style="margin-top:8px">创建时间：${fmtDateTime(item.created_at)}</div>
              </div>
            </div></div>
          `
        : ''}

      <div class="notice__foot">
        <span class="notice__time">${icon('clock')}${relTime(item.created_at)}</span>
        ${item.file_url && !isPreview ? html`<span style="margin-left:auto">${attachmentChip(item)}</span>` : ''}
        ${state.admin
          ? html`
              <div class="notice__actions" style="${item.file_url || isPreview ? '' : 'margin-left:auto'}">
                <button class="btn btn--icon btn--sm btn--ghost" data-act="pin" title="${item.pinned ? '取消置顶' : '置顶'}">${icon('pin')}</button>
                <button class="btn btn--icon btn--sm btn--ghost" data-act="edit" title="编辑">${icon('edit')}</button>
                <button class="btn btn--icon btn--sm btn--ghost" data-act="delete" title="删除">${icon('trash')}</button>
              </div>
            `
          : ''}
      </div>
    </article>
  `;
}

function paint(root, { isNewId = null } = {}) {
  const host = $('[data-list]', root);
  const items = visibleItems();

  $('[data-count]', root).textContent = `共 ${state.items.length} 条通知 · 置顶 ${state.meta.pinned_count || 0} 条`;

  const seg = $('[data-segmented]', root);
  if (seg) {
    seg.outerHTML = String(
      segmented({ items: FILTERS.map((item) => ({ ...item, count: countOf(item.value) })), active: state.filter })
    );
    bindSegmentPill(root, state.filter);
  }

  if (!items.length) {
    host.innerHTML = emptyHTML({
      iconName: 'bell',
      title: state.keyword || state.filter !== 'all' ? '没有符合条件的通知' : '还没有通知',
      text:
        state.keyword || state.filter !== 'all'
          ? '换个筛选条件或清空搜索词再试试。'
          : state.admin
            ? '可以写一条文本通知，也可以把 PDF 整篇嵌进正文里展示。'
            : '还没有发布通知。',
      action: state.admin && !state.keyword && state.filter === 'all' ? '发布第一条通知' : '',
      actionAct: 'create',
    });
    return;
  }

  // 正文预览类通知通栏展示（PDF 才看得清），其余走瀑布流
  const isPreviewItem = (item) => item.type === 'preview' && item.file_url;
  const previews = items.filter(isPreviewItem);
  const others = items.filter((item) => !isPreviewItem(item));

  host.innerHTML = html`
    ${previews.length
      ? html`<div class="notice-stack">${previews.map((item) => noticeCard(item, item.id === isNewId))}</div>`
      : ''}
    ${others.length
      ? html`<div class="masonry">${others.map((item) => noticeCard(item, item.id === isNewId))}</div>`
      : ''}
  `;
  stagger(host, 0.8);
  bindRipples(host);
}

function formFields() {
  return [
    { name: 'title', label: '标题', required: true, maxlength: 120, placeholder: '例如：2026-2027 学年第一学期开题报告提交通知', full: true },
    {
      name: 'type',
      label: '展示方式',
      type: 'select',
      options: [
        { value: 'text', label: '文本正文（自己写内容）' },
        { value: 'preview', label: '正文预览（PDF / 图片直接嵌在正文里）' },
        { value: 'file', label: '附件（给访客下载）' },
        { value: 'link', label: '外链（跳到别的网站）' },
      ],
      value: 'text',
    },
    { name: 'pinned', label: '置顶', type: 'switch', switchLabel: '在通知中心顶部固定展示', value: 0 },
    { name: 'content', label: '正文', type: 'textarea', rows: 5, maxlength: 5000, placeholder: '补充说明、注意事项…' },
    {
      name: 'file_url',
      label: '附件',
      type: 'upload',
      accept: '.pdf,.doc,.docx,.ppt,.pptx,.xls,.xlsx,.zip,.png,.jpg,.jpeg,.gif,.webp',
      help: '可选，支持常见文档与图片，单个文件不超过 10MB',
    },
  ];
}

/** 展示方式切换：选了「正文预览」就藏掉正文（不能既预览又写正文） */
function wireTypeSwitch(handle) {
  const select = handle.root.querySelector('[name="type"]');
  if (!select) return;
  const contentField = handle.root.querySelector('[data-field="content"]');
  const contentInput = handle.root.querySelector('[name="content"]');
  const uploadField = handle.root.querySelector('[data-field="file_url"]');
  const label = uploadField ? uploadField.querySelector('.field__label') : null;
  const help = uploadField ? uploadField.querySelector('.field__help') : null;

  const sync = () => {
    const value = select.value;
    const isPreview = value === 'preview';
    const needsFile = isPreview || value === 'file';

    if (contentField) contentField.classList.toggle('hidden', isPreview);
    if (label) {
      label.innerHTML = needsFile
        ? isPreview
          ? '要内嵌展示的 PDF / 图片<span class="req">*</span>'
          : '附件<span class="req">*</span>'
        : '附件';
    }
    if (help) {
      help.textContent = isPreview
        ? '整篇 PDF 会直接嵌在通知正文里，访客不用下载就能看；选这项就不能再加正文了'
        : value === 'file'
          ? '访客看到的是一个下载按钮'
          : '可选，支持常见文档与图片，单个文件不超过 10MB';
    }
  };

  select.addEventListener('change', () => {
    if (select.value === 'preview' && contentInput) contentInput.value = '';
    sync();
  });
  sync();
}

async function createNotice(root) {
  const created = await openForm({
    title: '新建通知',
    sub: '可以写成正文，也可以把 PDF 整篇嵌在正文里展示',
    fields: formFields(),
    submitText: '发布',
    successMessage: '通知已发布',
    onMount: wireTypeSwitch,
    onSubmit: (values) => api.post('/notifications', values),
  });
  if (created) await refresh(root, created.id);
}

async function editNotice(root, item) {
  const updated = await openForm({
    title: '编辑通知',
    fields: formFields(),
    values: { ...item, pinned: item.pinned ? 1 : 0 },
    submitText: '保存修改',
    successMessage: '通知已更新',
    onMount: wireTypeSwitch,
    onSubmit: (values) => api.put(`/notifications/${item.id}`, values),
  });
  if (updated) await refresh(root, updated.id);
}

async function refresh(root, isNewId = null) {
  const host = $('[data-list]', root);
  if (!state.items.length) host.innerHTML = skeletonCards(4);
  try {
    const items = await api.get('/notifications');
    const previous = state.items.length;
    state.items = items;
    state.meta = { pinned_count: items.filter((item) => item.pinned).length };
    paint(root, { isNewId: previous === 0 && items.length ? null : isNewId });
  } catch (error) {
    host.innerHTML = errorHTML(error.message);
    on(root, 'click', '[data-act="retry"]', () => refresh(root));
  }
}

function wire(root) {
  on(root, 'click', '[data-act="create"]', () => createNotice(root));
  on(root, 'click', '[data-act="refresh"]', () => refresh(root));

  on(root, 'click', '[data-act="filter"]', (event, button) => {
    state.filter = button.dataset.value;
    paint(root);
  });

  const search = $('[data-search]', root);
  search.addEventListener(
    'input',
    debounce(() => {
      state.keyword = search.value.trim();
      paint(root);
    }, 180)
  );

  on(root, 'click', '[data-act="toggle"]', (event, node) => {
    const card = node.closest('.notice');
    if (card) card.classList.toggle('is-open');
  });

  on(root, 'click', '[data-act="expand-preview"]', (event, button) => {
    const wrap = button.closest('[data-preview]');
    if (!wrap) return;
    const expanded = wrap.classList.toggle('is-expanded');
    const label = wrap.querySelector('[data-expand-label]');
    if (label) label.textContent = expanded ? '收起' : '展开全文';
  });

  on(root, 'click', '[data-act="pin"]', async (event, button) => {
    const card = button.closest('.notice');
    const item = state.items.find((entry) => String(entry.id) === card.dataset.id);
    try {
      await api.put(`/notifications/${item.id}/pin`, { pinned: !item.pinned });
      toastOk(item.pinned ? '已取消置顶' : '已置顶');
      await refresh(root);
    } catch (error) {
      toastErr(error.message);
    }
  });

  on(root, 'click', '[data-act="edit"]', (event, button) => {
    const card = button.closest('.notice');
    const item = state.items.find((entry) => String(entry.id) === card.dataset.id);
    editNotice(root, item);
  });

  on(root, 'click', '[data-act="delete"]', async (event, button) => {
    const card = button.closest('.notice');
    const item = state.items.find((entry) => String(entry.id) === card.dataset.id);
    const confirmed = await confirmDialog({
      title: '删除通知',
      message: `确定删除「${item.title}」吗？该操作不可撤销。`,
      confirmText: '删除',
    });
    if (!confirmed) return;
    try {
      await api.del(`/notifications/${item.id}`);
      toastOk('通知已删除');
      await refresh(root);
    } catch (error) {
      toastErr(error.message);
    }
  });
}

export async function mount(root, { admin = false } = {}) {
  state.items = [];
  state.filter = 'all';
  state.keyword = '';
  state.meta = {};
  state.admin = admin;

  root.innerHTML = html`
    <div class="view">
      <div class="page-head">
        <div>
          <div class="eyebrow">Notifications</div>
          <h1 class="page-head__title">通知中心</h1>
          <p class="page-head__sub" data-count>正在加载…</p>
        </div>
      </div>
      ${toolbar()}
      <div data-list><div class="masonry">${skeletonCards(4)}</div></div>    </div>
  `;
  bindSegmentPill(root, state.filter);
  wire(root);
  await refresh(root);
  return () => {};
}
