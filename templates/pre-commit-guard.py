#!/usr/bin/env python3
"""Generic zero-dependency pre-commit guard (secrets, sensitive files, large files, docs metadata)."""
from __future__ import annotations

import datetime
import importlib.util
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2] if Path(__file__).resolve().parent.name == "hooks" else Path.cwd()

BLOCKED_PATH_PATTERNS = [
    (re.compile(r"(^|/)\.env(\.[^/]+)?$"), "禁止提交环境变量文件 (.env / .env.*)"),
    (re.compile(r"(^|/)rclone\.conf$"), "禁止提交 rclone.conf 凭据"),
    (re.compile(r"(^|/)\.idea(/|$)"), "禁止提交 IDE 配置目录 (.idea/)"),
    (re.compile(r"(^|/)(id_rsa|id_ed25519)$|\.(pem|key|pfx|p12)$", re.IGNORECASE), "禁止提交私钥或证书文件"),
]

SECRET_LINE_PATTERNS = [
    (re.compile(r"LTAI[0-9A-Za-z]{16,}"), "疑似云平台 AccessKey"),
    (re.compile(r"AKID[0-9A-Za-z]{16,}"), "疑似云平台 SecretId"),
    (re.compile(r"(?:API_KEY|SECRET_KEY|ACCESS_TOKEN)\s*[:=]\s*['\"]?[A-Za-z0-9._\-]{12,}", re.IGNORECASE), "疑似 API Key / Token 明文"),
    (re.compile(r"sk-[A-Za-z0-9]{20,}"), "疑似 sk- 前缀密钥明文"),
]

MAX_ANY_FILE_BYTES = 10 * 1024 * 1024
ALLOWED_STATUSES = ("active", "draft", "frozen", "deprecated", "archived")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _load_external_docs_validator():
    candidates = [
        REPO_ROOT / "pipeline" / "docs-index.py",
        Path(__file__).resolve().parent / "docs-index.py",
    ]
    for path in candidates:
        if path.is_file():
            spec = importlib.util.spec_from_file_location("docs_index_mod", path)
            if spec and spec.loader:
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                if hasattr(mod, "validate_doc_text"):
                    return mod.validate_doc_text
    return None


def _fallback_validate_doc(rel_path: str, text: str, repo_root: Path) -> tuple[dict | None, list[str]]:
    clean = text.lstrip("\ufeff")
    lines = clean.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, [f"[DOC] {rel_path}: 缺少顶部 YAML Frontmatter"]
    end_idx = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    if end_idx is None:
        return None, [f"[DOC] {rel_path}: YAML Frontmatter 未闭合"]
    meta: dict[str, object] = {}
    i = 1
    while i < end_idx:
        raw = lines[i]
        m = re.match(r"^([A-Za-z_][A-Za-z0-9_-]*):\s*(.*)$", raw)
        if m:
            k, v = m.group(1), m.group(2).strip().strip("'\"")
            if k == "anchors" and v == "":
                items: list[str] = []
                j = i + 1
                while j < end_idx and lines[j].startswith((" ", "\t")) and lines[j].strip().startswith("- "):
                    items.append(lines[j].strip()[2:].strip().strip("'\""))
                    j += 1
                meta[k] = items
                i = j
                continue
            meta[k] = v
        i += 1
    errors: list[str] = []
    if not isinstance(meta.get("summary"), str) or not str(meta["summary"]).strip():
        errors.append(f"[DOC] {rel_path}: 缺少必填字段 summary")
    if meta.get("status") not in ALLOWED_STATUSES:
        errors.append(f"[DOC] {rel_path}: 非法 status '{meta.get('status')}'")
    updated = str(meta.get("updated", ""))
    if not DATE_RE.match(updated):
        errors.append(f"[DOC] {rel_path}: updated '{updated}' 格式必须为 YYYY-MM-DD")
    else:
        try:
            datetime.date.fromisoformat(updated)
        except ValueError:
            errors.append(f"[DOC] {rel_path}: updated '{updated}' 不是合法日期")
    anchors = meta.get("anchors")
    if isinstance(anchors, list):
        for a in anchors:
            if not (repo_root / str(a)).exists():
                errors.append(f"[DOC] {rel_path}: anchor 路径不存在: {a}")
    return meta, errors


_EXTERNAL_VALIDATOR = _load_external_docs_validator()


def check_path(rel_path: str, status: str, size_bytes: int | None = None) -> list[str]:
    norm = rel_path.replace("\\", "/")
    while norm.startswith("./"):
        norm = norm[2:]
    if status.startswith("D"):
        return []
    errors: list[str] = []
    for pat, msg in BLOCKED_PATH_PATTERNS:
        if pat.search(norm):
            errors.append(f"[PATH] {norm}: {msg}")
    if size_bytes is not None and size_bytes > MAX_ANY_FILE_BYTES:
        errors.append(f"[SIZE] {norm}: {size_bytes} bytes 超过单文件 10 MB 上限")
    return errors


def check_added_lines(rel_path: str, added_lines: list[str]) -> list[str]:
    errors: list[str] = []
    for line in added_lines:
        for pat, msg in SECRET_LINE_PATTERNS:
            if pat.search(line):
                errors.append(f"[SECRET] {rel_path}: {msg}")
    return errors


def check_doc_content(rel_path: str, text: str, repo_root: Path = REPO_ROOT) -> list[str]:
    norm = rel_path.replace("\\", "/")
    while norm.startswith("./"):
        norm = norm[2:]
    if not norm.startswith("docs/") or not norm.lower().endswith(".md") or norm.lower() == "docs/readme.md":
        return []
    validator = _EXTERNAL_VALIDATOR or _fallback_validate_doc
    _meta, errs = validator(norm, text, repo_root)
    return errs


def git_bytes(args: list[str]) -> bytes:
    res = subprocess.run(["git", *args], capture_output=True, check=False)
    return res.stdout if res.returncode == 0 else b""


def scan_staged() -> list[str]:
    errors: list[str] = []
    raw = git_bytes(["diff", "--cached", "--name-status", "-z"])
    if not raw:
        return errors
    tokens = [t.decode("utf-8", errors="replace") for t in raw.split(b"\0") if t]
    i = 0
    to_check: list[str] = []
    while i < len(tokens):
        status = tokens[i]
        i += 1
        if status.startswith(("R", "C")):
            if i + 1 >= len(tokens):
                break
            path = tokens[i + 1]
            i += 2
        else:
            if i >= len(tokens):
                break
            path = tokens[i]
            i += 1
        size_bytes: int | None = None
        if not status.startswith("D"):
            sz_out = git_bytes(["cat-file", "-s", f":{path}"]).decode("ascii", errors="ignore").strip()
            if sz_out.isdigit():
                size_bytes = int(sz_out)
            to_check.append(path)
        errors.extend(check_path(path, status, size_bytes))

    for path in to_check:
        diff_out = git_bytes(["diff", "--cached", "-U0", "--", path]).decode("utf-8", errors="ignore")
        added = [ln[1:] for ln in diff_out.splitlines() if ln.startswith("+") and not ln.startswith("+++")]
        errors.extend(check_added_lines(path, added))
        norm = path.replace("\\", "/")
        if norm.startswith("docs/") and norm.lower().endswith(".md") and norm.lower() != "docs/readme.md":
            staged_text = git_bytes(["show", f":{path}"]).decode("utf-8", errors="replace")
            errors.extend(check_doc_content(norm, staged_text, REPO_ROOT))
    return errors


def self_test() -> int:
    dummy_root = Path(__file__).resolve().parent
    sample_anchor = Path(__file__).name
    k_a = "LT" + "AI1234567890abcdef"
    k_b = "AK" + "ID1234567890abcdef"
    k_c = "API_" + "KEY=demo_secret_12345"
    k_d = "sk" + "-1234567890abcdefghij"
    cases = [
        ("env blocked", bool(check_path(".env.local", "A", 100))),
        ("rclone blocked", bool(check_path("cfg/rclone.conf", "A", 100))),
        ("idea blocked", bool(check_path(".idea/workspace.xml", "A", 100))),
        ("pem blocked", bool(check_path("certs/prod.pem", "A", 100))),
        ("big file blocked", bool(check_path("data/big.bin", "A", 11 * 1024 * 1024))),
        ("normal file allowed", not check_path("src/app.py", "A", 1024)),
        ("secret prefix A blocked", bool(check_added_lines("a.py", [f"k = '{k_a}'"]))),
        ("secret prefix B blocked", bool(check_added_lines("a.py", [f"id = '{k_b}'"]))),
        ("secret key= blocked", bool(check_added_lines("a.py", [k_c]))),
        ("secret sk blocked", bool(check_added_lines("a.py", [k_d]))),
        ("normal code allowed", not check_added_lines("a.py", ["print('hello world')"])),
        ("doc missing fm blocked", bool(check_doc_content("docs/a.md", "# Title\nbody\n", dummy_root))),
        (
            "doc invalid status blocked",
            bool(check_doc_content("docs/a.md", "---\nsummary: x\nstatus: bad\nupdated: 2027-01-01\n---\n# T\n", dummy_root)),
        ),
        (
            "doc missing anchor blocked",
            bool(check_doc_content("docs/a.md", "---\nsummary: x\nstatus: active\nupdated: 2027-01-01\nanchors:\n  - no_such.md\n---\n# T\n", dummy_root)),
        ),
        (
            "doc valid fm allowed",
            not check_doc_content("docs/a.md", f"---\nsummary: 合法测试概览。\nstatus: active\nupdated: 2027-01-01\nanchors:\n  - {sample_anchor}\n---\n# T\n", dummy_root),
        ),
    ]
    failed = [name for name, ok in cases if not ok]
    if failed:
        print(f"PRE-COMMIT-GUARD SELF-TEST FAILED: {failed}", file=sys.stderr)
        return 1
    print(f"PRE-COMMIT-GUARD SELF-TEST PASS ({len(cases)} cases)")
    return 0


def main() -> int:
    if "--self-test" in sys.argv[1:]:
        return self_test()
    errors = scan_staged()
    if errors:
        print("pre-commit-guard blocked commit:", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
