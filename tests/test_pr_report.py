"""Unit tests for pr-report renderer, leak guard, and index builder."""
from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest

from pr_report.build_index import build_index
from pr_report.render import render_html
from pr_report.sanitize import scan_text


def _minimal_spec() -> dict:
    return {
        "default_lang": "en",
        "repo": "example/repo",
        "pr_label": {"en": "PR #1", "zh": "PR #1"},
        "pr_url": "https://github.com/example/repo/pull/1",
        "date": "2026-12-30",
        "title": {"en": "Add thin-shell Docker entry", "zh": "新增薄壳 Docker 入口"},
        "subtitle": {"en": "Minimal test report.", "zh": "最小测试报告。"},
        "summary_cards": [
            {
                "title": {"en": "Design", "zh": "设计"},
                "color": "purple",
                "items": [{"en": "Keep `uv.lock` untouched.", "zh": "不动 `uv.lock`。"}],
            }
        ],
        "sections": [
            {
                "kind": "table",
                "title": {"en": "Verification", "zh": "验证"},
                "headers": [{"en": "Target", "zh": "目标"}, {"en": "Status", "zh": "状态"}],
                "rows": [
                    [
                        {"en": "Unit tests", "zh": "单元测试"},
                        {"status": {"en": "PASS", "zh": "通过"}, "style": "pass"},
                    ]
                ],
            }
        ],
        "tree": {
            "root_name": "repo/",
            "root_desc": {"en": "Root", "zh": "根目录"},
            "categories": [
                {"id": "core", "label": {"en": "Core", "zh": "核心"}, "color": "purple"}
            ],
            "default_open_dirs": ["docker/"],
            "dir_descs": {"docker/": {"en": "Container", "zh": "容器"}},
            "files": [
                {
                    "path": "docker/Dockerfile",
                    "cat": "core",
                    "badge": {"en": "Entry", "zh": "入口"},
                    "added": 10,
                    "deleted": 0,
                    "desc": {"en": "Thin shell", "zh": "薄壳镜像"},
                    "diff": "+FROM nvidia/cuda:13.0.3-devel-ubuntu24.04",
                }
            ],
        },
    }


class TestPrReport(unittest.TestCase):
    def test_render_bilingual_html_contains_expected_sections(self) -> None:
        html = render_html(_minimal_spec())
        self.assertIn("<!doctype html>", html)
        self.assertIn("const REPORT =", html)
        self.assertIn('"bilingual": true', html)
        self.assertIn("Add thin-shell Docker entry", html)
        self.assertIn("新增薄壳 Docker 入口", html)
        self.assertIn("docker/Dockerfile", html)

    def test_render_top_down_thesis_and_verify_strip(self) -> None:
        spec = _minimal_spec()
        spec.pop("summary_cards")
        spec["thesis"] = {
            "lead": {"en": "Top-down overview", "zh": "总览"},
            "points": [{"tag": {"en": "1 · Fix", "zh": "1 · 修复"}, "text": {"en": "Detail", "zh": "细节"}}],
            "verify_strip": [{"label": {"en": "CPU 10/10", "zh": "CPU 10/10"}, "style": "pass"}],
        }
        html = render_html(spec)
        self.assertIn("Top-down overview", html)
        self.assertIn("verify_strip", html)

    def test_public_leak_guard_blocks_private_wiki_and_custom_patterns(self) -> None:
        bad = _minimal_spec()
        bad["subtitle"] = {"en": "See https://corp.larkoffice.com/wiki/ABC123", "zh": "见内网"}
        with self.assertRaises(ValueError) as ctx:
            render_html(bad)
        self.assertIn("private_wiki_link", str(ctx.exception))

        # Extra custom deny pattern
        clean_spec = _minimal_spec()
        clean_spec["subtitle"] = {"en": "Hosted on internal.example-secret.org", "zh": "测试"}
        with self.assertRaises(ValueError) as ctx2:
            render_html(clean_spec, extra_deny=[r"example-secret\.org"])
        self.assertIn("custom_1", str(ctx2.exception))

        # --allow-private bypasses guard cleanly
        html_private = render_html(bad, check_public=False)
        self.assertIn("larkoffice.com", html_private)

    def test_scan_text_clean_on_public_content(self) -> None:
        self.assertEqual(scan_text("Public GitHub PR https://github.com/org/repo/pull/14"), [])

    def test_build_index_extracts_report_metadata(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            rdir = Path(td)
            (rdir / "sample.html").write_text(render_html(_minimal_spec()), encoding="utf-8")
            idx_path = build_index(rdir)
            idx_html = idx_path.read_text(encoding="utf-8")
            self.assertIn("sample.html", idx_html)
            self.assertIn("example/repo", idx_html)
            self.assertIn('"added": 10', idx_html)


if __name__ == "__main__":
    unittest.main()
