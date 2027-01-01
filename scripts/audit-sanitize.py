#!/usr/bin/env python3
"""Verify agent-kit contains zero personal paths, company names, or secret patterns."""
from __future__ import annotations

import re
import sys
from pathlib import Path

FORBIDDEN_PATTERNS = [
    ("personal_user", re.compile(r"(?i)zw" + r"_47")),
    ("personal_drive_e", re.compile(r"(?i)E:[/\\]+code\b")),
    ("personal_drive_d_docker", re.compile(r"(?i)D:[/\\]+docker\b")),
    ("personal_users_path", re.compile(r"(?i)C:[/\\]+Users[/\\]+")),
    ("company_repo", re.compile(r"(?i)market" + r"-cloud|market" + r"_dev")),
    ("company_k8s", re.compile(r"(?i)kubernetes" + r"-(?:test|pre)")),
    ("company_local_dir", re.compile(r"(?i)\.work" + r"buddy")),
    ("private_remote", re.compile(r"(?i)us" + r"-assets:")),
    ("private_game_repo", re.compile(r"(?i)legendary" + r"Game|jiang" + r"zuo")),
    ("wifi_rule_leak", re.compile(r"(?i)MCP\s*省流")),
    ("secret_ltai", re.compile(r"LT" + r"AI[0-9A-Za-z]{16,}")),
    ("secret_akid", re.compile(r"AK" + r"ID[0-9A-Za-z]{16,}")),
    ("secret_tokenhub", re.compile(r"TOKENHUB_" + r"API_KEY\s*=")),
    ("secret_sk", re.compile(r"sk-" + r"(?:live|[A-Za-z0-9]{20,})")),
]

SKIP_DIRS = {".git", "__pycache__"}
SELF_PATH = Path(__file__).resolve()


def main() -> int:
    kit_root = Path(__file__).resolve().parent.parent
    checked = 0
    hits: list[str] = []
    for path in sorted(kit_root.rglob("*")):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.resolve() == SELF_PATH:
            continue
        if path.relative_to(kit_root).as_posix() == "rules/local-anchors.md":
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        checked += 1
        rel = path.relative_to(kit_root).as_posix()
        for lineno, line in enumerate(text.splitlines(), 1):
            for label, pat in FORBIDDEN_PATTERNS:
                if pat.search(line):
                    hits.append(f"[{label}] {rel}:{lineno}: {line.strip()[:120]}")

    if hits:
        print("SANITIZE AUDIT FAILED:", file=sys.stderr)
        for h in hits:
            print(f"  - {h}", file=sys.stderr)
        return 1
    print(f"SANITIZE AUDIT PASS ({checked} files checked)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
