"""Fail-closed public-leak guard for generated PR reports.

Ensures private workspace links, corporate intranet hosts, or private IP ranges
never slip into publicly hosted GitHub Pages PR reports.
Users can supply extra regexes via ``--deny`` or ``PR_REPORT_DENY_PATTERNS``
(newline- or semicolon-separated).
"""
from __future__ import annotations

import os
import re
from typing import Iterable

DEFAULT_DENY_PATTERNS: tuple[tuple[str, str], ...] = (
    ("private_wiki_link", r"(?i)[a-z0-9.-]+\.(?:larkoffice\.com|feishu\.cn|larksuite\.com)/wiki"),
    ("intranet_tld", r"(?i)[a-z0-9.-]+\.(?:internal|corp|intranet|local)\b"),
    ("private_ipv4", r"\b(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}|192\.168\.\d{1,3}\.\d{1,3})\b"),
    ("secret_token", r"(?:ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9]{24,})"),
)


def _env_extra_patterns() -> list[str]:
    raw = os.environ.get("PR_REPORT_DENY_PATTERNS", "").strip()
    if not raw:
        return []
    return [p.strip() for p in re.split(r"[\n;]+", raw) if p.strip()]


def scan_text(
    text: str,
    extra_patterns: Iterable[str] = (),
) -> list[dict[str, str]]:
    """Return leak findings (empty list means clean for public publishing)."""
    findings: list[dict[str, str]] = []
    compiled: list[tuple[str, re.Pattern[str]]] = [
        (name, re.compile(pat)) for name, pat in DEFAULT_DENY_PATTERNS
    ]
    for idx, pat in enumerate([*_env_extra_patterns(), *extra_patterns]):
        compiled.append((f"custom_{idx + 1}", re.compile(pat)))

    for lineno, line in enumerate(text.splitlines(), 1):
        for rule_name, regex in compiled:
            for match in regex.finditer(line):
                snippet = line.strip()
                if len(snippet) > 120:
                    start = max(0, match.start() - 30)
                    snippet = snippet[start : start + 120]
                findings.append(
                    {
                        "rule": rule_name,
                        "line": str(lineno),
                        "match": match.group(0),
                        "snippet": snippet,
                    }
                )
    return findings
