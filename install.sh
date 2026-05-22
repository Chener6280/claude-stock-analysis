#!/bin/bash
set -euo pipefail

# Install script for claude-stock-analysis toolkit
# This sets up the tools directory and configures paths for your local machine.

TARGET_DIR="${1:-$HOME/.claude/stock-tools}"
REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "[install] Installing stock-analysis tools to $TARGET_DIR ..."
mkdir -p "$TARGET_DIR"

# Copy tools
cp -R "$REPO_DIR/tools/"* "$TARGET_DIR/"

# Create fonts directory if not exists
mkdir -p "$TARGET_DIR/fonts"

# Rewrite fonts.conf with actual path
sed -i.bak "s|__STOCK_TOOLS_DIR__|$TARGET_DIR|g" "$TARGET_DIR/fonts.conf"
rm -f "$TARGET_DIR/fonts.conf.bak"

echo "[install] Tools installed to $TARGET_DIR"
echo "[install] fonts.conf path configured: $TARGET_DIR/fonts"
echo ""
echo "Next steps:"
echo "  1. Copy your Chinese fonts (.ttf/.ttc) into $TARGET_DIR/fonts/"
echo "     (e.g. PingFang.ttc, STHeiti.ttf, SourceHanSansSC.otf)"
echo "  2. Copy skill files:"
echo "     cp -R $REPO_DIR/skills/* ~/.claude/skills/"
echo "     cp -R $REPO_DIR/commands/* ~/.claude/commands/"
echo "  3. Install Python dependencies:"
echo "     pip install weasyprint markdown python-pptx python-docx mootdx akshare requests pandas stockstats --break-system-packages"
echo ""
echo "  4. Optional: create output directory:"
echo "     mkdir -p ~/stock"
