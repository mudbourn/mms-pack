#!/usr/bin/env bash
# Unpacks an MMS agent tools bundle onto this machine: repo docs into each repo checkout, ~/.claude files, and project memory.
set -euo pipefail

usage() {
    cat <<'EOF'
Usage: restore-agent-tools.sh --repos DIR [--pack DIR] [--live DIR] [--claude DIR] [--no-commands] [--dry-run]

  --repos DIR     folder holding the mms-* repo checkouts on this machine
  --pack DIR      the mms-pack checkout, used to place project memory (default: <repos>/mms-pack)
  --live DIR      the live server instance folder; adds a prod safety note to the global CLAUDE.md
  --claude DIR    Claude Code config folder (default: ~/.claude)
  --no-commands   skip the personal learning-toolkit slash commands
  --dry-run       print what would happen without writing anything

Run it from the unpacked bundle folder, or pass the bundle folder as BUNDLE=<dir>.
Existing files that differ are kept as <name>.bak-<timestamp>.
EOF
}

BUNDLE="${BUNDLE:-$(cd "$(dirname "$0")" && pwd)}"
REPOS=""
PACK=""
LIVE=""
CLAUDE_DIR="$HOME/.claude"
COMMANDS=1
DRY=0
STAMP="$(date +%Y%m%d-%H%M%S)"

while [ $# -gt 0 ]; do
    case "$1" in
        --repos) REPOS="$2"; shift 2 ;;
        --pack) PACK="$2"; shift 2 ;;
        --live) LIVE="$2"; shift 2 ;;
        --claude) CLAUDE_DIR="$2"; shift 2 ;;
        --no-commands) COMMANDS=0; shift ;;
        --dry-run) DRY=1; shift ;;
        -h|--help) usage; exit 0 ;;
        *) echo "Unknown option: $1" >&2; usage >&2; exit 1 ;;
    esac
done

[ -n "$REPOS" ] || { usage >&2; exit 1; }
[ -f "$BUNDLE/MANIFEST.txt" ] || { echo "No MANIFEST.txt in $BUNDLE; run this from the unpacked bundle." >&2; exit 1; }
command -v perl >/dev/null || { echo "perl is needed for the path rewrite." >&2; exit 1; }
REPOS="${REPOS%/}"
[ -d "$REPOS" ] || { echo "No folder at --repos $REPOS on this machine; run this on the machine that holds the repos." >&2; exit 1; }
if [ -n "$LIVE" ] && [ ! -d "$LIVE" ]; then
    echo "No folder at --live $LIVE on this machine; pass the live instance folder as this machine sees it." >&2
    exit 1
fi
PACK="${PACK:-$REPOS/mms-pack}"
PACK="${PACK%/}"

SRC_REPOS="$(sed -n 's/^source_repos=//p' "$BUNDLE/MANIFEST.txt")"
SRC_LIVE="/Volumes/AMP-Instances/instances/MMSLive01"

say() { echo "$@"; }
run() { if [ "$DRY" -eq 1 ]; then say "  would: $*"; else "$@"; fi; }

# Rewrites the Mac repo and live instance paths in one text file to this machine's.
rewrite() {
    local file="$1"
    [ "$DRY" -eq 1 ] && return 0
    FROM_REPOS="$SRC_REPOS" FROM_DOCS="/Users/eli3/Documents/GitHub" TO_REPOS="$REPOS" \
    FROM_LIVE="$SRC_LIVE" TO_LIVE="$LIVE" \
    perl -CSD -pi -e '
        BEGIN { %p = map { my $v = $ENV{$_}; utf8::decode($v); ($_ => $v) } qw(FROM_REPOS FROM_DOCS TO_REPOS FROM_LIVE TO_LIVE) }
        s/\Q$p{FROM_REPOS}\E/$p{TO_REPOS}/g;
        s/\Q$p{FROM_DOCS}\E/$p{TO_REPOS}/g;
        s/\Q$p{FROM_LIVE}\E/$p{TO_LIVE}/g if length $p{TO_LIVE};
    ' "$file"
}

# Copies one file into place, keeping a differing existing file as a backup, then rewrites its paths.
place() {
    local src="$1" dest="$2"
    if [ -e "$dest" ] && cmp -s "$src" "$dest"; then
        return 0
    fi
    run mkdir -p "$(dirname "$dest")"
    if [ -e "$dest" ]; then
        run mv "$dest" "$dest.bak-$STAMP"
    fi
    run cp -p "$src" "$dest"
    case "$dest" in
        *.md|*.json|*.txt|*.sh|*.html) rewrite "$dest" ;;
    esac
    say "  $dest"
}

say "Repo docs:"
for repo_dir in "$BUNDLE"/repos/*; do
    [ -d "$repo_dir" ] || continue
    name="$(basename "$repo_dir")"
    if [ ! -d "$REPOS/$name" ]; then
        say "  skipped $name: no checkout at $REPOS/$name"
        continue
    fi
    (cd "$repo_dir" && find . -type f) | while IFS= read -r rel; do
        place "$repo_dir/${rel#./}" "$REPOS/$name/${rel#./}"
    done
done

say "Claude Code config ($CLAUDE_DIR):"
for item in CLAUDE.md agents skills scripts commands; do
    src="$BUNDLE/claude/$item"
    [ -e "$src" ] || continue
    if [ "$item" = "commands" ] && [ "$COMMANDS" -eq 0 ]; then
        continue
    fi
    if [ -d "$src" ]; then
        (cd "$src" && find . -type f) | while IFS= read -r rel; do
            place "$src/${rel#./}" "$CLAUDE_DIR/$item/${rel#./}"
        done
    else
        place "$src" "$CLAUDE_DIR/$item"
    fi
done
if [ -f "$BUNDLE/claude/settings.json" ]; then
    if [ -e "$CLAUDE_DIR/settings.json" ]; then
        run cp -p "$BUNDLE/claude/settings.json" "$CLAUDE_DIR/settings.json.from-mac"
        say "  $CLAUDE_DIR/settings.json exists; the Mac copy is settings.json.from-mac to merge by hand"
    else
        place "$BUNDLE/claude/settings.json" "$CLAUDE_DIR/settings.json"
    fi
fi

PROJECT_KEY="$(printf '%s' "$PACK" | perl -CSD -pe 's/[^A-Za-z0-9]/-/g')"
MEMORY_DEST="$CLAUDE_DIR/projects/$PROJECT_KEY/memory"
say "Project memory ($MEMORY_DEST):"
for file in "$BUNDLE"/memory/*; do
    [ -f "$file" ] || continue
    place "$file" "$MEMORY_DEST/$(basename "$file")"
done

if [ -n "$LIVE" ]; then
    MARKER="## Prod machine"
    if [ "$DRY" -eq 1 ] || ! grep -qF "$MARKER" "$CLAUDE_DIR/CLAUDE.md" 2>/dev/null; then
        say "Prod safety note -> $CLAUDE_DIR/CLAUDE.md"
        if [ "$DRY" -eq 0 ]; then
            cat >> "$CLAUDE_DIR/CLAUDE.md" <<EOF

$MARKER

This machine runs the live server at \`$LIVE\`. Never change, copy into, or
delete anything under it without my explicit yes in the same message, and check
the server is stopped before swapping jars. Pack changes go through Server
Testing first. Prism Launcher instances do not exist here.
EOF
        fi
    fi
fi

say "Done. Reinstall plugins listed in settings.json (for example watch@claude-video) with /plugin on this machine."
