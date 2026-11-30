#!/usr/bin/env bash
# Packs the MMS agent setup (gitignored repo docs, ~/.claude agents, skills and rules, project memory) into one archive.
set -euo pipefail

REPOS="${REPOS:-/Volumes/道具/GitHub}"
CLAUDE_DIR="${CLAUDE_DIR:-$HOME/.claude}"
MEMORY_DIR="${MEMORY_DIR:-$CLAUDE_DIR/projects/-Volumes----GitHub-mms-pack/memory}"
OUT="${1:-$PWD/mms-agent-tools-$(date +%Y%m%d-%H%M).tar.gz}"

STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT
ROOT="$STAGE/mms-agent-tools"
mkdir -p "$ROOT/repos" "$ROOT/claude" "$ROOT/memory"

count=0
for repo in "$REPOS"/mms-*; do
    [ -d "$repo/.git" ] || continue
    name="$(basename "$repo")"
    files="$(git -C "$repo" ls-files --others --ignored --exclude-standard -- '*.md' \
        | grep -v -E '(^|/)(build|run|\.gradle|node_modules|target)/' || true)"
    [ -n "$files" ] || continue
    while IFS= read -r rel; do
        mkdir -p "$ROOT/repos/$name/$(dirname "$rel")"
        cp -p "$repo/$rel" "$ROOT/repos/$name/$rel"
        count=$((count + 1))
    done <<< "$files"
done

for item in CLAUDE.md settings.json agents skills scripts commands; do
    if [ -e "$CLAUDE_DIR/$item" ]; then
        cp -Rp "$CLAUDE_DIR/$item" "$ROOT/claude/$item"
    fi
done

find "$ROOT/claude" \( -name __pycache__ -o -name .DS_Store \) -prune -exec rm -rf {} +

if [ -d "$MEMORY_DIR" ]; then
    cp -Rp "$MEMORY_DIR/." "$ROOT/memory/"
fi

{
    echo "exported_at=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
    echo "source_repos=$REPOS"
    echo "source_claude=$CLAUDE_DIR"
    echo "source_memory=$MEMORY_DIR"
    echo "repo_docs=$count"
} > "$ROOT/MANIFEST.txt"

cp -p "$(dirname "$0")/restore-agent-tools.sh" "$ROOT/restore-agent-tools.sh"

tar -czf "$OUT" -C "$STAGE" mms-agent-tools
echo "Wrote $OUT ($count repo docs, $(ls "$ROOT/memory" | wc -l | tr -d ' ') memory files)"
