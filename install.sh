#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CLAUDE_DIR="${CLAUDE_DIR:-$HOME/.claude}"
SKILL_DIR="$CLAUDE_DIR/skills"
COMMAND_DIR="$CLAUDE_DIR/commands"
TOOL_DIR="$CLAUDE_DIR/stock-tools"

uname_s="$(uname -s)"
case "$uname_s" in
  Darwin*) echo "[install] Detected macOS; recommended CJK font: PingFang or STHeiti" ;;
  Linux*) echo "[install] Detected Linux; recommended CJK font: Noto Sans CJK or Source Han Sans" ;;
  *) echo "[install] Unknown OS; please configure CJK fonts manually if rendering fails" ;;
esac

mkdir -p "$SKILL_DIR" "$COMMAND_DIR" "$TOOL_DIR"

echo "[install] Copying skill, command, and tools..."
cp -R "$REPO_DIR/skills/a-stock-data" "$SKILL_DIR/"
cp "$REPO_DIR/commands/stock-analysis.md" "$COMMAND_DIR/"
cp -R "$REPO_DIR/tools/"* "$TOOL_DIR/"

if [ -f "$TOOL_DIR/fonts.conf" ]; then
  sed -i.bak "s|__STOCK_TOOLS_DIR__|$TOOL_DIR|g" "$TOOL_DIR/fonts.conf"
  rm -f "$TOOL_DIR/fonts.conf.bak"
fi

echo "[install] Installing base Python dependencies..."
python3 -m pip install -r "$REPO_DIR/requirements.txt"

cat <<EOF

[install] Done.

Smoke test:
  python3 -m astock_pipeline --help
  python3 -m astock_pipeline collect --code 600519 --name 贵州茅台 --skip-kronos --skip-backtest

Optional:
  python3 -m pip install -r requirements-dev.txt
  python3 -m pip install -r requirements-kronos.txt

Fonts are not copied by this script. Configure local CJK fonts for document rendering if needed.
EOF
