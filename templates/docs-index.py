#!/usr/bin/env python3
"""Generic zero-dependency docs YAML frontmatter validator & docs/README.md index generator."""
from __future__ import annotations

import argparse
import datetime
import re
import subprocess
import sys
from pathlib import Path

ALLOWED_STATUSES = ("active", "draft", "frozen", "deprecated", "archived")
STATUS_LABELS = {
    "active": "现行",
    "draft": "草稿",
    "frozen": "冻结",
    "deprecated": "废弃",
    "archived": "归档",
}
MAX_SUMMARY_LEN = 80
START_MARKER = "<!-- DOCS_INDEX:START -->"
END_MARKER = "<!-- DOCS_INDEX:END -->"
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
H1_RE = re.compile(r"^#\s+(.+?)\s*$")
KV_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_-]*):\s*(.*)$")


def _strip_quotes(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
        return value[1:-1].strip()
    return value


def parse_frontmatter(text: str) -> tuple[dict[str, object] | None, str, list[str]]:
    clean = text.lstrip("\ufeff")
    lines = clean.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, clean, ["缺少顶部 YAML Frontmatter（必须以 --- 开头）"]

    end_idx = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    if end_idx is None:
        return None, clean, ["YAML Frontmatter 未闭合（缺少结束 ---）"]

    meta: dict[str, object] = {}
    errors: list[str] = []
    fm_lines = lines[1:end_idx]
    i = 0
    while i < len(fm_lines):
        raw = fm_lines[i]
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            i += 1
            continue
        match = KV_RE.match(raw)
        if not match:
            errors.append(f"无法解析 Frontmatter 行: {raw}")
            i += 1
            continue
        key, val = match.group(1), match.group(2).strip()
        if key == "anchors":
            if val == "[]":
                meta[key] = []
                i += 1
            elif val == "":
                items: list[str] = []
                j = i + 1
                while j < len(fm_lines):
                    nxt = fm_lines[j]
                    nxt_strip = nxt.strip()
                    if not nxt_strip or nxt_strip.startswith("#"):
                        j += 1
                        continue
                    if nxt.startswith((" ", "\t")) and nxt_strip.startswith("- "):
                        items.append(_strip_quotes(nxt_strip[2:]))
                        j += 1
                        continue
                    break
                meta[key] = items
                i = j
            elif val.startswith("[") and val.endswith("]"):
                inner = val[1:-1].strip()
                meta[key] = [_strip_quotes(part) for part in inner.split(",") if part.strip()]
                i += 1
            else:
                errors.append("anchors 字段必须是 YAML 列表")
                i += 1
        else:
            meta[key] = _strip_quotes(val)
            i += 1

    return meta, "\n".join(lines[end_idx + 1 :]), errors


def validate_doc_text(rel_path: str, text: str, repo_root: Path) -> tuple[dict[str, object] | None, list[str]]:
    norm = rel_path.replace("\\", "/")
    meta, _body, parse_errors = parse_frontmatter(text)
    if parse_errors and meta is None:
        return None, [f"[DOC] {norm}: {e}" for e in parse_errors]

    errors = [f"[DOC] {norm}: {e}" for e in parse_errors]
    assert meta is not None

    summary = meta.get("summary")
    if not isinstance(summary, str) or not summary.strip():
        errors.append(f"[DOC] {norm}: 缺少必填字段 summary")
    elif len(summary) > MAX_SUMMARY_LEN:
        errors.append(f"[DOC] {norm}: summary 长度 {len(summary)} 超过 {MAX_SUMMARY_LEN} 字上限")

    status = meta.get("status")
    if not isinstance(status, str) or status not in ALLOWED_STATUSES:
        errors.append(f"[DOC] {norm}: 非法 status '{status}'，允许值: {'/'.join(ALLOWED_STATUSES)}")

    updated = meta.get("updated")
    if not isinstance(updated, str) or not DATE_RE.match(updated):
        errors.append(f"[DOC] {norm}: updated '{updated}' 格式必须为 YYYY-MM-DD")
    else:
        try:
            datetime.date.fromisoformat(updated)
        except ValueError:
            errors.append(f"[DOC] {norm}: updated '{updated}' 不是合法日期")

    if "anchors" in meta:
        anchors = meta["anchors"]
        if not isinstance(anchors, list) or not all(isinstance(a, str) and a.strip() for a in anchors):
            errors.append(f"[DOC] {norm}: anchors 必须是有效相对路径字符串列表")
        else:
            for anchor in anchors:
                if not (repo_root / anchor.replace("\\", "/")).exists():
                    errors.append(f"[DOC] {norm}: anchor 路径不存在: {anchor}")

    return meta, errors


def extract_title(body: str, fallback: str) -> str:
    for line in body.splitlines():
        match = H1_RE.match(line)
        if match:
            return match.group(1).strip()
    return fallback


def _escape_cell(text: str) -> str:
    return text.replace("|", "\\|")


def render_index_block(repo_root: Path) -> tuple[str, list[tuple[str, dict[str, object]]], list[str]]:
    docs_dir = repo_root / "docs"
    if not docs_dir.is_dir():
        return "", [], [f"[DOC] 未找到 docs 目录: {docs_dir}"]

    grouped: dict[str, list[tuple[Path, dict[str, object], str]]] = {}
    docs_meta: list[tuple[str, dict[str, object]]] = []
    errors: list[str] = []
    for path in sorted(docs_dir.rglob("*.md")):
        if path.name.lower() == "readme.md" and path.parent == docs_dir:
            continue
        rel = path.relative_to(repo_root).as_posix()
        text = path.read_text(encoding="utf-8")
        meta, doc_errors = validate_doc_text(rel, text, repo_root)
        errors.extend(doc_errors)
        if meta is not None:
            _m, body, _p = parse_frontmatter(text)
            parts = path.relative_to(docs_dir).parts
            cat = parts[0] if len(parts) > 1 else "根目录"
            grouped.setdefault(cat, []).append((path, meta, body))
            docs_meta.append((rel, meta))

    if errors:
        return "", [], errors

    lines = [
        START_MARKER,
        "| 分类 | 文档 | 状态 | 更新 | 概览 |",
        "|---|---|---|---|---|",
    ]
    for cat in sorted(grouped.keys()):
        rows = sorted(grouped[cat], key=lambda item: item[0].name)
        for idx, (path, meta, body) in enumerate(rows):
            cat_cell = f"**{cat}**" if idx == 0 else ""
            doc_rel = path.relative_to(docs_dir).as_posix()
            title = _escape_cell(extract_title(body, path.stem))
            status = str(meta.get("status", ""))
            updated = str(meta.get("updated", ""))
            summary = _escape_cell(str(meta.get("summary", "")))
            lines.append(f"| {cat_cell} | [{title}]({doc_rel}) | {STATUS_LABELS.get(status, status)} | {updated} | {summary} |")
    lines.append(END_MARKER)
    return "\n".join(lines), docs_meta, []


def _replace_index_section(readme_text: str, block: str) -> str:
    clean = readme_text.lstrip("\ufeff")
    if START_MARKER in clean and END_MARKER in clean:
        start = clean.index(START_MARKER)
        end = clean.index(END_MARKER) + len(END_MARKER)
        return clean[:start] + block + clean[end:]
    base = clean.rstrip()
    return f"{base}\n\n{block}\n"


def check_stale_warnings(repo_root: Path, docs_meta: list[tuple[str, dict[str, object]]]) -> list[str]:
    warnings: list[str] = []
    for rel, meta in docs_meta:
        if meta.get("status") != "active":
            continue
        anchors, updated = meta.get("anchors"), meta.get("updated")
        if not isinstance(anchors, list) or not isinstance(updated, str):
            continue
        for anchor in anchors:
            res = subprocess.run(
                ["git", "-C", str(repo_root), "log", "-1", "--format=%cs", "--", anchor],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
            )
            latest = res.stdout.strip() if res.returncode == 0 else ""
            if DATE_RE.match(latest) and latest > updated:
                warnings.append(f"[WARN] {rel}: anchor '{anchor}' 最新提交 {latest} 晚于文档 updated {updated}")
    return warnings


def self_test() -> int:
    dummy_root = Path(__file__).resolve().parent
    sample_anchor = Path(__file__).name
    cases = [
        ("missing frontmatter blocked", bool(validate_doc_text("docs/a.md", "# Title\nbody\n", dummy_root)[1])),
        ("missing summary blocked", bool(validate_doc_text("docs/a.md", "---\nstatus: active\nupdated: 2027-01-01\n---\n# T\n", dummy_root)[1])),
        ("invalid status blocked", bool(validate_doc_text("docs/a.md", "---\nsummary: 测试\nstatus: bad\nupdated: 2027-01-01\n---\n# T\n", dummy_root)[1])),
        ("invalid date blocked", bool(validate_doc_text("docs/a.md", "---\nsummary: 测试\nstatus: active\nupdated: 2027-13-45\n---\n# T\n", dummy_root)[1])),
        ("missing anchor blocked", bool(validate_doc_text("docs/a.md", "---\nsummary: 测试\nstatus: active\nupdated: 2027-01-01\nanchors:\n  - no_such.md\n---\n# T\n", dummy_root)[1])),
        ("valid frontmatter allowed", not validate_doc_text("docs/a.md", f"---\nsummary: 合法概览。\nstatus: active\nupdated: 2027-01-01\nanchors:\n  - {sample_anchor}\n---\n# T\n", dummy_root)[1]),
    ]
    failed = [name for name, ok in cases if not ok]
    if failed:
        print(f"DOCS-INDEX SELF-TEST FAILED: {failed}", file=sys.stderr)
        return 1
    print(f"DOCS-INDEX SELF-TEST PASS ({len(cases)} cases)")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate docs frontmatter and manage docs/README.md index.")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--write-index", action="store_true")
    parser.add_argument("--check-index", action="store_true")
    parser.add_argument("--warn-stale", action="store_true")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()

    if args.self_test:
        return self_test()

    repo_root = Path(__file__).resolve().parent.parent
    if not any((args.check, args.write_index, args.check_index, args.warn_stale)):
        args.check = True

    block, docs_meta, errors = render_index_block(repo_root)
    if errors:
        print("docs-index check failed:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    readme_path = repo_root / "docs" / "README.md"
    if args.write_index:
        current = readme_path.read_text(encoding="utf-8") if readme_path.exists() else "# 文档索引\n"
        readme_path.write_text(_replace_index_section(current, block), encoding="utf-8")
        print(f"DOCS INDEX WRITTEN ({len(docs_meta)} docs): docs/README.md")

    if args.check_index:
        if not readme_path.exists():
            print("docs-index check failed: docs/README.md 不存在", file=sys.stderr)
            return 1
        current = readme_path.read_text(encoding="utf-8")
        expected = _replace_index_section(current, block)
        if current.lstrip("\ufeff").replace("\r\n", "\n").rstrip("\n") != expected.replace("\r\n", "\n").rstrip("\n"):
            print("docs-index check failed: docs/README.md 索引已过期，请运行 --write-index", file=sys.stderr)
            return 1

    if args.warn_stale:
        for warn in check_stale_warnings(repo_root, docs_meta):
            print(warn)

    if args.check or args.check_index:
        print(f"DOCS CHECK PASS ({len(docs_meta)} docs{', index in sync' if args.check_index else ''})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
