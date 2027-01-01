#!/usr/bin/env python3
"""Generic Agent PreToolUse safety guard: blocks zero-false-positive destructive commands."""
from __future__ import annotations

import json
import re
import sys

GIT_ADD_ALL_RE = re.compile(
    r"(?i)(?:^|[;&|(\s])git(?:\s+-C\s+\S+)?\s+add\s+(?:--all|-A|\.)(?:\s|$|[;&|)])"
)
FORCE_PUSH_MAIN_RE = re.compile(
    r"(?i)(?:^|[;&|(\s])git(?:\s+-C\s+\S+)?\s+push\b(?=.*(?:\s--force\b|\s-f\b))(?=.*\b(?:main|master)\b)"
)
FORCE_WITH_LEASE_RE = re.compile(r"(?i)\s--force-with-lease\b")
DANGEROUS_RM_RE = re.compile(
    r"(?i)(?:\brm\s+-[a-z]*r[a-z]*f[a-z]*\s+(?:/|~|\$HOME)(?:\s|$|[;&|]))|"
    r"(?:\bRemove-Item\b(?=.*-Recurse)(?=.*-Force)(?=.*\s(?:['\"]?[A-Za-z]:\\['\"]?|['\"]?~['\"]?)(?:\s|$|[;&|])))"
)


def evaluate_command(cmd: str) -> str | None:
    if GIT_ADD_ALL_RE.search(cmd):
        return "安全护栏拦截：禁止使用 git add . / -A / --all，请按明确文件路径暂存。"
    if FORCE_PUSH_MAIN_RE.search(cmd) and not FORCE_WITH_LEASE_RE.search(cmd):
        return "安全护栏拦截：禁止强制推送 main/master，请改走 PR 或与协作者确认。"
    if DANGEROUS_RM_RE.search(cmd):
        return "安全护栏拦截：检测到疑似删除根目录/家目录的高危命令。"
    return None


def emit(obj: dict) -> int:
    sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
    sys.stdout.flush()
    return 0


def self_test() -> int:
    cases = [
        ("git add . blocked", bool(evaluate_command("git add ."))),
        ("git add -A blocked", bool(evaluate_command("git -C repo add -A"))),
        ("git add explicit allowed", not evaluate_command("git add -- README.md")),
        ("force push main blocked", bool(evaluate_command("git push --force origin main"))),
        ("force -f master blocked", bool(evaluate_command("git push -f origin master"))),
        ("force-with-lease feature allowed", not evaluate_command("git push --force-with-lease origin feat/a")),
        ("rm -rf / blocked", bool(evaluate_command("rm -rf /"))),
        ("rm -rf ~ blocked", bool(evaluate_command("rm -rf ~"))),
        ("Remove-Item drive root blocked", bool(evaluate_command("Remove-Item -Recurse -Force C:\\"))),
        ("normal test command allowed", not evaluate_command("python -B scripts/audit-sanitize.py")),
    ]
    failed = [name for name, ok in cases if not ok]
    if failed:
        print(f"SAFETY-GUARD SELF-TEST FAILED: {failed}", file=sys.stderr)
        return 1
    print(f"SAFETY-GUARD SELF-TEST PASS ({len(cases)} cases)")
    return 0


def main() -> int:
    if "--self-test" in sys.argv[1:]:
        return self_test()
    try:
        raw = sys.stdin.read()
        if not raw.strip():
            return emit({})
        payload = json.loads(raw)
        tc = payload.get("toolCall") or {}
        if tc.get("name") == "run_command":
            cmd = str((tc.get("args") or {}).get("CommandLine", ""))
            reason = evaluate_command(cmd)
            if reason:
                return emit({"decision": "deny", "reason": reason})
        return emit({})
    except Exception:
        return emit({})


if __name__ == "__main__":
    raise SystemExit(main())
