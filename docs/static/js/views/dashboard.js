/* views/dashboard.js —— 首页仪表盘 */

import { api } from '../core/api.js';
import { $, html, raw, icon, on, courseHue, stagger } from '../core/dom.js';
import { daysShort, daysText, fmtDate, monthDay, relTime, weekdayLabel, greeting } from '../core/format.js';
import {
  bindRipples,
  emptyHTML,
  errorHTML,
  ringSVG,
  skeletonBento,
  stepper,
  STAGES,
} from '../core/ui.js';
import { statusCardHTML, wireStatusCard } from './status.js';

/* ------------------------------ 小组件 ------------------------------ */

const moreLink = (href, text = '查看全部') => html`
  <a class="btn btn--sm btn--ghost" href="${href}" data-route>
    <span>${text}</span>${icon('chevron-right')}
  </a>
`;

const cardHead = ({ iconName, title, sub, action }) => html`
  <div class="card__head card__head--bordered">
    <span class="card__icon">${icon(iconName)}</span>
    <div style="min-width:0">
      <div class="card__title">${title}</div>
      ${sub ? html`<div class="card__sub">${sub}</div>` : ''}
    </div>
    ${action ? html`<div style="margin-left:auto">${action}</div>` : ''}
  </div>
`;

const stageTone = (stage) => `data-stage="${stage}"`;

/* ------------------------------ 各分块 ------------------------------ */

function summaryCard(data) {
  const s = data.summary;
  const tiles = [
    {
      icon: 'calendar',
      label: '今日课程',
      value: `${s.today_course_count} 节`,
      hint: s.current_course ? `正在上《${s.current_course}》` : '今天没有正在上的课',
    },
    {
      icon: 'target',
      label: '最近考试',
      value: s.next_exam_name || '暂无安排',
      hint: s.next_exam_days == null ? '还没有录入待考科目' : daysText(s.next_exam_days),
      wide: true,
    },
    {
      icon: 'check',
      label: '未完成待办',
      value: `${s.pending_todos} 项`,
      hint: data.todos.done ? `已完成 ${data.todos.done} 项` : '还没有完成的',
    },
    {
      icon: 'paper',
      label: '论文进度',
      value: `${s.paper_percent}%`,
      hint: s.paper_total ? `共 ${s.paper_total} 篇` : '还没有论文记录',
    },
  ];

  return html`
    <section class="card summary-card">
      <div class="summary-card__date">
        <span class="summary-card__day mono">${String(new Date().getDate()).padStart(2, '0')}</span>
        <span style="min-width:0">
          <span class="summary-card__month">
            ${monthDay(data.date.iso)} · ${data.date.weekday_label}
            ${data.date.week_label ? html`<span class="badge badge--accent" style="margin-left:6px">${data.date.week_label}</span>` : ''}
          </span>
          <div class="small muted">${greeting()}，今天有 ${s.today_course_count} 节课、${s.pending_todos} 项待办</div>
        </span>
      </div>
      <div class="summary-grid">
        ${tiles.map(
          (tile) => html`
            <div class="summary-tile">
              <span class="summary-tile__head">${icon(tile.icon)}${tile.label}</span>
              <span class="summary-tile__value ${tile.wide ? 'summary-tile__value--text' : 'mono'}">${tile.value}</span>
              ${tile.hint ? html`<span class="summary-tile__hint">${tile.hint}</span>` : ''}
            </div>
          `
        )}
      </div>
    </section>
  `;
}

function railItem(item) {
  return html`
    <div class="rail__item ${item.is_current ? 'is-current' : item.is_past ? 'is-past' : ''}">
      <div class="rail__time"><span class="rail__node"></span>${item.start || ''}–${item.end || ''}</div>
      <div class="rail__card" style="--course-h:${courseHue(item.course)}">
        <div class="rail__course truncate">${item.course}</div>
        <div class="rail__room truncate">${item.room || '教室待定'}</div>
        <div class="rail__room truncate">${item.teacher || ''}</div>
      </div>
    </div>
  `;
}

function scheduleCard(schedule) {
  const items = schedule.items || [];
  const overview = schedule.week_overview || [];
  return html`
    <section class="card card--flush">
      ${cardHead({
        iconName: 'calendar',
        title: '今日课表',
        sub: `${schedule.current_week ? `第 ${schedule.current_week} 周 · ` : ''}${schedule.weekday_label} · 共 ${items.length} 节`,
        action: moreLink('schedule.html'),
      })}
      <div class="card__body">
        ${items.length
          ? html`
              <div class="rail">
                <div class="rail__track"></div>
                <div class="rail__scroll">${items.map((item) => railItem(item))}</div>
              </div>
              <div class="small muted" style="margin-top:2px">
                ${schedule.current_course
                  ? `正在上《${schedule.current_course.course}》· ${schedule.current_course.room || '教室待定'}`
                  : schedule.next_course
                    ? `下一节《${schedule.next_course.course}》${schedule.next_course.start || ''} 开始`
                    : '今天没有更多课程了'}
                ${schedule.skipped_this_week
                  ? `（另有 ${schedule.skipped_this_week} 门课因周次/单双周不上）`
                  : ''}
              </div>
            `
          : emptyHTML({
              iconName: 'calendar',
              title: '今天没有课',
              text: schedule.current_week
                ? `第 ${schedule.current_week} 周今天没排课。`
                : '还没有排课表。',
              compact: true,
            })}

        ${overview.length
          ? html`
              <div class="week-strip">
                <div class="week-strip__head">
                  <span class="eyebrow">本周课程分布</span>
                  <span class="tiny muted">共 ${schedule.week_total || 0} 节</span>
                </div>
                <div class="week-strip__days">
                  ${overview.map(
                    (day) => html`
                      <a class="week-strip__day ${day.week_day === schedule.weekday ? 'is-today' : ''} ${day.count ? '' : 'is-empty'}"
                         href="schedule.html" data-route
                         title="${day.label}：${day.count} 节${day.courses.length ? '（' + day.courses.map((c) => c.course).join('、') + '）' : ''}">
                        <span class="week-strip__label">${day.short}</span>
                        <span class="week-strip__count mono">${day.count || '·'}</span>
                      </a>
                    `
                  )}
                </div>
              </div>
            `
          : ''}
      </div>
    </section>
  `;
}

function examsCard(exams) {
  const nearest = exams.nearest;
  const rest = (exams.items || []).filter((item) => !nearest || item.id !== nearest.id).slice(0, 3);
  const ringValue = nearest ? Math.max(4, Math.min(100, Math.round(((30 - Math.min(nearest.days_left, 30)) / 30) * 100))) : 0;

  return html`
    <section class="card card--flush">
      ${cardHead({
        iconName: 'target',
        title: '最近考试',
        sub: exams.live_count ? `待考 ${exams.live_count} 场` : '暂无待考',
        action: moreLink('exams.html'),
      })}
      <div class="card__body">
        ${nearest
          ? html`
              <div class="exam-hero">
                ${ringSVG({
                  value: ringValue,
                  size: 96,
                  stroke: 9,
                  tone: nearest.days_left <= 3 ? 'warn' : '',
                  label: daysShort(nearest.days_left),
                  unit: nearest.days_left === 0 ? '今天' : '天',
                })}
                <div class="exam-hero__info">
                  <div class="exam-hero__name">${nearest.name}</div>
                  <div class="exam-hero__date">
                    ${nearest.date_display}${nearest.time_display ? ` ${nearest.time_display}` : ''} · ${weekdayLabel(nearest.date)}
                  </div>
                  <div class="badge ${nearest.days_left <= 3 ? 'badge--warn' : 'badge--accent'}" style="margin-top:8px">
                    ${daysText(nearest.days_left)}
                  </div>
                </div>
              </div>
              ${rest.length
                ? html`
                    <div class="exam-mini-list">
                      ${rest.map(
                        (item) => html`
                          <div class="exam-mini ${item.days_left <= 7 ? 'is-soon' : ''}">
                            <span class="exam-mini__days mono">${daysShort(item.days_left)}</span>
                            <span class="exam-mini__name truncate">${item.name}</span>
                            <span class="tiny muted" style="margin-left:auto">${item.date_display}</span>
                          </div>
                        `
                      )}
                    </div>
                  `
                : ''}
            `
          : emptyHTML({
              iconName: 'target',
              title: '暂无考试安排',
              text: '还没有录入待考的科目。',
              compact: true,
            })}
      </div>
    </section>
  `;
}

function todoMini(item) {
  return html`
    <div class="todo-mini">
      <span class="check ${item.done ? 'is-done' : ''}" aria-hidden="true">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M5.5 12.6l4.2 4.2 8.8-9"></path></svg>
      </span>
      <span class="todo-mini__title truncate">${item.title}</span>
      <span class="todo-mini__when">${relTime(item.created_at)}</span>
    </div>
  `;
}

function todosCard(todos) {
  const items = todos.items || [];
  return html`
    <section class="card card--flush" data-todos-card>
      ${cardHead({
        iconName: 'check',
        title: '未完成待办',
        sub: todos.total ? `共 ${todos.total} 项 · 已完成 ${todos.done} 项` : '还没有待办',
        action: moreLink('todos.html'),
      })}
      <div class="card__body">
        <div data-todo-list>
          ${items.length
            ? items.map((item) => todoMini(item))
            : emptyHTML({ iconName: 'check', title: '待办已清空', text: '所有事情都做完了。', compact: true })}
        </div>
      </div>
    </section>
  `;
}

function papersCard(papers) {
  const stats = papers.stats;
  const furthest = [...STAGES].reverse().find((stage) => (stats.by_stage[stage] || 0) > 0) || STAGES[0];

  return html`
    <section class="card card--flush">
      ${cardHead({
        iconName: 'paper',
        title: '论文进度',
        sub: stats.total ? `共 ${stats.total} 篇` : '还没有论文记录',
        action: moreLink('papers.html'),
      })}
      <div class="card__body">
        ${stats.total
          ? html`
              <div class="paper-overview">
                ${ringSVG({ value: stats.overall_percent, size: 104, stroke: 10, label: `${stats.overall_percent}%`, unit: '整体' })}
                <div class="paper-overview__body">
                  <div class="small muted">阶段推进（最远到达 ${furthest}）</div>
                  <div style="margin:10px 0 4px">${stepper(furthest)}</div>
                  <div class="paper-stage-chips">
                    ${STAGES.map(
                      (stage) => html`
                        <span class="stage-chip" ${raw(stageTone(stage))}>
                          ${stage}<span class="stage-chip__n">${stats.by_stage[stage] || 0}</span>
                        </span>
                      `
                    )}
                  </div>
                </div>
              </div>
              ${(papers.items || []).length
                ? html`
                    <div class="divide-y" style="margin-top:16px">
                      ${papers.items.map(
                        (paper) => html`
                          <div class="row" style="padding:10px 0;gap:12px">
                            <span class="stage-tag" ${raw(stageTone(paper.stage))}>${paper.stage}</span>
                            <span class="truncate" style="min-width:0">${paper.topic || '未命名论文'}</span>
                            <span class="tiny muted" style="margin-left:auto;flex-shrink:0">${relTime(paper.updated_at)}</span>
                          </div>
                        `
                      )}
                    </div>
                  `
                : ''}
            `
          : emptyHTML({
              iconName: 'paper',
              title: '还没有论文记录',
              text: '添加论文后，这里会用节点条展示选题 → 定稿的推进情况。',
              compact: true,
            })}
      </div>
    </section>
  `;
}

const NOTICE_LABEL = { text: '文本', preview: '正文预览', file: '附件', link: '链接', image: '图片', markdown: '文档' };const NOTICE_ICON = { text: 'list', preview: 'paper', file: 'clip', link: 'link', image: 'layers', markdown: 'paper' };

function projectsCard(projects) {
  const items = projects.items || [];
  const stats = projects.stats || { total: 0, active: 0, average_progress: 0 };
  const toneOf = (status) => (status === 'done' ? 'ok' : status === 'paused' ? 'warn' : 'accent');

  return html`
    <section class="card card--flush">
      ${cardHead({
        iconName: 'cube',
        title: '在做项目',
        sub: stats.total ? `共 ${stats.total} 个 · 进行中 ${stats.active} 个 · 平均进度 ${stats.average_progress}%` : '还没有项目',
        action: moreLink('projects.html'),
      })}
      <div class="card__body">
        ${items.length
          ? html`
              <div class="mini-grid">
                ${items.map(
                  (item) => html`
                    <article class="project-mini" data-goto="projects.html">
                      <div class="row" style="gap:8px">
                        <span class="badge badge--${raw(toneOf(item.status))}">${item.status_label}</span>
                        <span class="tiny muted mono" style="margin-left:auto">${item.progress}%</span>
                      </div>
                      <div class="project-mini__name">${item.name}</div>
                      <div class="progress progress--thin">
                        <div class="progress__value ${item.status === 'done' ? 'progress__value--ok' : ''}" style="--p:${item.progress}%"></div>
                      </div>
                      <div class="tiny muted">
                        ${item.role ? `${item.role} · ` : ''}${item.due_date ? `截止 ${fmtDate(item.due_date)}` : '未设截止'}
                      </div>
                    </article>
                  `
                )}
              </div>
            `
          : emptyHTML({
              iconName: 'cube',
              title: '还没有项目',
              text: '添加项目后，首页会显示每个项目做到哪了。',
              compact: true,
            })}
      </div>
    </section>
  `;
}

function targetsStrip(targets) {
  const items = targets.items || [];
  const stats = targets.stats || { total: 0 };
  if (!items.length) return '';

  const toneOf = (tier) => (tier === 'reach' ? 'warn' : tier === 'safe' ? 'ok' : 'accent');
  const days = stats.next_exam_days;

  return html`
    <section class="card card--flush">
      <div class="card__body" style="padding:var(--sp-4) var(--sp-5)">
        <div class="target-strip">
          <span class="target-strip__head">
            ${icon('cap')}
            <span>考研目标</span>
            <span class="tiny muted">${stats.total} 所</span>
          </span>
          <div class="target-strip__list">
            ${items.map(
              (item) => html`
                <a class="target-chip" href="targets.html" data-route data-tier="${item.tier}" title="${item.major}${item.city ? ' · ' + item.city : ''}">
                  <span class="badge badge--${raw(toneOf(item.tier))}">${item.tier_label}</span>
                  <span class="target-chip__school">${item.school}</span>
                  <span class="target-chip__major">${item.major}</span>
                </a>
              `
            )}
          </div>
          ${days != null
            ? html`
                <span class="target-strip__days">
                  <span class="mono">${days}</span>
                  <span class="tiny">天后考试</span>
                </span>
              `
            : ''}
          ${moreLink('targets.html', '全部目标')}
        </div>
      </div>
    </section>
  `;
}

function noticesCard(notices) {
  const items = notices.items || [];
  return html`
    <section class="card card--flush">
      ${cardHead({
        iconName: 'bell',
        title: '最新通知',
        sub: notices.total ? `共 ${notices.total} 条 · 置顶 ${notices.pinned_count} 条` : '暂无通知',
        action: moreLink('notifications.html'),
      })}
      <div class="card__body">
        ${items.length
          ? html`<div class="mini-grid">
              ${items.map(
                (notice) => html`
                  <article class="notice ${notice.pinned ? 'is-pinned' : ''}" data-goto="notifications.html">
                    <div class="row" style="gap:8px;flex-wrap:wrap">
                      ${notice.pinned ? html`<span class="badge badge--pin">${icon('pin')}置顶</span>` : ''}
                      <span class="badge ${notice.type === 'preview' ? 'badge--accent' : 'badge--muted'}">
                        ${icon(NOTICE_ICON[notice.type] || 'list')}${NOTICE_LABEL[notice.type] || '通知'}
                      </span>
                    </div>
                    <h3 class="notice__title" style="margin-top:10px">${notice.title}</h3>
                    ${notice.content ? html`<p class="notice__excerpt clamp-2">${notice.content}</p>` : ''}
                    <div class="notice__meta">
                      <span class="notice__time">${icon('clock')}${relTime(notice.created_at)}</span>
                      ${notice.type === 'preview'
                        ? html`<span class="badge badge--muted">${icon('external')}点开看全文</span>`
                        : notice.has_attachment
                          ? html`<span class="badge badge--muted">${icon('clip')}附件</span>`
                          : ''}
                    </div>
                  </article>
                `
              )}
            </div>`
          : emptyHTML({
              iconName: 'bell',
              title: '还没有通知',
              text: '课程变动、材料提交等重要信息会出现在这里。',
              compact: true,
            })}
      </div>
    </section>
  `;
}

/* ------------------------------ 主体 ------------------------------ */

function render(root, data, ctx) {
  root.innerHTML = html`
    <div class="bento">
      <div class="bento__status">${statusCardHTML(data.status)}</div>
      <div class="bento__summary" data-summary>${summaryCard(data)}</div>
      <div class="bento__schedule">${scheduleCard(data.schedule)}</div>
      <div class="bento__exams">${examsCard(data.exams)}</div>
      <div class="bento__todos" data-todos-slot>${todosCard(data.todos)}</div>
      <div class="bento__papers">${papersCard(data.papers)}</div>
      <div class="bento__projects">${projectsCard(data.projects)}</div>
      <div class="bento__notices">${noticesCard(data.notifications)}</div>
      ${data.targets && (data.targets.items || []).length
        ? html`<div class="bento__targets">${targetsStrip(data.targets)}</div>`
        : ''}
    </div>
  `;

  stagger($('.bento', root), 0.8);
  bindRipples(root);

  ctx.timers.push(wireStatusCard($('[data-status-card]', root)));

  // 通知卡片点击后跳转
  on(root, 'click', '[data-goto]', (event, node) => {
    const href = node.dataset.goto;
    const link = root.querySelector(`a[href="${href}"][data-route]`);
    if (link) link.click();
    else window.location.href = href;
  });
}

export async function mount(root) {
  const ctx = { timers: [], data: null };
  const clear = () => {
    ctx.timers.splice(0).forEach((fn) => typeof fn === 'function' && fn());
  };

  const load = async () => {
    clear();
    root.innerHTML = skeletonBento();
    let data;
    try {
      data = await api.get('/dashboard');
    } catch (error) {
      root.innerHTML = errorHTML(error.message);
      on(root, 'click', '[data-act="retry"]', () => load());
      return;
    }
    ctx.data = data;
    render(root, data, ctx);
  };

  await load();
  return clear;
}
