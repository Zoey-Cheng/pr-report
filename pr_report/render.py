#!/usr/bin/env python3
"""Generate a self-contained, bilingual (EN | 中文) interactive HTML PR review report.

Pure Python standard library (zero external dependencies). Combines:
  - Executive summary cards (Background / Design / Verification or custom cards)
  - Extensible visual sections (inline SVG diagrams, verification tables, bullet notes)
  - Interactive expandable repository diff tree with live bilingual search, category
    filters, untouched sibling context rows, real +N/-M churn stats, and click-to-preview
    compact unified diffs
  - Fail-closed public-leak scanner (blocks corporate/internal URLs before publishing)
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys
from typing import Any

from .sanitize import scan_text

COLOR_HEX: dict[str, str] = {
    "purple": "#534AB7",
    "blue": "#185FA5",
    "coral": "#993C1D",
    "amber": "#854F0B",
    "pink": "#993556",
    "gray": "#5F5E5A",
}

HTML_TEMPLATE = """<!doctype html>
<html lang="__INIT_LANG__">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description" content="__META_DESC__">
  <title>__PAGE_TITLE__</title>
  <style>
    :root {
      --bg: #FAF9F5;
      --surface: #FFFFFF;
      --surface-alt: #F4F3EE;
      --row-hover: #F6F5F0;
      --border: rgba(11, 11, 11, 0.10);
      --border-strong: rgba(11, 11, 11, 0.18);
      --line: rgba(11, 11, 11, 0.16);
      --text: #1F1E1D;
      --muted: #5F5E5A;
      --subtle: #888780;

      --purple-50: #EEEDFE; --purple-600: #534AB7; --purple-800: #3C3489;
      --blue-50: #E6F1FB;   --blue-600: #185FA5;   --blue-800: #0C447C;
      --coral-50: #FAECE7;  --coral-600: #993C1D;  --coral-800: #712B13;
      --amber-50: #FAEEDA;  --amber-600: #854F0B;  --amber-800: #633806;
      --pink-50: #FBEAF0;   --pink-600: #993556;   --pink-800: #72243E;
      --gray-50: #F1EFE8;   --gray-600: #5F5E5A;   --gray-800: #2C2C2A;
    }
    @media (prefers-color-scheme: dark) {
      :root {
        --bg: #161615;
        --surface: #1F1F1D;
        --surface-alt: #262624;
        --row-hover: #2A2A27;
        --border: rgba(255, 255, 255, 0.10);
        --border-strong: rgba(255, 255, 255, 0.20);
        --line: rgba(255, 255, 255, 0.18);
        --text: #EFEFEF;
        --muted: #A6A49E;
        --subtle: #888780;

        --purple-50: #26215C; --purple-600: #AFA9EC; --purple-800: #EEEDFE;
        --blue-50: #0C447C;   --blue-600: #85B7EB;   --blue-800: #E6F1FB;
        --coral-50: #4A1B0C;  --coral-600: #F0997B;  --coral-800: #FAECE7;
        --amber-50: #412402;  --amber-600: #EF9F27;  --amber-800: #FAEEDA;
        --pink-50: #4B1528;   --pink-600: #ED93B1;   --pink-800: #FBEAF0;
        --gray-50: #2C2C2A;   --gray-600: #B4B2A9;   --gray-800: #F1EFE8;
      }
    }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Noto Sans SC", "Segoe UI", Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.55;
      padding: 24px 16px 48px;
      -webkit-font-smoothing: antialiased;
    }
    a { color: var(--blue-600); text-decoration: none; }
    a:hover { text-decoration: underline; }
    code {
      font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      font-size: 0.88em;
      padding: 1px 5px;
      border-radius: 4px;
      background: var(--gray-50);
      color: var(--text);
    }
    .page {
      max-width: 960px;
      margin: 0 auto;
      display: flex;
      flex-direction: column;
      gap: 18px;
    }

    /* Header */
    .hero {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 18px 20px;
      display: flex;
      flex-direction: column;
      gap: 12px;
    }
    .hero-top {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      flex-wrap: wrap;
    }
    .repo-meta {
      display: flex;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
      font-size: 12.5px;
      color: var(--muted);
    }
    .pr-pill {
      display: inline-flex;
      align-items: center;
      gap: 5px;
      padding: 2px 9px;
      border-radius: 999px;
      background: var(--purple-50);
      color: var(--purple-800);
      border: 1px solid rgba(83, 74, 183, 0.25);
      font-weight: 500;
      font-size: 12px;
    }
    .pr-pill:hover { text-decoration: none; opacity: 0.88; }
    .hero-controls {
      display: flex;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
    }
    .stat-pill {
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 11.5px;
      padding: 2px 8px;
      border-radius: 6px;
      background: var(--gray-50);
      border: 1px solid var(--border);
      color: var(--muted);
      display: inline-flex;
      align-items: center;
      gap: 5px;
    }
    .ch-a { color: var(--blue-600); font-weight: 500; }
    .ch-d { color: var(--coral-600); font-weight: 500; }
    .lang-seg {
      display: inline-flex;
      border: 1px solid var(--border-strong);
      border-radius: 8px;
      overflow: hidden;
      background: var(--surface);
    }
    .lang-seg button {
      font-family: inherit;
      font-size: 12px;
      padding: 4px 10px;
      border: 0;
      background: transparent;
      color: var(--muted);
      cursor: pointer;
      font-weight: 400;
    }
    .lang-seg button:hover { background: var(--gray-50); color: var(--text); }
    .lang-seg button.on { background: var(--gray-800); color: var(--bg); font-weight: 500; }

    .hero-title {
      font-size: 20px;
      font-weight: 500;
      letter-spacing: -0.01em;
      color: var(--text);
      line-height: 1.3;
    }
    .hero-sub {
      font-size: 13.5px;
      color: var(--muted);
      line-height: 1.5;
    }

    /* Inline concise overview inside Hero */
    .hero-overview {
      display: flex;
      flex-direction: column;
      gap: 6px;
      padding-top: 10px;
      border-top: 1px solid var(--border);
    }
    .ho-row {
      display: flex;
      align-items: flex-start;
      gap: 10px;
      font-size: 13px;
      color: var(--muted);
      line-height: 1.5;
    }
    .ho-body { flex: 1; min-width: 0; }
    .ho-list {
      list-style: none;
      display: flex;
      flex-direction: column;
      gap: 2px;
    }
    .ho-list li {
      position: relative;
      padding-left: 12px;
    }
    .ho-list li::before {
      content: "·";
      position: absolute;
      left: 1px;
      color: var(--subtle);
      font-weight: 500;
    }
    .tp-tag {
      font-size: 11px;
      font-weight: 500;
      padding: 1px 8px;
      border-radius: 4px;
      flex-shrink: 0;
      margin-top: 2px;
      min-width: 96px;
      text-align: center;
      background: var(--purple-50);
      color: var(--purple-800);
    }
    .tp-tag.blue { background: var(--blue-50); color: var(--blue-800); }
    .tp-tag.gray { background: var(--gray-50); color: var(--gray-600); }
    .verify-strip {
      display: flex;
      align-items: center;
      gap: 6px;
      flex-wrap: wrap;
      padding-top: 6px;
      font-size: 12px;
      color: var(--muted);
    }
    .vs-label { font-weight: 500; color: var(--text); margin-right: 2px; }
    .vs-chip {
      display: inline-flex;
      align-items: center;
      padding: 1px 8px;
      border-radius: 999px;
      font-size: 11.5px;
      background: var(--surface-alt);
      border: 1px solid var(--border);
      color: var(--text);
    }
    .vs-chip.pass { background: var(--blue-50); color: var(--blue-800); border-color: rgba(24, 95, 165, 0.25); }
    .vs-chip.wip  { background: var(--amber-50); color: var(--amber-800); border-color: rgba(133, 79, 11, 0.25); }
    .vs-chip.fail { background: var(--coral-50); color: var(--coral-800); border-color: rgba(153, 60, 29, 0.25); }

    /* Summary Cards */
    .summary-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
      gap: 12px;
    }
    .card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 14px 16px;
      display: flex;
      flex-direction: column;
      gap: 8px;
    }
    .card-hdr {
      display: flex;
      align-items: center;
      gap: 7px;
      font-size: 13px;
      font-weight: 500;
      color: var(--text);
    }
    .dot {
      width: 8px;
      height: 8px;
      border-radius: 50%;
      display: inline-block;
      flex-shrink: 0;
    }
    .card ul {
      list-style: none;
      display: flex;
      flex-direction: column;
      gap: 6px;
      font-size: 13px;
      color: var(--muted);
    }
    .card li {
      position: relative;
      padding-left: 13px;
    }
    .card li::before {
      content: "·";
      position: absolute;
      left: 2px;
      top: 0;
      color: var(--subtle);
      font-weight: 500;
    }

    /* Section Block */
    .section {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 12px;
      overflow: hidden;
    }
    .sec-hdr {
      display: flex;
      justify-content: space-between;
      align-items: baseline;
      gap: 12px;
      flex-wrap: wrap;
      padding: 12px 16px;
      background: var(--surface-alt);
      border-bottom: 1px solid var(--border);
    }
    .sec-title {
      font-size: 14px;
      font-weight: 500;
      color: var(--text);
    }
    .sec-sub {
      font-size: 12px;
      color: var(--muted);
    }
    .sec-body {
      padding: 14px 16px;
    }

    /* SVG Container */
    .svg-frame {
      width: 100%;
      overflow-x: auto;
      display: flex;
      justify-content: center;
      background: var(--bg);
      border-radius: 8px;
      border: 1px solid var(--border);
      padding: 10px;
    }
    .svg-frame svg {
      max-width: 100%;
      height: auto;
      display: block;
    }
    .svg-caption {
      margin-top: 8px;
      font-size: 12px;
      color: var(--muted);
      text-align: center;
    }

    /* Tables */
    .tbl-wrap { width: 100%; overflow-x: auto; }
    table.rep-tbl {
      width: 100%;
      border-collapse: collapse;
      font-size: 12.8px;
    }
    table.rep-tbl th, table.rep-tbl td {
      text-align: left;
      padding: 8px 10px;
      border-bottom: 1px solid var(--border);
      vertical-align: top;
    }
    table.rep-tbl th {
      font-weight: 500;
      color: var(--muted);
      background: var(--surface-alt);
      font-size: 12px;
    }
    table.rep-tbl tr:last-child td { border-bottom: 0; }
    .status-pill {
      display: inline-flex;
      align-items: center;
      gap: 4px;
      padding: 1px 8px;
      border-radius: 999px;
      font-size: 11.5px;
      font-weight: 500;
      white-space: nowrap;
    }
    .st-pass   { background: var(--blue-50);   color: var(--blue-800);   border: 1px solid rgba(24, 95, 165, 0.25); }
    .st-wip    { background: var(--amber-50);  color: var(--amber-800);  border: 1px solid rgba(133, 79, 11, 0.25); }
    .st-fail   { background: var(--coral-50);  color: var(--coral-800);  border: 1px solid rgba(153, 60, 29, 0.25); }
    .st-info   { background: var(--purple-50); color: var(--purple-800); border: 1px solid rgba(83, 74, 183, 0.25); }
    .st-neutral{ background: var(--gray-50);   color: var(--gray-600);   border: 1px solid var(--border); }

    /* Diff Tree */
    .tree-toolbar {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
      padding: 10px 14px;
      border-bottom: 1px solid var(--border);
      background: var(--surface);
    }
    .filters, .actions { display: flex; align-items: center; gap: 5px; flex-wrap: wrap; }
    .btn {
      font-family: inherit;
      font-size: 12px;
      padding: 4px 10px;
      border-radius: 8px;
      border: 1px solid var(--border);
      background: var(--surface);
      color: var(--text);
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 5px;
      font-weight: 400;
    }
    .btn:hover { background: var(--gray-50); }
    .btn.on { background: var(--gray-800); border-color: var(--gray-800); color: var(--bg); font-weight: 500; }
    .search {
      font-family: inherit;
      font-size: 12px;
      padding: 4px 10px;
      border-radius: 8px;
      width: 176px;
      border: 1px solid var(--border);
      background: var(--bg);
      color: var(--text);
      outline: none;
    }
    .search:focus { border-color: var(--gray-800); background: var(--surface); }
    .tree-body {
      padding: 8px 10px;
      __TREE_SCROLL_CSS__
    }
    .dir-row, .file-row {
      display: grid;
      grid-template-columns: minmax(260px, 370px) 1fr;
      align-items: baseline;
      gap: 12px;
      padding: 6px 8px;
      border-radius: 6px;
      font-size: 12.5px;
      line-height: 1.45;
    }
    @media (max-width: 680px) {
      .dir-row, .file-row { grid-template-columns: 1fr; gap: 2px; }
      .desc-col { padding-left: 22px; font-size: 12px; }
    }
    .dir-row, .file-row.has-diff { cursor: pointer; user-select: none; }
    .dir-row:hover, .file-row:hover { background: var(--row-hover); }
    .name-col { display: flex; align-items: center; gap: 6px; min-width: 0; }
    .guide {
      width: 11px; height: 14px; flex-shrink: 0;
      border-left: 1px dashed var(--line);
      border-bottom: 1px dashed var(--line);
      margin-top: -6px; margin-right: 1px;
    }
    .twisty {
      width: 12px; font-size: 10px; color: var(--muted); text-align: center;
      flex-shrink: 0; transition: transform 0.12s ease;
    }
    .twisty.open { transform: rotate(90deg); }
    .fname {
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
    }
    .dir-name { font-weight: 500; color: var(--text); }
    .file-name { font-weight: 400; color: var(--text); }
    .cnt {
      font-size: 10.5px; padding: 0 6px; border-radius: 999px; flex-shrink: 0;
      background: var(--gray-50); border: 1px solid var(--border); color: var(--muted);
    }
    .churn {
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 10.5px; display: inline-flex; gap: 4px; flex-shrink: 0;
      margin-left: auto; padding-left: 6px;
    }
    .badge {
      font-size: 10.5px; padding: 0 6px; border-radius: 4px; flex-shrink: 0; font-weight: 500;
      background: var(--gray-50); color: var(--gray-600); border: 1px solid var(--border);
    }
    .badge-entry { background: var(--purple-50); color: var(--purple-800); border-color: rgba(83, 74, 183, 0.30); }
    .muted-row .fname, .muted-row .desc-col { color: var(--subtle); font-weight: 400; }
    .desc-col { color: var(--muted); }
    .dir-desc { color: var(--text); font-weight: 500; }
    .children.closed { display: none; }
    .diff-box {
      margin: 2px 8px 8px 28px;
      border: 1px solid var(--border);
      border-radius: 8px;
      background: var(--bg);
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 11px;
      line-height: 1.5;
      max-height: 260px;
      overflow: auto;
      display: none;
    }
    .diff-box.open { display: block; }
    .dl { padding: 0 10px; white-space: pre; }
    .dl-add { background: var(--blue-50); color: var(--blue-800); }
    .dl-del { background: var(--coral-50); color: var(--coral-800); }
    .dl-hunk { background: var(--gray-50); color: var(--muted); font-weight: 500; }
    .empty { padding: 24px; text-align: center; color: var(--muted); font-size: 13px; }
    .tree-foot {
      display: flex; justify-content: space-between; align-items: center;
      gap: 8px; flex-wrap: wrap; padding: 8px 14px;
      background: var(--surface-alt); border-top: 1px solid var(--border);
      font-size: 11.5px; color: var(--muted);
    }
    .lg-row { display: flex; align-items: center; gap: 14px; flex-wrap: wrap; }
    .lg { display: inline-flex; align-items: center; gap: 5px; }

    /* Page Footer */
    .page-foot {
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 8px;
      font-size: 12px;
      color: var(--subtle);
      padding: 4px 4px 0;
    }
  </style>
</head>
<body>
<div class="page" data-capture>
  <header class="hero">
    <div class="hero-top">
      <div class="repo-meta" id="repo-meta"></div>
      <div class="hero-controls">
        <div id="stat-pills" style="display:flex;gap:6px;flex-wrap:wrap"></div>
        <div class="lang-seg" id="lang-seg" style="display:none">
          <button type="button" data-lang="en">EN</button>
          <button type="button" data-lang="zh">中文</button>
        </div>
      </div>
    </div>
    <h1 class="hero-title" id="hero-title"></h1>
    <p class="hero-sub" id="hero-sub" style="display:none"></p>
    <div class="hero-overview" id="thesis-box" style="display:none"></div>
  </header>

  <section class="summary-grid" id="summary-grid" style="display:none"></section>

  <div id="custom-sections" style="display:flex;flex-direction:column;gap:18px"></div>

  <section class="section" id="tree-section" style="display:none">
    <div class="sec-hdr">
      <span class="sec-title" id="tree-title"></span>
      <span class="sec-sub" id="tree-sub"></span>
    </div>
    <div class="tree-toolbar">
      <div class="filters" id="filters"></div>
      <div class="actions">
        <input class="search" id="search" type="search" placeholder="Search files or notes…"/>
        <button class="btn" id="btn-expand" type="button">Expand all</button>
        <button class="btn" id="btn-collapse" type="button">Collapse</button>
      </div>
    </div>
    <div class="tree-body" id="tree"></div>
    <div class="tree-foot">
      <div class="lg-row" id="legend"></div>
      <span id="foot-note"></span>
    </div>
  </section>

  <footer class="page-foot">
    <span id="foot-left"></span>
    <span id="foot-right"></span>
  </footer>
</div>

<script>
const REPORT = __REPORT_JSON__;
const TREE = REPORT.tree || null;
const CAT_COLOR = TREE ? Object.fromEntries(TREE.categories.map(c => [c.id, c.hex])) : {};
const UI = {
  en: {
    all: "All",
    search: "Search files or notes…",
    expand: "Expand all",
    collapse: "Collapse",
    diffTip: "Click to toggle compact diff",
    defaultTreeFoot: "Click any folder or file to expand",
    zeroBadge: "0 diff",
    empty: q => `No files matching "${q}"`,
    filesUnit: n => `${n} file${n === 1 ? "" : "s"}`,
    allReports: "All reports",
    generatedWith: "Generated with",
  },
  zh: {
    all: "全部",
    search: "搜索文件或说明…",
    expand: "全部展开",
    collapse: "收起",
    diffTip: "点击展开 / 收起精简 Diff",
    defaultTreeFoot: "点击目录展开 · 点击文件查看精简 Diff",
    zeroBadge: "0 改",
    empty: q => `没有匹配「${q}」的文件`,
    filesUnit: n => `${n} 文件`,
    allReports: "全部报告",
    generatedWith: "由以下工具生成：",
  },
};

let curLang = REPORT.default_lang === "zh" ? "zh" : "en";
let curFilter = "all";
let curQuery = "";

function t(v) {
  if (v && typeof v === "object") return String(v[curLang] ?? v.en ?? v.zh ?? "");
  return String(v || "");
}
function allText(v) {
  if (v && typeof v === "object") return Object.values(v).join(" ");
  return String(v || "");
}
function esc(s) {
  return String(s || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}
function richText(s) {
  // Safe inline backtick code spans + links inside escaped text.
  const escaped = esc(s);
  return escaped.replace(/`([^`]+)`/g, "<code>$1</code>");
}

function matchNode(node, filter, q) {
  if (node.type === "note") return filter === "all" && !q;
  if (node.type === "file") {
    if (filter !== "all" && node.cat !== filter) return false;
    if (!q) return true;
    const hay = `${node.path || node.name} ${allText(node.desc)} ${allText(node.badge)}`.toLowerCase();
    return hay.includes(q);
  }
  return node.children.some(c => matchNode(c, filter, q));
}
function statsOf(node, filter, q) {
  if (node.type === "note") return { n: 0, a: 0, d: 0 };
  if (node.type === "file") {
    if (!matchNode(node, filter, q)) return { n: 0, a: 0, d: 0 };
    return { n: 1, a: Number(node.added || 0), d: Number(node.deleted || 0) };
  }
  return node.children.reduce((acc, c) => {
    const s = statsOf(c, filter, q);
    return { n: acc.n + s.n, a: acc.a + s.a, d: acc.d + s.d };
  }, { n: 0, a: 0, d: 0 });
}
function churnHtml(a, d) {
  if (!a && !d) return "";
  const parts = [];
  if (a) parts.push(`<span class="ch-a">+${a}</span>`);
  if (d) parts.push(`<span class="ch-d">-${d}</span>`);
  return `<span class="churn">${parts.join("")}</span>`;
}
function renderDiffLines(diffText) {
  return diffText.split("\\n").map(line => {
    const cls = line.startsWith("+") && !line.startsWith("+++") ? "dl-add"
      : line.startsWith("-") && !line.startsWith("---") ? "dl-del"
      : line.startsWith("@@") ? "dl-hunk" : "";
    return `<div class="dl ${cls}">${esc(line)}</div>`;
  }).join("");
}

function renderHero() {
  const ui = UI[curLang];
  const metaParts = [];
  if (REPORT.pr_url && REPORT.pr_label) {
    metaParts.push(`<a class="pr-pill" href="${esc(REPORT.pr_url)}" target="_blank" rel="noopener">${esc(t(REPORT.pr_label))} ↗</a>`);
  } else if (REPORT.pr_label) {
    metaParts.push(`<span class="pr-pill">${esc(t(REPORT.pr_label))}</span>`);
  }
  if (REPORT.repo) metaParts.push(`<span>${esc(REPORT.repo)}</span>`);
  if (REPORT.branch) metaParts.push(`<code>${esc(REPORT.branch)}</code>`);
  if (REPORT.date) metaParts.push(`<span>${esc(REPORT.date)}</span>`);
  document.getElementById("repo-meta").innerHTML = metaParts.join("");

  const pills = [];
  if (TREE) {
    const st = statsOf(TREE.root, "all", "");
    pills.push(`<span class="stat-pill">${esc(ui.filesUnit(st.n))}</span>`);
    pills.push(`<span class="stat-pill"><span class="ch-a">+${st.a}</span><span class="ch-d">-${st.d}</span></span>`);
  }
  if (REPORT.badge) {
    pills.push(`<span class="status-pill st-${esc(REPORT.badge_style || "info")}">${esc(t(REPORT.badge))}</span>`);
  }
  document.getElementById("stat-pills").innerHTML = pills.join("");

  document.getElementById("hero-title").textContent = t(REPORT.title);
  const subEl = document.getElementById("hero-sub");
  const subTxt = t(REPORT.subtitle);
  if (subTxt) {
    subEl.style.display = "block";
    subEl.innerHTML = richText(subTxt);
  } else {
    subEl.style.display = "none";
  }

  const seg = document.getElementById("lang-seg");
  if (!REPORT.bilingual) {
    seg.style.display = "none";
  } else {
    seg.style.display = "inline-flex";
    seg.querySelectorAll("button").forEach(b => {
      b.classList.toggle("on", b.dataset.lang === curLang);
      b.onclick = () => { if (curLang !== b.dataset.lang) { curLang = b.dataset.lang; renderAll(); } };
    });
  }
}

function renderThesis() {
  const el = document.getElementById("thesis-box");
  const th = REPORT.thesis;
  if (!th) { el.style.display = "none"; return; }
  el.style.display = "flex";
  const parts = [];
  if (th.lead) parts.push(`<div class="ho-row" style="color:var(--text);font-weight:500">${richText(t(th.lead))}</div>`);
  (th.points || []).forEach(p => {
    const bs = p.bullets || [];
    const body = bs.length
      ? `<ul class="ho-list">${bs.map(b => `<li>${richText(t(b))}</li>`).join("")}</ul>`
      : `<span>${richText(t(p.text))}</span>`;
    parts.push(`<div class="ho-row"><span class="tp-tag ${esc(p.color || "")}">${esc(t(p.tag))}</span><div class="ho-body">${body}</div></div>`);
  });
  const vs = th.verify_strip || [];
  if (vs.length) {
    const lbl = t(th.verify_label) || (curLang === "zh" ? "验证" : "Verified");
    const chips = vs.map(v =>
      `<span class="vs-chip ${esc(v.style || "")}">${esc(t(v.label))}</span>`
    ).join("");
    parts.push(`<div class="verify-strip"><span class="vs-label">${esc(lbl)}</span>${chips}</div>`);
  }
  el.innerHTML = parts.join("");
}

function renderSummary() {
  const el = document.getElementById("summary-grid");
  const cards = REPORT.summary_cards || [];
  if (!cards.length) { el.style.display = "none"; return; }
  el.style.display = "grid";
  el.innerHTML = cards.map(c => {
    const items = (c.items || []).map(it => `<li>${richText(t(it))}</li>`).join("");
    return `
      <div class="card">
        <div class="card-hdr">
          <i class="dot" style="background:${esc(c.hex)}"></i>
          <span>${esc(t(c.title))}</span>
        </div>
        <ul>${items}</ul>
      </div>`;
  }).join("");
}

function renderSections() {
  const host = document.getElementById("custom-sections");
  const secs = REPORT.sections || [];
  if (!secs.length) { host.innerHTML = ""; return; }
  host.innerHTML = secs.map(sec => {
    let body = "";
    if (sec.kind === "svg") {
      const svgRaw = t(sec.svg);
      const cap = t(sec.caption);
      body = `<div class="svg-frame">${svgRaw}</div>${cap ? `<p class="svg-caption">${richText(cap)}</p>` : ""}`;
    } else if (sec.kind === "table") {
      const ths = (sec.headers || []).map(h => `<th>${esc(t(h))}</th>`).join("");
      const trs = (sec.rows || []).map(row => {
        const tds = row.map(cell => {
          if (cell && typeof cell === "object" && cell.status) {
            return `<td><span class="status-pill st-${esc(cell.style || "neutral")}">${esc(t(cell.status))}</span></td>`;
          }
          return `<td>${richText(t(cell))}</td>`;
        }).join("");
        return `<tr>${tds}</tr>`;
      }).join("");
      body = `<div class="tbl-wrap"><table class="rep-tbl"><thead><tr>${ths}</tr></thead><tbody>${trs}</tbody></table></div>`;
    } else if (sec.kind === "bullets") {
      const lis = (sec.items || []).map(it => `<li style="margin-bottom:6px">${richText(t(it))}</li>`).join("");
      body = `<ul style="padding-left:18px;font-size:13px;color:var(--muted)">${lis}</ul>`;
    }
    const sub = t(sec.subtitle);
    return `
      <section class="section">
        <div class="sec-hdr">
          <span class="sec-title">${esc(t(sec.title))}</span>
          ${sub ? `<span class="sec-sub">${esc(sub)}</span>` : ""}
        </div>
        <div class="sec-body">${body}</div>
      </section>`;
  }).join("");
}

function renderFilters() {
  const ui = UI[curLang];
  const total = statsOf(TREE.root, "all", "").n;
  const btns = [`<button class="btn ${curFilter === "all" ? "on" : ""}" data-f="all" type="button">${esc(ui.all)} ${total}</button>`];
  TREE.categories.forEach(c => {
    const n = statsOf(TREE.root, c.id, "").n;
    if (!n) return;
    btns.push(`<button class="btn ${curFilter === c.id ? "on" : ""}" data-f="${esc(c.id)}" type="button"><i class="dot" style="background:${esc(c.hex)}"></i>${esc(t(c.label))} ${n}</button>`);
  });
  document.getElementById("filters").innerHTML = btns.join("");
  document.querySelectorAll("#filters .btn").forEach(b => b.onclick = () => { curFilter = b.dataset.f; renderTree(); });
}

function renderNode(node, depth = 0) {
  const ui = UI[curLang];
  if (node.type === "note") {
    if (curFilter !== "all" || curQuery) return "";
    return `<div class="file-row muted-row"><div class="name-col" style="padding-left:${depth * 15}px"><span class="guide"></span><span class="fname">${esc(node.name)}</span><span class="badge">${esc(t(node.badge) || ui.zeroBadge)}</span></div><div class="desc-col">${esc(t(node.desc))}</div></div>`;
  }
  const st = statsOf(node, curFilter, curQuery);
  if (st.n === 0) return "";
  const pad = depth * 15;
  const guide = depth > 0 ? `<span class="guide"></span>` : "";
  const col = CAT_COLOR[node.cat] || "#5F5E5A";
  if (node.type === "file") {
    const bTxt = t(node.badge);
    const bCls = (bTxt === "入口" || bTxt.toLowerCase() === "entry") ? "badge badge-entry" : "badge";
    const badge = bTxt ? `<span class="${bCls}">${esc(bTxt)}</span>` : "";
    const hasDiff = Boolean(node.diff);
    const diffHtml = hasDiff ? `<div class="diff-box">${renderDiffLines(node.diff)}</div>` : "";
    return `
      <div class="file-wrap">
        <div class="file-row ${hasDiff ? "has-diff" : ""}" ${hasDiff ? "data-file-diff" : ""} title="${hasDiff ? esc(ui.diffTip) : ""}">
          <div class="name-col" style="padding-left:${pad}px">
            ${guide}<i class="dot" style="background:${esc(col)}"></i>
            <span class="fname file-name" title="${esc(node.path || node.name)}">${esc(node.name)}</span>
            ${badge}${churnHtml(st.a, st.d)}
          </div>
          <div class="desc-col">${esc(t(node.desc))}</div>
        </div>
        ${diffHtml}
      </div>`;
  }
  const isOpen = node.isRoot ? true : ((curFilter !== "all" || curQuery) ? true : !!node.open);
  const kids = node.children.map(c => renderNode(c, depth + 1)).join("");
  const dot = node.isRoot ? "" : `<i class="dot" style="background:${esc(col)}"></i>`;
  return `
    <div class="dir-wrap">
      <div class="dir-row" data-dir>
        <div class="name-col" style="padding-left:${pad}px">
          ${guide}<span class="twisty ${isOpen ? "open" : ""}">▸</span>
          ${dot}<span class="fname dir-name" title="${esc(node.name)}">${esc(node.name)}</span>
          <span class="cnt">${st.n}</span>${churnHtml(st.a, st.d)}
        </div>
        <div class="desc-col dir-desc">${esc(t(node.desc))}</div>
      </div>
      <div class="children ${isOpen ? "" : "closed"}">${kids}</div>
    </div>`;
}

function renderTree() {
  const sec = document.getElementById("tree-section");
  if (!TREE) { sec.style.display = "none"; return; }
  sec.style.display = "block";
  const ui = UI[curLang];
  renderFilters();
  document.getElementById("search").placeholder = ui.search;
  document.getElementById("btn-expand").textContent = ui.expand;
  document.getElementById("btn-collapse").textContent = ui.collapse;
  document.getElementById("tree-title").textContent = t(TREE.title);
  document.getElementById("tree-sub").textContent = t(TREE.subtitle);
  document.getElementById("foot-note").textContent = t(TREE.footer_note) || ui.defaultTreeFoot;
  document.getElementById("legend").innerHTML = TREE.categories
    .filter(c => t(c.legend))
    .map(c => `<span class="lg"><i class="dot" style="background:${esc(c.hex)}"></i>${esc(t(c.legend))}</span>`).join("");

  const html = renderNode(TREE.root, 0);
  document.getElementById("tree").innerHTML = html || `<div class="empty">${esc(ui.empty(curQuery))}</div>`;
  document.querySelectorAll("[data-dir]").forEach(row => {
    row.onclick = () => {
      const ch = row.nextElementSibling;
      const closed = ch.classList.toggle("closed");
      row.querySelector(".twisty").classList.toggle("open", !closed);
    };
  });
  document.querySelectorAll("[data-file-diff]").forEach(row => {
    row.onclick = () => { row.nextElementSibling.classList.toggle("open"); };
  });
}

function renderFooter() {
  const ui = UI[curLang];
  document.getElementById("foot-left").innerHTML =
    `${esc(ui.generatedWith)} <a href="https://github.com/Zoey-Cheng/pr-report" target="_blank" rel="noopener">pr-report</a>`;
  const rightLinks = [];
  if (REPORT.index_href) {
    rightLinks.push(`<a href="${esc(REPORT.index_href)}">${esc(ui.allReports)}</a>`);
  }
  if (REPORT.pr_url) {
    rightLinks.push(`<a href="${esc(REPORT.pr_url)}" target="_blank" rel="noopener">GitHub PR ↗</a>`);
  }
  document.getElementById("foot-right").innerHTML = rightLinks.join(" · ");
}

function setAllOpen(open) {
  if (!TREE) return;
  (function walk(n, isRoot) {
    if (n.type === "dir") { if (!isRoot) n.open = open; n.children.forEach(c => walk(c, false)); }
  })(TREE.root, true);
  curFilter = "all";
  curQuery = "";
  document.getElementById("search").value = "";
  renderTree();
}

function renderAll() {
  document.documentElement.lang = curLang === "zh" ? "zh-CN" : "en";
  renderHero();
  renderThesis();
  renderSummary();
  renderSections();
  renderTree();
  renderFooter();
}

document.getElementById("search").oninput = e => { curQuery = e.target.value.trim().toLowerCase(); renderTree(); };
document.getElementById("btn-expand").onclick = () => setAllOpen(true);
document.getElementById("btn-collapse").onclick = () => setAllOpen(false);
renderAll();
</script>
</body>
</html>
"""


def _loc(val: Any, default: Any = "") -> Any:
    if val is None:
        return default
    if isinstance(val, dict):
        return {k: str(v) for k, v in val.items() if k in ("en", "zh")}
    return str(val)


def _loc_plain(val: Any, lang: str = "en", default: str = "") -> str:
    if val is None:
        return default
    if isinstance(val, dict):
        return str(val.get(lang) or val.get("en") or val.get("zh") or default)
    return str(val)


def _has_bilingual(obj: Any) -> bool:
    if isinstance(obj, dict):
        if "en" in obj and "zh" in obj and all(isinstance(obj[k], str) for k in ("en", "zh")):
            return True
        return any(_has_bilingual(v) for v in obj.values())
    if isinstance(obj, list):
        return any(_has_bilingual(v) for v in obj)
    return False


def _git_changed_with_stats(repo: Path, base: str, include_untracked: bool) -> dict[str, dict[str, Any]]:
    info: dict[str, dict[str, Any]] = {}
    diff_spec = base if ".." in base else f"{base}...HEAD"

    r_ns = subprocess.run(["git", "-C", str(repo), "diff", "--name-status", diff_spec], capture_output=True, text=True, check=False)
    if r_ns.returncode != 0:
        r_ns = subprocess.run(["git", "-C", str(repo), "diff", "--name-status", base], capture_output=True, text=True, check=False)
    if r_ns.returncode == 0:
        for line in r_ns.stdout.splitlines():
            parts = line.split("\t")
            if len(parts) >= 2:
                st, rel = parts[0][0], parts[-1].strip()
                if st != "D":
                    info[rel] = {"status": st, "added": 0, "deleted": 0}

    r_num = subprocess.run(["git", "-C", str(repo), "diff", "--numstat", diff_spec], capture_output=True, text=True, check=False)
    if r_num.returncode != 0:
        r_num = subprocess.run(["git", "-C", str(repo), "diff", "--numstat", base], capture_output=True, text=True, check=False)
    if r_num.returncode == 0:
        for line in r_num.stdout.splitlines():
            parts = line.split("\t")
            if len(parts) >= 3:
                add_s, del_s, rel = parts[0], parts[1], parts[-1].strip()
                if rel in info and add_s.isdigit() and del_s.isdigit():
                    info[rel]["added"] = int(add_s)
                    info[rel]["deleted"] = int(del_s)

    if include_untracked:
        r_u = subprocess.run(["git", "-C", str(repo), "ls-files", "--others", "--exclude-standard"], capture_output=True, text=True, check=False)
        if r_u.returncode == 0:
            for rel in r_u.stdout.splitlines():
                rel = rel.strip()
                if not rel or rel in info:
                    continue
                fp = repo / rel
                lines = len(fp.read_text(encoding="utf-8", errors="ignore").splitlines()) if fp.is_file() else 0
                info[rel] = {"status": "A", "added": lines, "deleted": 0}
    return info


def _compact_file_diff(repo: Path, base: str, rel: str, max_lines: int = 44) -> str:
    diff_spec = base if ".." in base else f"{base}...HEAD"
    r = subprocess.run(["git", "-C", str(repo), "diff", "-U2", diff_spec, "--", rel], capture_output=True, text=True, check=False)
    if r.returncode != 0 or not r.stdout.strip():
        r = subprocess.run(["git", "-C", str(repo), "diff", "-U2", base, "--", rel], capture_output=True, text=True, check=False)
    lines = [l for l in r.stdout.splitlines() if not l.startswith(("diff --git", "index ", "--- ", "+++ "))]
    if not lines:
        fp = repo / rel
        if fp.is_file():
            raw = fp.read_text(encoding="utf-8", errors="ignore").splitlines()[:max_lines]
            lines = [f"+{l}" for l in raw]
    if len(lines) > max_lines:
        lines = lines[:max_lines] + [f"@@ ... ({len(lines) - max_lines} more lines omitted) @@"]
    return "\n".join(lines)


def scaffold_spec(
    repo: Path,
    base: str,
    include_untracked: bool = False,
    with_diff: bool = True,
) -> dict[str, Any]:
    rows = _git_changed_with_stats(repo, base, include_untracked)
    dirs: set[str] = set()
    files: list[dict[str, Any]] = []
    for rel, meta in sorted(rows.items()):
        parts = rel.split("/")
        for i in range(1, len(parts)):
            dirs.add("/".join(parts[:i]) + "/")
        is_sup = rel.startswith(("tests/", "docs/", ".github/")) or rel.endswith(".md")
        entry: dict[str, Any] = {
            "path": rel,
            "cat": "sup" if is_sup else "core",
            "badge": {"en": "New", "zh": "新增"} if meta["status"] == "A" else "",
            "added": meta["added"],
            "deleted": meta["deleted"],
            "desc": {
                "en": "TODO: one-line summary of this file change",
                "zh": "TODO: 一句话说明这个文件改了什么",
            },
        }
        if with_diff:
            entry["diff"] = _compact_file_diff(repo, base, rel)
        files.append(entry)

    return {
        "default_lang": "en",
        "repo": repo.name,
        "pr_label": {"en": "PR #TODO", "zh": "PR #TODO"},
        "pr_url": "",
        "branch": "",
        "date": "",
        "title": {
            "en": f"{repo.name}: PR review report",
            "zh": f"{repo.name}：PR 审阅报告",
        },
        "subtitle": {
            "en": "TODO: one-sentence summary of the PR goal and scope.",
            "zh": "TODO: 一句话概括本 PR 目标与范围。",
        },
        "summary_cards": [
            {
                "title": {"en": "Background", "zh": "背景"},
                "color": "gray",
                "items": [{"en": "TODO: problem being solved.", "zh": "TODO: 要解决什么问题。"}],
            },
            {
                "title": {"en": "Design", "zh": "设计"},
                "color": "purple",
                "items": [{"en": "TODO: key design choices.", "zh": "TODO: 核心设计决策。"}],
            },
            {
                "title": {"en": "Verification", "zh": "验证"},
                "color": "blue",
                "items": [{"en": "TODO: tests and hardware verified.", "zh": "TODO: 单测与实测结论。"}],
            },
        ],
        "sections": [],
        "tree": {
            "root_name": f"{repo.name}/",
            "root_desc": {"en": "Repository root", "zh": "仓库根目录"},
            "title": {
                "en": f"Interactive Diff Tree ({len(files)} files)",
                "zh": f"交互改动目录树（{len(files)} 文件）",
            },
            "subtitle": {
                "en": "Click any file row to expand compact diff",
                "zh": "点击任意文件行展开精简 Diff",
            },
            "footer_note": {
                "en": "Click folder or file to expand · Blue +added / Coral -removed",
                "zh": "点击目录或文件展开 · 蓝 +新增 / 珊瑚 -删除",
            },
            "categories": [
                {
                    "id": "core",
                    "label": {"en": "Core Changes", "zh": "核心改动"},
                    "color": "purple",
                    "legend": {"en": "Purple = Core Changes", "zh": "紫 = 核心改动"},
                },
                {
                    "id": "sup",
                    "label": {"en": "Tests & Docs", "zh": "测试与文档"},
                    "color": "blue",
                    "legend": {"en": "Blue = Tests & Docs", "zh": "蓝 = 测试与文档"},
                },
            ],
            "zero_change_notes": [],
            "default_open_dirs": sorted(d for d in dirs if d.count("/") == 1),
            "dir_descs": {
                d: {"en": "TODO: directory purpose", "zh": "TODO: 一句话说明目录职责"}
                for d in sorted(dirs)
            },
            "files": files,
        },
    }


def enrich_spec_from_git(
    spec: dict[str, Any],
    repo: Path,
    base: str,
    include_untracked: bool = False,
    with_diff: bool = True,
) -> dict[str, Any]:
    tree_spec = spec.get("tree")
    if not isinstance(tree_spec, dict):
        return spec
    rows = _git_changed_with_stats(repo, base, include_untracked)
    for f in tree_spec.get("files") or []:
        rel = str(f["path"]).strip("/")
        if rel in rows:
            f["added"] = rows[rel]["added"]
            f["deleted"] = rows[rel]["deleted"]
        if with_diff and not f.get("diff"):
            f["diff"] = _compact_file_diff(repo, base, rel)
    return spec


def _build_tree(tree_spec: dict[str, Any]) -> dict[str, Any]:
    dir_descs: dict[str, Any] = dict(tree_spec.get("dir_descs") or {})
    open_dirs: set[str] = set(tree_spec.get("default_open_dirs") or [])
    dir_cats: dict[str, str] = dict(tree_spec.get("dir_cats") or {})
    cats_raw = list(tree_spec.get("categories") or [{"id": "core", "label": {"en": "Changes", "zh": "变更"}, "color": "purple"}])
    categories = [
        {
            "id": str(c["id"]),
            "label": _loc(c["label"]),
            "legend": _loc(c.get("legend")) if "legend" in c else _loc(c["label"]),
            "hex": COLOR_HEX.get(str(c.get("color", "purple")).lower(), str(c.get("hex") or "#534AB7")),
        }
        for c in cats_raw
    ]
    cat_order = {c["id"]: i for i, c in enumerate(categories)}

    root: dict[str, Any] = {
        "type": "dir",
        "name": str(tree_spec.get("root_name") or "repo/"),
        "cat": "root",
        "open": True,
        "isRoot": True,
        "desc": _loc(tree_spec.get("root_desc"), {"en": "Repository root", "zh": "仓库根目录"}),
        "children": [],
    }
    for note in tree_spec.get("zero_change_notes") or []:
        root["children"].append(
            {
                "type": "note",
                "name": str(note["name"]),
                "badge": _loc(note.get("badge"), {"en": "0 diff", "zh": "0 改"}),
                "desc": _loc(note.get("desc"), ""),
            }
        )

    dir_map: dict[str, dict[str, Any]] = {"": root}

    def ensure_dir(prefix: str) -> dict[str, Any]:
        if prefix in dir_map:
            return dir_map[prefix]
        parts = prefix.strip("/").split("/")
        parent = ensure_dir("/".join(parts[:-1]) + "/" if len(parts) > 1 else "")
        node = {
            "type": "dir",
            "name": parts[-1] + "/",
            "cat": dir_cats.get(prefix, categories[0]["id"]),
            "open": prefix in open_dirs,
            "desc": _loc(dir_descs.get(prefix), ""),
            "children": [],
            "_prefix": prefix,
        }
        parent["children"].append(node)
        dir_map[prefix] = node
        return node

    for f in tree_spec.get("files") or []:
        rel = str(f["path"]).strip("/")
        parts = rel.split("/")
        parent = ensure_dir("/".join(parts[:-1]) + "/" if len(parts) > 1 else "")
        entry: dict[str, Any] = {
            "type": "file",
            "name": parts[-1],
            "path": rel,
            "cat": str(f.get("cat") or categories[0]["id"]),
            "badge": _loc(f.get("badge"), ""),
            "added": int(f.get("added") or 0),
            "deleted": int(f.get("deleted") or 0),
            "desc": _loc(f.get("desc"), ""),
        }
        if f.get("diff"):
            entry["diff"] = str(f["diff"])
        parent["children"].append(entry)

    def finalize(node: dict[str, Any]) -> list[str]:
        if node["type"] == "note":
            return []
        if node["type"] == "file":
            return [node["cat"]]
        cats: list[str] = []
        notes = [c for c in node["children"] if c["type"] == "note"]
        dirs = [c for c in node["children"] if c["type"] == "dir"]
        files = [c for c in node["children"] if c["type"] == "file"]
        node["children"] = notes + dirs + files
        for c in node["children"]:
            cats.extend(finalize(c))
        pref = node.pop("_prefix", "")
        if not node.get("isRoot") and pref not in dir_cats and cats:
            node["cat"] = min(cats, key=lambda cid: cat_order.get(cid, 99))
        return cats

    finalize(root)
    return {
        "title": _loc(tree_spec.get("title"), {"en": "Interactive Diff Tree", "zh": "交互改动目录树"}),
        "subtitle": _loc(tree_spec.get("subtitle"), ""),
        "footer_note": _loc(tree_spec.get("footer_note"), ""),
        "categories": categories,
        "root": root,
    }


def _resolve_svg_field(val: Any, spec_dir: Path | None) -> Any:
    def load_one(item: str) -> str:
        s = item.strip()
        if s.startswith("<svg") or s.startswith("<?xml"):
            return s
        if spec_dir is not None:
            p = (spec_dir / s).resolve()
            if p.is_file():
                return p.read_text(encoding="utf-8")
        p2 = Path(s)
        if p2.is_file():
            return p2.read_text(encoding="utf-8")
        raise FileNotFoundError(f"SVG file not found: {s}")

    if isinstance(val, dict):
        return {k: load_one(str(v)) for k, v in val.items() if k in ("en", "zh")}
    return load_one(str(val))


def build_report_data(spec: dict[str, Any], spec_dir: Path | None = None) -> dict[str, Any]:
    summary_cards = []
    for c in spec.get("summary_cards") or []:
        summary_cards.append(
            {
                "title": _loc(c.get("title")),
                "hex": COLOR_HEX.get(str(c.get("color", "gray")).lower(), str(c.get("hex") or "#5F5E5A")),
                "items": [_loc(it) for it in (c.get("items") or [])],
            }
        )

    sections = []
    for s in spec.get("sections") or []:
        kind = str(s.get("kind") or "bullets")
        out_s: dict[str, Any] = {
            "kind": kind,
            "title": _loc(s.get("title")),
            "subtitle": _loc(s.get("subtitle"), ""),
        }
        if kind == "svg":
            svg_src = s.get("svg_file") if "svg_file" in s else s.get("svg")
            out_s["svg"] = _resolve_svg_field(svg_src, spec_dir)
            out_s["caption"] = _loc(s.get("caption"), "")
        elif kind == "table":
            out_s["headers"] = [_loc(h) for h in (s.get("headers") or [])]
            out_rows = []
            for row in s.get("rows") or []:
                out_row = []
                for cell in row:
                    if isinstance(cell, dict) and "status" in cell:
                        out_row.append({"status": _loc(cell["status"]), "style": str(cell.get("style") or "neutral")})
                    else:
                        out_row.append(_loc(cell))
                out_rows.append(out_row)
            out_s["rows"] = out_rows
        else:
            out_s["items"] = [_loc(it) for it in (s.get("items") or [])]
        sections.append(out_s)

    tree_data = _build_tree(spec["tree"]) if isinstance(spec.get("tree"), dict) else None
    bilingual = bool(spec.get("bilingual")) or _has_bilingual(spec)
    default_lang = str(spec.get("default_lang") or ("en" if bilingual else "zh")).lower()
    if default_lang not in ("en", "zh"):
        default_lang = "en"

    thesis_out = None
    if isinstance(spec.get("thesis"), dict):
        th = spec["thesis"]
        thesis_out = {
            "lead": _loc(th.get("lead"), ""),
            "points": [
                {
                    "tag": _loc(p.get("tag"), ""),
                    "text": _loc(p.get("text"), ""),
                    "bullets": [_loc(b, "") for b in (p.get("bullets") or [])],
                    "color": str(p.get("color") or ""),
                }
                for p in (th.get("points") or [])
            ],
            "verify_label": _loc(th.get("verify_label"), ""),
            "verify_strip": [
                {
                    "label": _loc(v.get("label"), ""),
                    "style": str(v.get("style") or ""),
                }
                for v in (th.get("verify_strip") or [])
            ],
        }

    return {
        "bilingual": bilingual,
        "default_lang": default_lang,
        "repo": str(spec.get("repo") or ""),
        "pr_label": _loc(spec.get("pr_label"), ""),
        "pr_url": str(spec.get("pr_url") or ""),
        "branch": str(spec.get("branch") or ""),
        "date": str(spec.get("date") or ""),
        "badge": _loc(spec.get("badge"), ""),
        "badge_style": str(spec.get("badge_style") or "info"),
        "title": _loc(spec.get("title"), "PR Review Report"),
        "subtitle": _loc(spec.get("subtitle"), ""),
        "index_href": str(spec.get("index_href") or ""),
        "thesis": thesis_out,
        "summary_cards": summary_cards,
        "sections": sections,
        "tree": tree_data,
    }


def render_html(
    spec: dict[str, Any],
    spec_dir: Path | None = None,
    *,
    check_public: bool = True,
    extra_deny: list[str] | None = None,
) -> str:
    data = build_report_data(spec, spec_dir=spec_dir)
    safe_json = json.dumps(data, ensure_ascii=False).replace("</", r"<\/")
    esc = lambda s: str(s).replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;").replace(">", "&gt;")
    lang = data["default_lang"]
    title_s = _loc_plain(spec.get("title"), lang, "PR Review Report")
    meta_s = _loc_plain(spec.get("meta_description") or spec.get("subtitle") or spec.get("title"), lang, title_s)

    max_h = (spec.get("tree") or {}).get("max_height_px") if isinstance(spec.get("tree"), dict) else None
    scroll_css = f"max-height: {int(max_h)}px; overflow-y: auto;" if max_h else ""

    html = (
        HTML_TEMPLATE.replace("__INIT_LANG__", "zh-CN" if lang == "zh" else "en")
        .replace("__PAGE_TITLE__", esc(title_s))
        .replace("__META_DESC__", esc(meta_s))
        .replace("__TREE_SCROLL_CSS__", scroll_css)
        .replace("__REPORT_JSON__", safe_json)
    )

    if check_public:
        findings = scan_text(html, extra_patterns=extra_deny or ())
        if findings:
            preview = "; ".join(f"[{f['rule']}] {f['match']} (line {f['line']})" for f in findings[:5])
            raise ValueError(
                f"Public leak check failed ({len(findings)} match(es)): {preview}. "
                "Remove internal references or pass --allow-private for internal-only output."
            )
    return html


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Scaffold or render a self-contained bilingual PR review report HTML.")
    ap.add_argument("--scaffold", action="store_true", help="Generate a starter report_spec.json from git diff")
    ap.add_argument("--spec", default=None, help="Input report_spec.json to render")
    ap.add_argument("--repo", default=None, help="Git repository path (for --scaffold or enriching churn/diffs)")
    ap.add_argument("--base", default="origin/main", help="Git base ref or range (default: origin/main)")
    ap.add_argument("--include-untracked", action="store_true", help="Include untracked files from git")
    ap.add_argument("--no-diff", action="store_true", help="Skip embedding per-file compact diff snippets")
    ap.add_argument("--default-lang", choices=("en", "zh"), default=None, help="Override initial UI language")
    ap.add_argument("--allow-private", action="store_true", help="Disable fail-closed public leak check")
    ap.add_argument("--deny", action="append", default=[], help="Extra regex pattern to block in public check")
    ap.add_argument("--out", required=True, help="Output .json (with --scaffold) or .html (with --spec)")
    args = ap.parse_args(argv)

    out_p = Path(args.out).resolve()
    out_p.parent.mkdir(parents=True, exist_ok=True)

    if args.scaffold:
        repo = Path(args.repo or ".").resolve()
        spec = scaffold_spec(repo, args.base, include_untracked=args.include_untracked, with_diff=not args.no_diff)
        out_p.write_text(json.dumps(spec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(json.dumps({"scaffolded": str(out_p), "files": len(spec["tree"]["files"])}, ensure_ascii=False))
        return 0

    if not args.spec:
        print("Error: supply either --scaffold or --spec <report_spec.json>", file=sys.stderr)
        return 2

    spec_p = Path(args.spec).resolve()
    spec = json.loads(spec_p.read_text(encoding="utf-8"))
    if args.default_lang:
        spec["default_lang"] = args.default_lang
    if args.repo:
        spec = enrich_spec_from_git(
            spec,
            Path(args.repo).resolve(),
            args.base,
            include_untracked=args.include_untracked,
            with_diff=not args.no_diff,
        )

    html = render_html(spec, spec_dir=spec_p.parent, check_public=not args.allow_private, extra_deny=args.deny)
    out_p.write_text(html, encoding="utf-8")
    print(json.dumps({"rendered": str(out_p), "bytes": len(html.encode("utf-8")), "public_clean": not args.allow_private}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
