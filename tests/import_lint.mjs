/**
 * 前端「用了没导入」自检：node tests/import_lint.mjs
 *
 * 这类错误（函数里引用了没导入的变量）语法检查发现不了，只有运行时点一下才炸，
 * 已经踩过两次，所以单独做个小检查器：
 *   1. 收集所有模块导出的名字
 *   2. 逐个文件比对「用到的名字」和「导入/本地声明的名字」
 *   3. 输出用了却没导入的地方（含行号）
 */

import { readFileSync, readdirSync, statSync } from 'node:fs';
import { dirname, resolve, relative } from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = dirname(fileURLToPath(import.meta.url));
const JS_ROOT = resolve(HERE, '..', 'static', 'js');

const files = [];
const walk = (dir) => {
  for (const entry of readdirSync(dir)) {
    const full = resolve(dir, entry);
    if (statSync(full).isDirectory()) walk(full);
    else if (entry.endsWith('.js')) files.push(full);
  }
};
walk(JS_ROOT);

const EXPORT_PATTERNS = [
  /export\s+(?:async\s+)?function\s+([A-Za-z_$][\w$]*)/g,
  /export\s+(?:const|let|var)\s+([A-Za-z_$][\w$]*)/g,
  /export\s+class\s+([A-Za-z_$][\w$]*)/g,
  /export\s*\{([^}]*)\}/g,
];

const exported = new Map(); // 名字 -> 定义所在文件
for (const file of files) {
  const source = readFileSync(file, 'utf8');
  for (const pattern of EXPORT_PATTERNS) {
    pattern.lastIndex = 0;
    let match;
    while ((match = pattern.exec(source))) {
      const chunk = match[1];
      const names = chunk.includes(',') || chunk.includes(' as ')
        ? chunk.split(',').map((part) => part.trim().split(/\s+as\s+/).pop())
        : [chunk.trim()];
      for (const name of names) {
        const clean = String(name || '').replace(/[^\w$]/g, '');
        if (clean && !exported.has(clean)) exported.set(clean, relative(JS_ROOT, file));
      }
    }
  }
}

const PROBLEMS = [];
for (const file of files) {
  const source = readFileSync(file, 'utf8');
  const relativePath = relative(JS_ROOT, file);

  // 收集导入的名字
  const imported = new Set();
  const importPattern = /import\s+(?:([\w$]+)\s*,?\s*)?(?:\{([^}]*)\})?\s*from\s*['"][^'"]+['"]/g;
  let match;
  while ((match = importPattern.exec(source))) {
    if (match[1]) imported.add(match[1]);
    if (match[2]) {
      match[2]
        .split(',')
        .map((part) => part.trim().split(/\s+as\s+/).pop().trim())
        .filter(Boolean)
        .forEach((name) => imported.add(name));
    }
  }
  // 收集本地声明（只看顶层：函数内部的同名局部变量不能算作模块级可用）
  const declared = new Set();
  const declarePattern = /(?:^|\n)(?:export\s+)?(?:async\s+)?(?:function|const|let|var|class)\s+([A-Za-z_$][\w$]*)/g;
  while ((match = declarePattern.exec(source))) declared.add(match[1]);
  // 函数参数与解构（粗略：把常见参数名加进去，避免误报）
  const paramPattern = /(?:function\s*[\w$]*\s*|\)\s*=>\s*|\(\s*)([^(){}]*)/g;
  while ((match = paramPattern.exec(source))) {
    match[1]
      .split(',')
      .map((part) => part.trim().replace(/^\.\.\./, '').split(/[=:]/)[0].trim())
      .filter((name) => /^[A-Za-z_$][\w$]*$/.test(name))
      .forEach((name) => declared.add(name));
  }

  const body = source.replace(/import[^;]+;/g, '').replace(/^\s*export\s*\{[^}]*\};?/gm, '');
  if (process.env.LINT_DEBUG) {
    console.log(`[debug] ${relativePath}`);
    console.log(`        imported=${[...imported].join(',') || '-'}`);
    console.log(`        declared=${[...declared].join(',') || '-'}`);
    console.log(`        exported 命中=${[...exported.keys()].filter((n) => new RegExp('(?<![.\\w$])' + n + '\\s*\\(').test(body)).join(',') || '-'}`);
  }
  for (const [name, definedIn] of exported) {
    if (imported.has(name) || declared.has(name)) continue;
    const usage = new RegExp('(?<![.\\w$])' + name.replace(/\$/g, '\\$') + '\\s*\\(', 'g');
    let hit;
    while ((hit = usage.exec(body))) {
      const line = body.slice(0, hit.index).split('\n').length;
      PROBLEMS.push({
        file: relativePath,
        name,
        definedIn,
        line,
        text: body.split('\n')[line - 1].trim().slice(0, 90),
      });
    }
  }
}

if (!PROBLEMS.length) {
  console.log(`  PASS  没有发现「用了没导入」的符号（共扫描 ${files.length} 个模块，${exported.size} 个导出名）`);
  process.exit(0);
}

console.log(`  发现 ${PROBLEMS.length} 处「用了却没导入」：`);
for (const problem of PROBLEMS) {
  console.log(`  FAIL  ${problem.file}:${problem.line}  使用了 ${problem.name}()（定义在 ${problem.definedIn}）`);
  console.log(`        ${problem.text}`);
}
process.exit(1);
