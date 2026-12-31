---
name: pr-report
description: Generate a self-contained, bilingual (EN | 中文) interactive HTML PR review report from git diff and optional design docs (Lark / Notion / Markdown), verify visually, and publish to GitHub Pages. Use when preparing a PR walkthrough or visual review guide for reviewers.
---

# pr-report Agent Skill

Turn any Pull Request (and optional internal design doc) into a single-file, zero-dependency, bilingual (`EN | 中文`) interactive HTML review report that reviewers can open directly in a browser via GitHub Pages.

## When to Use

- Medium or large PRs (10–250+ files) where GitHub's flat `Files changed` view hides architectural boundaries.
- You iterate on internal design docs (e.g., Lark / Notion / local notes) during development and want a clean, sanitized, public-safe HTML walkthrough to link in the GitHub PR description.

## Workflow (5 Steps)

### 1. Scaffold from Git Diff

Run the scaffold command against the target repo and base branch:

```bash
python3 -m pr_report.render \
  --scaffold \
  --repo /path/to/target-repo \
  --base origin/main \
  --out /tmp/pr_report_spec.json
```

This populates exact `+N/-M` churn counts, folder structure, and compact per-file diffs.

### 2. Author Concise Bilingual Annotations (Agent Step)

Edit `report_spec.json` with high-signal, design-level notes (never dump raw logs):

1. **Header & Summary Cards** (`Background` / `Design` / `Verification`):
   - Keep each bullet to 1 short sentence.
   - Provide `{"en": "...", "zh": "..."}` objects for bilingual `EN | 中文` live toggling.
2. **Custom Sections (`sections[]`)** — add only what helps reviewers understand the PR faster:
   - `kind: "svg"`: inline flat SVG diagram (`svg_file` or `svg`, warm-paper `#FAF9F5` background, 2–3 restrained hues + gray, no gradients/shadows).
   - `kind: "table"`: verification / test matrix (cells with `{"status": {"en": "PASS", "zh": "通过"}, "style": "pass|wip|fail|info|neutral"}` render as flat semantic pills).
   - `kind: "bullets"`: optional key decisions or scope boundaries.
3. **Interactive Diff Tree (`tree`)**:
   - Fill `dir_descs` and every file's `desc` with a plain-language 1-liner explaining *why* that file changed.
   - Add `zero_change_notes` for important untouched top-level directories (e.g. `src/`, `uv.lock`) so reviewers immediately see the blast radius.
   - Group files into 2–3 clear `categories` (`purple`, `blue`, `coral`, `amber`, `gray`).
4. **Sanitize Internal Info**:
   - Strip all private intranet URLs, internal cluster names, private wiki links, and internal ticket IDs before rendering public reports.
   - Set `PR_REPORT_DENY_PATTERNS` or pass `--deny '<regex>'` for organization-specific domains.

### 3. Render Single-File HTML (Fail-Closed Leak Check)

```bash
python3 -m pr_report.render \
  --spec examples/<slug>/report_spec.json \
  --repo /path/to/target-repo \
  --base origin/main \
  --out reports/<slug>.html
```

The renderer automatically runs `pr_report.sanitize.scan_text` and aborts with exit code != 0 if any private pattern is detected.

### 4. Rebuild Directory Index & Visually Inspect

```bash
python3 -m pr_report.build_index --reports-dir reports
```

Before publishing, open `reports/<slug>.html` in a browser (or screenshot at 2× via headless Chromium) and verify:
- No clipped text or overlapping arrows in embedded SVGs.
- Both `EN` and `中文` views render cleanly without untranslated `TODO:` stubs.
- Clicking a file row expands its compact unified diff cleanly.

### 5. Publish & Link in the GitHub PR

Commit `reports/<slug>.html` and `reports/index.html` to `main` and push. GitHub Pages automatically serves:

```markdown
Interactive PR Report (EN / 中文): https://<user>.github.io/pr-report/<slug>.html
```

Keep the GitHub PR body itself short (5–10 lines) and point reviewers to the interactive report link for architecture diagrams and the annotated diff tree.
