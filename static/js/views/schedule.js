/* views/schedule.js —— 课表：按教学周 + 单双周过滤，连堂课合并单元格 */

import { api } from '../core/api.js';
import { $, $$, html, raw, icon, on, stagger, courseHue, debounce } from '../core/dom.js';
import { toastErr, toastOk, emptyHTML, errorHTML, openForm, confirmDialog, segmented, bindSegmentPill } from '../core/ui.js';

const state = {
  items: [],
  meta: { periods: [], weekdays: [], today_weekday: 1, current_period: null, now: '', weeks: [] },
  day: new Date().getDay() === 0 ? 7 : new Date().getDay(),
  week: null,
  weekTouched: false,
  keyword: '',
  admin: false,
};

const dayLabel = (value) => (state.meta.weekdays.find((item) => item.value === Number(value)) || {}).label || `周${value}`;

const periodInfo = (period) => state.meta.periods.find((item) => item.period === Number(period)) || {};

const parityLabel = (parity) => (parity === 'odd' ? '单周' : parity === 'even' ? '双周' : '每周');

/** 某门课在第 N 周是否要上（week 为 null 时不过滤） */
function weekActive(item, week = state.week) {
  if (week == null) return true;
  if (week <= 0) return false;
  if (week < (item.week_from || 1) || week > (item.week_to || 18)) return false;
  const parity = item.week_parity || 'all';
  if (parity === 'all') return true;
  return parity === (week % 2 === 1 ? 'odd' : 'even');
}

const isCurrent = (item) =>
  item.week_day === state.meta.today_weekday &&
  state.meta.current_period != null &&
  item.period <= state.meta.current_period &&
  state.meta.current_period <= item.end_period;

const matches = (item) =>
  !state.keyword || `${item.course} ${item.room || ''} ${item.teacher || ''}`.toLowerCase().includes(state.keyword.toLowerCase());

const activeItems = () => state.items.filter((item) => weekActive(item) && matches(item));

const inactiveItems = () => state.items.filter((item) => !weekActive(item));

const itemAt = (day, period) => activeItems().find((item) => item.week_day === Number(day) && item.period === Number(period));

const countOfDay = (day) => activeItems().filter((item) => item.week_day === Number(day)).length;

/* ------------------------------ 周次栏 ------------------------------ */

function weekBarHTML() {
  const weeks = state.meta.weeks || [];
  const current = state.meta.current_week;
  const shown = state.week;
  const active = activeItems();
  const skipped = inactiveItems();

  return html`
    <div class="week-bar">
      <div class="week-bar__nav">
        <button class="btn btn--icon btn--sm" data-act="week-prev" ${shown == null || shown <= 1 ? 'disabled' : ''} title="上一周">
          ${icon('chevron-left')}
        </button>
        <div class="select-wrap">
          <select class="select" data-week-select>
            <option value="all" ${shown == null ? 'selected' : ''}>不按周次过滤（显示全部 ${state.items.length} 门）</option>
            ${weeks.map(
              (item) => html`
                <option value="${item.week}" ${String(item.week) === String(shown) ? 'selected' : ''}>
                  第 ${item.week} 周 · ${parityLabel(item.parity)}（${item.count} 门）${item.is_current ? ' ← 本周' : ''}
                </option>
              `
            )}
          </select>
        </div>
        <button class="btn btn--icon btn--sm" data-act="week-next" ${!weeks.length || (shown != null && shown >= weeks.length) ? 'disabled' : ''} title="下一周">
          ${icon('chevron-right')}
        </button>
        ${current && String(shown) !== String(current)
          ? html`<button class="btn btn--sm btn--soft" data-act="week-now">回到本周</button>`
          : ''}
      </div>

      <div class="week-bar__info">
        ${shown == null
          ? html`<span class="badge badge--muted">未按周次过滤</span>`
          : html`<span class="badge badge--accent">第 ${shown} 周 · ${parityLabel(shown % 2 === 1 ? 'odd' : 'even')}</span>`}
        <span class="small muted">共 ${active.length} 门课${shown != null ? `（第 ${shown} 周）` : ''}</span>
        ${skipped.length
          ? html`
              <span class="small muted week-bar__skip">
                · 本周不上：${skipped
                  .slice(0, 3)
                  .map((item) => `${item.course}（${item.week_label}）`)
                  .join('、')}${skipped.length > 3 ? ` 等 ${skipped.length} 门` : ''}
              </span>
            `
          : ''}
      </div>
    </div>
  `;
}

/* ------------------------------ 周网格 ------------------------------ */

function courseCard(item) {
  const span = Math.max(1, item.end_period - item.period + 1);
  const extra = [item.room || '教室待定', item.teacher].filter(Boolean).join(' · ');
  return html`
    <div class="sch-course ${isCurrent(item) ? 'is-current' : ''}"
         data-id="${item.id}"
         style="--course-h:${courseHue(item.course)}; grid-row: span ${span}"
         title="${item.course}｜第 ${item.period}-${item.end_period} 节｜${extra}｜${item.week_label}${item.note ? '｜' + item.note : ''}">
      <div class="sch-course__name">${item.course}</div>
      <div class="sch-course__meta truncate">${item.room || '教室待定'}</div>
      <div class="sch-course__meta truncate">${item.teacher || ''}</div>
      ${span > 1 ? html`<div class="sch-course__span">${item.period}-${item.end_period} 节连堂</div>` : ''}
    </div>
  `;
}

function gridHTML() {
  const days = state.meta.weekdays;
  const periods = state.meta.periods;
  const cells = [];

  const starts = new Map();
  const covered = new Set();
  activeItems().forEach((item) => {
    starts.set(`${item.week_day}-${item.period}`, item);
    for (let period = item.period + 1; period <= item.end_period; period += 1) {
      covered.add(`${item.week_day}-${period}`);
    }
  });

  // 本周不上（周次/单双周不匹配）的课，在对应格子里留个淡提示
  const offThisWeek = new Map();
  inactiveItems().forEach((item) => {
    const key = `${item.week_day}-${item.period}`;
    if (!offThisWeek.has(key)) offThisWeek.set(key, item);
  });

  cells.push(html`<div class="sch-grid__corner"></div>`);
  days.forEach((day) => {
    cells.push(html`
      <div class="sch-day ${day.value === state.meta.today_weekday ? 'is-today' : ''}">
        ${day.label}
        <span class="sch-day__sub">${countOfDay(day.value)} 节</span>
      </div>
    `);
  });

  periods.forEach((period) => {
    cells.push(html`
      <div class="sch-period ${period.period === state.meta.current_period ? 'is-current' : ''}">
        <span class="sch-period__n">${period.period}</span>
        <span>${period.start}</span>
      </div>
    `);
    days.forEach((day) => {
      const key = `${day.value}-${period.period}`;
      if (covered.has(key)) return; // 连堂课下面的格子留空，让上面的卡片跨行
      const item = starts.get(key);
      const isNowCell = day.value === state.meta.today_weekday && period.period === state.meta.current_period;
      const off = offThisWeek.get(key);
      if (item) {
        cells.push(courseCard(item));
      } else if (off) {
        cells.push(html`
          <div class="sch-cell sch-cell--off" title="${off.course}｜${off.week_label}｜第 ${state.week} 周不上">
            <span class="sch-cell__off-label">${off.course}</span>
            <span class="sch-cell__off-week">${off.week_label}·本周不上</span>
          </div>
        `);
      } else if (state.admin) {
        cells.push(html`
          <button class="sch-cell ${isNowCell ? 'is-now' : ''}" data-day="${day.value}" data-period="${period.period}"
                  title="${day.label} 第 ${period.period} 节 · 点击添加">
            <span class="sch-cell__add">${icon('plus')}</span>
          </button>
        `);
      } else {
        cells.push(html`<div class="sch-cell ${isNowCell ? 'is-now' : ''}"></div>`);
      }
    });
  });

  return html`<div class="sch-grid">${cells}</div>`;
}

/* ------------------------------ 移动端今日时间轴 ------------------------------ */

function dayTimelineHTML() {
  const items = activeItems()
    .filter((item) => item.week_day === state.day)
    .sort((a, b) => a.period - b.period);

  if (!items.length) {
    return emptyHTML({
      iconName: 'calendar',
      title: `${dayLabel(state.day)}没有课${state.week ? `（第 ${state.week} 周）` : ''}`,
      text: state.admin ? '点击右上角「新增课程」把安排填进来。' : '换一天或换一周看看。',
      action: state.admin ? '新增课程' : '',
      actionAct: 'create',
    });
  }

  const now = state.meta.now;
  return html`
    <div class="day-timeline">
      ${items.map((item) => {
        const info = periodInfo(item.period);
        const last = periodInfo(item.end_period) || info;
        const past = item.week_day === state.meta.today_weekday && last.end && last.end < now;
        return html`
          <div class="day-timeline__item ${isCurrent(item) ? 'is-current' : past ? 'is-past' : ''}" data-id="${item.id}">
            <div class="day-timeline__time">${info.start || ''}<br />${last.end || ''}</div>
            <div class="day-timeline__body" style="--course-h:${courseHue(item.course)}">
              <div class="row" style="gap:8px;flex-wrap:wrap">
                <strong style="font-size:var(--fs-md)">${item.course}</strong>
                <span class="badge badge--muted">第 ${item.period}${item.end_period > item.period ? `-${item.end_period}` : ''} 节</span>
                ${isCurrent(item) ? html`<span class="badge badge--accent">进行中</span>` : ''}
              </div>
              <div class="small muted" style="margin-top:4px">
                ${item.room || '教室待定'}${item.teacher ? ` · ${item.teacher}` : ''} · ${item.week_label}
              </div>
            </div>
          </div>
        `;
      })}
    </div>
  `;
}

/* ------------------------------ 渲染 ------------------------------ */

function paint(root, { animate = true } = {}) {
  const gridHost = $('[data-grid]', root);
  const mobileHost = $('[data-mobile]', root);
  const weekHost = $('[data-week]', root);
  const active = activeItems();

  weekHost.innerHTML = weekBarHTML();

  if (!active.length) {
    gridHost.innerHTML = state.items.length
      ? emptyHTML({
          iconName: 'calendar',
          title: state.week ? `第 ${state.week} 周没有课` : '没有符合条件的课',
          text: state.admin ? '换一周看看，或点击任意格子添加课程。' : '换一周看看。',
        })
      : emptyHTML({
          iconName: 'calendar',
          title: '课表还是空的',
          text: state.admin ? '点任意格子即可添加课程，支持连堂和单双周。' : '还没有排课。',
          action: state.admin ? '新增课程' : '',
          actionAct: 'create',
        });
  } else {
    gridHost.innerHTML = html`<div class="sch-wrap ${raw(animate ? 'sch-views__pane slide-pane' : '')}">${gridHTML()}</div>`;
  }

  mobileHost.innerHTML = html`<div class="${raw(animate ? 'sch-views__pane slide-pane' : '')}">${dayTimelineHTML()}</div>`;

  $('[data-stat]', root).textContent = state.items.length
    ? `共 ${state.items.length} 门课安排${state.meta.current_week ? ` · 当前第 ${state.meta.current_week} 周（${parityLabel(state.meta.current_week_parity)}）` : ''} · 现在 ${state.meta.now || ''}`
    : '还没有课程安排';

  stagger($$('.sch-course', gridHost), 0.5);

  const seg = $('[data-segmented]', root);
  if (seg) {
    seg.outerHTML = String(
      segmented({
        items: state.meta.weekdays.map((day) => ({ value: day.value, label: day.label, count: countOfDay(day.value) })),
        active: state.day,
      })
    );
    bindSegmentPill(root, state.day);
  }
}

/* ------------------------------ 表单（仅后台） ------------------------------ */

function courseFields(overrides = {}) {
  const dayOptions = (state.meta.weekdays.length ? state.meta.weekdays : [1, 2, 3, 4, 5, 6, 7].map((value) => ({ value, label: dayLabel(value) }))).map(
    (day) => ({ value: day.value, label: day.label })
  );
  const periodOptions = (state.meta.periods.length
    ? state.meta.periods
    : Array.from({ length: 12 }, (_, index) => ({ period: index + 1, start: '', end: '' }))
  ).map((period) => ({ value: period.period, label: period.start ? `第 ${period.period} 节 · ${period.start}` : `第 ${period.period} 节` }));

  return [
    { name: 'course', label: '课程名', required: true, maxlength: 80, placeholder: '例如：高等数学CⅠ', full: true },
    { name: 'week_day', label: '星期', type: 'select', options: dayOptions, value: overrides.week_day || state.day },
    { name: 'period', label: '开始节次', type: 'select', options: periodOptions, value: overrides.period || 1 },
    {
      name: 'period_span',
      label: '连堂节数',
      type: 'select',
      options: [1, 2, 3, 4].map((value) => ({ value, label: value === 1 ? '单节' : `连上 ${value} 节` })),
      value: overrides.period_span || 2,
    },
    { name: 'room', label: '教室', maxlength: 80, placeholder: '例如：杭州湾J-107' },
    { name: 'teacher', label: '教师', maxlength: 60, placeholder: '例如：罗少盈' },
    { name: 'week_from', label: '开始周', type: 'number', min: 1, max: 30, value: overrides.week_from || 1 },
    { name: 'week_to', label: '结束周', type: 'number', min: 1, max: 30, value: overrides.week_to || 18 },
    {
      name: 'week_parity',
      label: '单双周',
      type: 'select',
      options: [
        { value: 'all', label: '每周都上' },
        { value: 'odd', label: '只上单周' },
        { value: 'even', label: '只上双周' },
      ],
      value: overrides.week_parity || 'all',
    },
    { name: 'note', label: '备注', maxlength: 200, placeholder: '例如：单周上机、带笔记本', full: true },
  ];
}

async function createCourse(root, preset = {}) {
  const created = await openForm({
    title: '新增课程',
    sub: '同一时间格（含连堂与周次重叠）不能有两门课',
    fields: courseFields(preset),
    submitText: '添加课程',
    successMessage: '课程已添加',
    onSubmit: (values) => api.post('/schedule', values),
  });
  if (created) await refresh(root);
}

async function editCourse(root, item) {
  const result = await openForm({
    title: '编辑课程',
    sub: `${item.weekday_label || dayLabel(item.week_day)} · 第 ${item.period}-${item.end_period} 节 · ${item.week_label}`,
    fields: courseFields(item),
    values: item,
    submitText: '保存修改',
    successMessage: '课程已更新',
    extraFooter: html`<button class="btn btn--danger" data-act="delete-course">${icon('trash')}<span>删除</span></button>`,
    onMount: (handle) => {
      $('[data-act="delete-course"]', handle.root).addEventListener('click', async () => {
        const ok = await confirmDialog({
          title: '删除课程',
          message: `确定删除《${item.course}》吗？该操作不可撤销。`,
          confirmText: '删除课程',
        });
        if (!ok) return;
        try {
          await api.del(`/schedule/${item.id}`);
          toastOk('课程已删除');
          handle.close('deleted');
        } catch (error) {
          toastErr(error.message);
        }
      });
    },
    onSubmit: (values) => api.put(`/schedule/${item.id}`, values),
  });
  if (result) await refresh(root);
}

function openCourseCard(root, id) {
  if (!state.admin) return;
  const item = state.items.find((entry) => String(entry.id) === String(id));
  if (item) editCourse(root, item);
}

/* ------------------------------ 数据 ------------------------------ */

async function refresh(root) {
  try {
    const { items, meta } = await api.list('/schedule');
    state.items = items;
    state.meta = {
      periods: meta.periods || [],
      weekdays: meta.weekdays || [],
      weeks: meta.weeks || [],
      today_weekday: meta.today_weekday || 1,
      current_period: meta.current_period == null ? null : meta.current_period,
      current_week: meta.current_week == null ? null : meta.current_week,
      current_week_parity: meta.current_week_parity,
      now: meta.now || '',
      semester_start: meta.semester_start,
    };
    if (!state.weekTouched) state.week = state.meta.current_week;
    paint(root);
  } catch (error) {
    $('[data-grid]', root).innerHTML = errorHTML(error.message);
    on(root, 'click', '[data-act="retry"]', () => refresh(root));
  }
}

function setWeek(root, week) {
  state.weekTouched = true;
  state.week = week === 'all' || week == null ? null : Number(week);
  paint(root);
}

function stepWeek(root, delta) {
  const weeks = state.meta.weeks || [];
  if (!weeks.length) return;
  const current = state.week == null ? state.meta.current_week || 1 : state.week;
  const next = Math.min(weeks.length, Math.max(1, current + delta));
  setWeek(root, next);
}

function wire(root) {
  on(root, 'click', '[data-act="create"]', () => createCourse(root));
  on(root, 'click', '[data-act="refresh"]', () => refresh(root));

  on(root, 'change', '[data-week-select]', (event, node) => setWeek(root, node.value));
  on(root, 'click', '[data-act="week-prev"]', () => stepWeek(root, -1));
  on(root, 'click', '[data-act="week-next"]', () => stepWeek(root, 1));
  on(root, 'click', '[data-act="week-now"]', () => setWeek(root, state.meta.current_week || null));

  on(root, 'click', '.sch-cell[data-day]', (event, cell) => {
    createCourse(root, { week_day: Number(cell.dataset.day), period: Number(cell.dataset.period) });
  });

  on(root, 'click', '.sch-course', (event, node) => openCourseCard(root, node.dataset.id));
  on(root, 'click', '.day-timeline__body', (event, node) => {
    const wrap = node.closest('[data-id]');
    if (wrap) openCourseCard(root, wrap.dataset.id);
  });

  on(root, 'click', '[data-act="filter"]', (event, button) => {
    state.day = Number(button.dataset.value);
    paint(root);
  });

  const search = $('[data-search]', root);
  search.addEventListener(
    'input',
    debounce(() => {
      state.keyword = search.value.trim();
      paint(root, { animate: false });
    }, 200)
  );
}

export async function mount(root, { admin = false } = {}) {
  state.items = [];
  state.keyword = '';
  state.weekTouched = false;
  state.admin = admin;
  state.day = new Date().getDay() === 0 ? 7 : new Date().getDay();

  root.innerHTML = html`
    <div class="view">
      <div class="page-head">
        <div>
          <div class="eyebrow">Schedule</div>
          <h1 class="page-head__title">课表</h1>
          <p class="page-head__sub" data-stat>正在加载…</p>
        </div>
        ${admin
          ? html`
              <div class="page-head__actions">
                <button class="btn btn--ghost" data-act="refresh">${icon('refresh')}<span class="hide-sm">刷新</span></button>
                <button class="btn btn--primary" data-act="create">${icon('plus')}<span>新增课程</span></button>
              </div>
            `
          : ''}
      </div>

      <div class="toolbar">
        <div class="search-wrap">${icon('search')}<input class="input input--search" placeholder="搜索课程 / 教室 / 老师" data-search style="width:230px" /></div>
        <div class="only-sm scroll-x">${segmented({ items: [], active: state.day })}</div>
      </div>

      <div data-week></div>
      <div data-grid>${emptyHTML({ iconName: 'calendar', title: '正在加载课表', text: '' })}</div>
      <div data-mobile></div>
    </div>
  `;

  wire(root);
  await refresh(root);
  return () => {};
}
