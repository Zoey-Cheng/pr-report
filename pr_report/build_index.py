#!/usr/bin/env python3
"""Generate reports/index.html listing all rendered PR reports in reports/."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
from typing import Any

INDEX_TEMPLATE = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>PR Reports</title>
  <style>
    :root {
      --bg: #FAF9F5; --surface: #FFFFFF; --border: rgba(11,11,11,0.10);
      --border-strong: rgba(11,11,11,0.18); --text: #1F1E1D; --muted: #5F5E5A; --subtle: #888780;
      --purple-50: #EEEDFE; --purple-800: #3C3489;
      --blue-600: #185FA5; --coral-600: #993C1D;
      --gray-50: #F1EFE8; --gray-800: #2C2C2A;
    }
    @media (prefers-color-scheme: dark) {
      :root {
        --bg: #161615; --surface: #1F1F1D; --border: rgba(255,255,255,0.10);
        --border-strong: rgba(255,255,255,0.20); --text: #EFEFEF; --muted: #A6A49E; --subtle: #888780;
        --purple-50: #26215C; --purple-800: #EEEDFE;
        --blue-600: #85B7EB; --coral-600: #F0997B;
        --gray-50: #2C2C2A; --gray-800: #F1EFE8;
      }
    }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Noto Sans SC", "Segoe UI", sans-serif;
      background: var(--bg); color: var(--text); padding: 28px 16px 48px; line-height: 1.5;
    }
    .wrap { max-width: 860px; margin: 0 auto; display: flex; flex-direction: column; gap: 16px; }
    .hdr { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; flex-wrap: wrap; }
    h1 { font-size: 20px; font-weight: 500; }
    .sub { font-size: 13px; color: var(--muted); margin-top: 3px; }
    .lang-seg {
      display: inline-flex; border: 1px solid var(--border-strong); border-radius: 8px;
      overflow: hidden; background: var(--surface);
    }
    .lang-seg button {
      font-family: inherit; font-size: 12px; padding: 4px 10px; border: 0;
      background: transparent; color: var(--muted); cursor: pointer;
    }
    .lang-seg button.on { background: var(--gray-800); color: var(--bg); font-weight: 500; }
    .list { display: flex; flex-direction: column; gap: 10px; }
    .item {
      display: block; text-decoration: none; color: inherit;
      background: var(--surface); border: 1px solid var(--border); border-radius: 12px;
      padding: 14px 16px; transition: border-color 0.12s ease;
    }
    .item:hover { border-color: var(--border-strong); }
    .item-top { display: flex; justify-content: space-between; align-items: center; gap: 8px; flex-wrap: wrap; margin-bottom: 6px; }
    .meta { display: flex; align-items: center; gap: 8px; font-size: 12px; color: var(--muted); }
    .pill {
      padding: 1px 8px; border-radius: 999px; font-size: 11.5px; font-weight: 500;
      background: var(--purple-50); color: var(--purple-800); border: 1px solid rgba(83,74,183,0.25);
    }
    .churn { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 11.5px; display: inline-flex; gap: 5px; }
    .ch-a { color: var(--blue-600); } .ch-d { color: var(--coral-600); }
    .it-title { font-size: 15px; font-weight: 500; color: var(--text); }
    .it-sub { font-size: 12.8px; color: var(--muted); margin-top: 4px; }
    .foot { font-size: 12px; color: var(--subtle); display: flex; justify-content: space-between; }
    .foot a { color: var(--blue-600); text-decoration: none; }
  </style>
</head>
<body>
<div class="wrap">
  <div class="hdr">
    <div>
      <h1 id="idx-title"></h1>
      <p class="sub" id="idx-sub"></p>
    </div>
    <div class="lang-seg" id="lang-seg">
      <button type="button" data-lang="en">EN</button>
      <button type="button" data-lang="zh">中文</button>
    </div>
  </div>
  <div class="list" id="list"></div>
  <div class="foot">
    <span><a href="https://github.com/Zoey-Cheng/pr-report" target="_blank" rel="noopener">Zoey-Cheng/pr-report</a></span>
    <span id="idx-cnt"></span>
  </div>
</div>
<script>
const ITEMS = __ITEMS_JSON__;
const UI = {
  en: { title: "PR Review Reports", sub: "Interactive bilingual walkthroughs with architecture diagrams and expandable diff trees.", cnt: n => `${n} report${n===1?"":"s"}` },
  zh: { title: "PR 审阅报告", sub: "带架构图、验证矩阵与可展开目录树的双语交互 PR 导读页。", cnt: n => `共 ${n} 份报告` },
};
let lang = "en";
function t(v) { return (v && typeof v === "object") ? String(v[lang] ?? v.en ?? v.zh ?? "") : String(v || ""); }
function esc(s) { return String(s || "").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;"); }
function render() {
  const ui = UI[lang];
  document.getElementById("idx-title").textContent = ui.title;
  document.getElementById("idx-sub").textContent = ui.sub;
  document.getElementById("idx-cnt").textContent = ui.cnt(ITEMS.length);
  document.querySelectorAll("#lang-seg button").forEach(b => {
    b.classList.toggle("on", b.dataset.lang === lang);
    b.onclick = () => { lang = b.dataset.lang; render(); };
  });
  document.getElementById("list").innerHTML = ITEMS.map(it => `
    <a class="item" href="./${esc(it.file)}">
      <div class="item-top">
        <div class="meta">
          ${it.pr_label ? `<span class="pill">${esc(t(it.pr_label))}</span>` : ""}
          ${it.repo ? `<span>${esc(it.repo)}</span>` : ""}
          ${it.date ? `<span>${esc(it.date)}</span>` : ""}
        </div>
        <div class="churn">
          ${it.files ? `<span>${it.files}f</span>` : ""}
          ${it.added ? `<span class="ch-a">+${it.added}</span>` : ""}
          ${it.deleted ? `<span class="ch-d">-${it.deleted}</span>` : ""}
        </div>
      </div>
      <div class="it-title">${esc(t(it.title))}</div>
      ${it.subtitle ? `<div class="it-sub">${esc(t(it.subtitle))}</div>` : ""}
    </a>`).join("");
}
render();
</script>
</body>
</html>
"""

_JSON_RE = re.compile(r"const REPORT = (\{.*?\});\s*\nconst TREE", re.DOTALL)


def _count_tree(node: dict[str, Any]) -> tuple[int, int, int]:
    if node.get("type") == "file":
        return 1, int(node.get("added") or 0), int(node.get("deleted") or 0)
    if node.get("type") == "dir":
        f = a = d = 0
        for c in node.get("children") or []:
            cf, ca, cd = _count_tree(c)
            f += cf
            a += ca
            d += cd
        return f, a, d
    return 0, 0, 0


def build_index(reports_dir: Path) -> Path:
    items: list[dict[str, Any]] = []
    for html_p in sorted(reports_dir.glob("*.html")):
        if html_p.name == "index.html":
            continue
        text = html_p.read_text(encoding="utf-8")
        m = _JSON_RE.search(text)
        if not m:
            continue
        raw = m.group(1).replace(r"<\/", "</")
        data = json.loads(raw)
        files = added = deleted = 0
        if isinstance(data.get("tree"), dict) and isinstance(data["tree"].get("root"), dict):
            files, added, deleted = _count_tree(data["tree"]["root"])
        items.append(
            {
                "file": html_p.name,
                "repo": data.get("repo", ""),
                "pr_label": data.get("pr_label", ""),
                "date": data.get("date", ""),
                "title": data.get("title", html_p.stem),
                "subtitle": data.get("subtitle", ""),
                "files": files,
                "added": added,
                "deleted": deleted,
            }
        )
    items.sort(key=lambda x: (str(x.get("date") or ""), x["file"]), reverse=True)
    out = reports_dir / "index.html"
    safe_json = json.dumps(items, ensure_ascii=False).replace("</", r"<\/")
    out.write_text(INDEX_TEMPLATE.replace("__ITEMS_JSON__", safe_json), encoding="utf-8")
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Build reports/index.html for published PR reports.")
    ap.add_argument("--reports-dir", default="reports", help="Directory containing rendered *.html reports")
    args = ap.parse_args(argv)
    out = build_index(Path(args.reports_dir).resolve())
    print(json.dumps({"index": str(out)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
