/* views/index.js —— 视图注册表（单页应用与独立页面共用） */

import * as dashboard from './dashboard.js';
import * as notifications from './notifications.js';
import * as schedule from './schedule.js';
import * as exams from './exams.js';
import * as todos from './todos.js';
import * as papers from './papers.js';
import * as projects from './projects.js';
import * as targets from './targets.js';

export const VIEWS = { dashboard, notifications, schedule, exams, todos, papers, projects, targets };

export const TITLES = {
  dashboard: '仪表盘',
  notifications: '通知中心',
  schedule: '课表',
  exams: '考试节点',
  todos: '待办清单',
  papers: '论文进度',
  projects: '在做项目',
  targets: '考研目标院校',
};

export const ROUTES = {
  '/': 'dashboard',
  '/index.html': 'dashboard',
  '/dashboard': 'dashboard',
  '/dashboard.html': 'dashboard',
  '/notifications': 'notifications',
  '/notifications.html': 'notifications',
  '/schedule': 'schedule',
  '/schedule.html': 'schedule',
  '/exams': 'exams',
  '/exams.html': 'exams',
  '/todos': 'todos',
  '/todos.html': 'todos',
  '/papers': 'papers',
  '/papers.html': 'papers',
  '/projects': 'projects',
  '/projects.html': 'projects',
  '/targets': 'targets',
  '/targets.html': 'targets',
};

export const PATHS = {
  dashboard: '/',
  notifications: '/notifications',
  schedule: '/schedule',
  exams: '/exams',
  todos: '/todos',
  papers: '/papers',
  projects: '/projects',
  targets: '/targets',
};
