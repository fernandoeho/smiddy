#!/usr/bin/env bash
set -euo pipefail

SMIDDY_ROOT="$(cd "$(dirname "$0")" && pwd)"

# ── defaults ──────────────────────────────────────────────────────────────────
TARGET_DIR="$PWD"
INSTALL_CLAUDE=false
INSTALL_COPILOT=false
FORCE=false

# ── helpers ───────────────────────────────────────────────────────────────────
usage() {
  cat <<EOF
Usage: install.sh [TARGET_DIR] [OPTIONS]

Installs the Smiddy pipeline framework into a project directory.

Arguments:
  TARGET_DIR        Destination project root (default: current directory)

Options:
  --claude          Install Claude Code adapter only (.claude/CLAUDE.md)
  --copilot         Install GitHub Copilot adapter only (.github/copilot-instructions.md)
  --all             Install both adapters (default when neither flag is given)
  --force           Overwrite existing files
  -h, --help        Show this help message

Examples:
  install.sh                        # install into current directory (both adapters)
  install.sh ~/projects/myapp       # install into a specific directory
  install.sh ~/projects/myapp --claude --force
EOF
}

log()  { printf '  \033[32m✓\033[0m %s\n' "$1"; }
warn() { printf '  \033[33m~\033[0m %s (skipped — use --force to overwrite)\n' "$1"; }
note() { printf '  \033[33m!\033[0m %s\n' "$1"; }
err()  { printf '  \033[31m✗\033[0m %s\n' "$1" >&2; }

copy_file() {
  local src="$1"
  local dest="$2"

  if [[ -e "$dest" ]] && [[ "$FORCE" == false ]]; then
    warn "$dest"
    return
  fi

  mkdir -p "$(dirname "$dest")"
  cp "$src" "$dest"
  log "$dest"
}

copy_dir() {
  local src_dir="$1"   # relative to SMIDDY_ROOT
  local dest_dir="$2"  # absolute destination

  while IFS= read -r -d '' src_file; do
    local relative="${src_file#"$SMIDDY_ROOT/$src_dir/"}"
    copy_file "$src_file" "$dest_dir/$src_dir/$relative"
  done < <(find "$SMIDDY_ROOT/$src_dir" -type f -not -path '*/__pycache__/*' -print0)
}

# Projects often have their own instructions file already. Skipping it silently
# would leave Smiddy installed but never loaded.
copy_adapter() {
  local src="$1"
  local dest="$2"

  if [[ -e "$dest" ]] && [[ "$FORCE" == false ]] && ! cmp -s "$src" "$dest"; then
    note "$dest already exists and was left alone. Merge in the contents of $src, or the assistant won't load Smiddy"
    return
  fi
  copy_file "$src" "$dest"
}

# ── argument parsing ──────────────────────────────────────────────────────────
for arg in "$@"; do
  case "$arg" in
    --claude)  INSTALL_CLAUDE=true ;;
    --copilot) INSTALL_COPILOT=true ;;
    --all)     INSTALL_CLAUDE=true; INSTALL_COPILOT=true ;;
    --force)   FORCE=true ;;
    -h|--help) usage; exit 0 ;;
    -*) err "Unknown option: $arg"; usage; exit 1 ;;
    *)  TARGET_DIR="$arg" ;;
  esac
done

# default: install both adapters if neither flag was specified
if [[ "$INSTALL_CLAUDE" == false && "$INSTALL_COPILOT" == false ]]; then
  INSTALL_CLAUDE=true
  INSTALL_COPILOT=true
fi

TARGET_DIR="$(cd "$TARGET_DIR" 2>/dev/null && pwd)" || {
  err "Target directory does not exist: $TARGET_DIR"
  exit 1
}

# ── main ──────────────────────────────────────────────────────────────────────
echo
echo "Installing Smiddy into: $TARGET_DIR"
echo

echo "── Pipeline files ───────────────────────────────────────────"
for dir in context specs prompts docs governance tools; do
  copy_dir "$dir" "$TARGET_DIR/.smiddy"
done

if [[ "$INSTALL_CLAUDE" == true ]]; then
  echo
  echo "── Claude Code adapter ──────────────────────────────────────"
  copy_adapter "$SMIDDY_ROOT/.claude/CLAUDE.md" "$TARGET_DIR/.claude/CLAUDE.md"
fi

if [[ "$INSTALL_COPILOT" == true ]]; then
  echo
  echo "── GitHub Copilot adapter ───────────────────────────────────"
  copy_adapter "$SMIDDY_ROOT/.github/copilot-instructions.md" "$TARGET_DIR/.github/copilot-instructions.md"
  if [[ -e "$TARGET_DIR/.copilot/instructions.md" ]]; then
    note "$TARGET_DIR/.copilot/instructions.md is from an older Smiddy version and is not read by Copilot; you can delete it"
  fi
fi

echo
echo "Done. Next steps:"
echo "  1. Fill in the context files (run once for existing projects):"
echo "     a. Stack:         read .smiddy/prompts/setup/stack-discovery.md"
echo "     b. Architecture:  read .smiddy/prompts/setup/architecture-discovery.md"
echo "     c. Standards:     read .smiddy/prompts/setup/standards-discovery.md"
echo "     (For new projects, skip (b) and (c) — the pipeline fills these in as you build.)"
echo "  2. Create .smiddy/specs/<yyyy-mm-dd>-<feature>/ based on your raw requirements (Phase 01)."
echo "  3. Run the phases in order. See .smiddy/docs/ for invocation patterns."
echo
