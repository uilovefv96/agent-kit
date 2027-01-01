#!/usr/bin/env bash
set -euo pipefail

DRY_RUN=0
if [ "${1:-}" = "--dry-run" ]; then
  DRY_RUN=1
fi

KIT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
CORE_FILE="$KIT_ROOT/rules/global-core.md"
LOCAL_FILE="$KIT_ROOT/rules/local-anchors.md"

if [ ! -f "$CORE_FILE" ]; then
  echo "缺少 $CORE_FILE" >&2
  exit 1
fi

TMP_BODY="$(mktemp)"
trap 'rm -f "$TMP_BODY"' EXIT
cat "$CORE_FILE" > "$TMP_BODY"
if [ -f "$LOCAL_FILE" ]; then
  printf '\n\n' >> "$TMP_BODY"
  cat "$LOCAL_FILE" >> "$TMP_BODY"
  echo "[INFO] 已检测到本机覆盖层 rules/local-anchors.md，将一并合并"
fi

AG_RULE="$HOME/.gemini/config/plugins/migrated-settings/rules/codex.md"
CODEX_RULE="$HOME/.codex/AGENTS.md"

if [ "$DRY_RUN" -eq 1 ]; then
  echo "[DRY-RUN] WRITE $AG_RULE"
  echo "[DRY-RUN] WRITE $CODEX_RULE"
else
  mkdir -p "$(dirname "$AG_RULE")" "$(dirname "$CODEX_RULE")"
  { printf -- '---\ntrigger: always_on\n---\n\n'; cat "$TMP_BODY"; } > "$AG_RULE"
  cp "$TMP_BODY" "$CODEX_RULE"
  echo "[WRITE] $AG_RULE"
  echo "[WRITE] $CODEX_RULE"
fi

for sdir in "$KIT_ROOT"/skills/*; do
  [ -d "$sdir" ] || continue
  sname="$(basename "$sdir")"
  for troot in "$HOME/.gemini/config/skills" "$HOME/.codex/skills"; do
    dst="$troot/$sname"
    if [ "$DRY_RUN" -eq 1 ]; then
      echo "[DRY-RUN] COPY SKILL $sdir -> $dst"
    else
      mkdir -p "$dst"
      cp -R "$sdir"/. "$dst"/
      echo "[COPY] SKILL $sname -> $dst"
    fi
  done
done

HOOK_SRC="$KIT_ROOT/templates/safety-guard.py"
HOOK_DST="$HOME/.gemini/config/hooks/safety-guard.py"
if [ "$DRY_RUN" -eq 1 ]; then
  echo "[DRY-RUN] COPY HOOK $HOOK_SRC -> $HOOK_DST"
  echo "DRY-RUN COMPLETE (no files modified)"
else
  mkdir -p "$(dirname "$HOOK_DST")"
  cp "$HOOK_SRC" "$HOOK_DST"
  echo "[COPY] HOOK $HOOK_DST"
  echo "INSTALL COMPLETE"
fi
