# pr-report

Agent-driven generator for **self-contained, bilingual (`EN | 中文`) interactive HTML Pull Request review reports** — zero external runtime dependencies, flat editorial styling, dark-mode safe, and ready for GitHub Pages.

## Why

Reviewing multi-module or 100+ file PRs in GitHub's flat `Files changed` view is exhausting.
During development you can keep working in your internal notes/docs; before opening a public PR, let your coding agent turn your git diff + design notes into a clean, public-safe, single-file HTML report:

- **Executive Summary Cards** (`Background` / `Design` / `Verification`)
- **Custom Visual Sections** (inline flat SVG architecture diagrams, verification matrices, structured notes)
- **Interactive Diff Tree** (real repo hierarchy, `0 diff` untouched sibling context, category filters, live bilingual search, click-to-expand compact unified diff)
- **Live `EN | 中文` Toggle** (one page serves both English and Chinese reviewers)
- **Fail-Closed Leak Guard** (`pr_report/sanitize.py` blocks private wiki links, intranet hosts, private IPs, and tokens before output is written)

## Live Example

Enable GitHub Pages (**Settings → Pages → Source: GitHub Actions**) to browse published reports at:

- Landing index: `https://zoey-cheng.github.io/pr-report/`
- Sample PR report: `https://zoey-cheng.github.io/pr-report/invariant-kernel-pr14.html`

## Quickstart

Pure Python 3.10+ standard library — no `npm` or `pip` install required.

```bash
# 1. Scaffold a spec JSON from any git branch diff
python3 -m pr_report.render \
  --scaffold \
  --repo /path/to/repo \
  --base origin/main \
  --out examples/my-pr/report_spec.json

# 2. Have your agent (or edit manually) fill in concise EN/ZH summaries,
#    optional SVG diagram, verification table, and per-file notes.

# 3. Render self-contained HTML (runs fail-closed public leak check automatically)
python3 -m pr_report.render \
  --spec examples/my-pr/report_spec.json \
  --repo /path/to/repo \
  --base origin/main \
  --out reports/my-pr.html

# 4. Refresh reports/index.html
python3 -m pr_report.build_index --reports-dir reports
```

## Using with Coding Agents

See [`skill/SKILL.md`](skill/SKILL.md) for the ready-to-install Agent Skill (Antigravity, Claude Code, Codex).

## Tests

```bash
python3 -m unittest discover -s tests -v
```
