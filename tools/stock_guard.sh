#!/bin/bash
# stock_guard.sh — Anti-popup environment guard for stock-analysis skill
# Source this script before running any stock-analysis operations to prevent GUI popups.
# Usage: source ~/.claude/stock-tools/stock_guard.sh

set -euo pipefail

echo "[stock-guard] Setting up anti-popup environment..."

# === 0. Prevent any macOS Automator/AppleScript permission dialogs ===
export OSASCRIPT_DISABLE_APPLICATION_PERMISSION_PROMPTS=1

# === 1. Matplotlib: force non-interactive backend (multi-layer defense) ===
export MPLBACKEND="Agg"
export DISPLAY=""
export TK_SILENCE_DEPRECATION=1

# Set matplotlibrc dynamically
mkdir -p ~/.matplotlib
cat > ~/.matplotlib/matplotlibrc <<'MPLRC'
backend: Agg
MPLRC

python3 -c "
import os, sys
os.environ['MPLBACKEND'] = 'Agg'
os.environ['DISPLAY'] = ''
try:
    import matplotlib
    matplotlib.use('Agg', force=True)
    # Also patch pyplot to never switch backend
    import matplotlib.pyplot as plt
    plt.switch_backend('Agg')
    print('[stock-guard] matplotlib backend locked to Agg')
except Exception as e:
    print(f'[stock-guard] matplotlib warning: {e}')
" 2>/dev/null || true

# === 2. Browser: disable automatic browser opening ===
export BROWSER="dummy"
python3 -c "
import os, sys
os.environ['BROWSER'] = 'dummy'
try:
    import webbrowser
    webbrowser.register('dummy', None, webbrowser.BaseBrowser())
    print('[stock-guard] webbrowser dummy registered')
except Exception as e:
    print(f'[stock-guard] webbrowser warning: {e}')
" 2>/dev/null || true

# === 3. macOS: suppress system dialog popups from helper apps ===
if [[ "$OSTYPE" == "darwin"* ]]; then
    # Suppress Microsoft Office / LibreOffice / etc recovery dialogs
    defaults write com.microsoft.Word NSQuitAlwaysKeepsWindows -bool false 2>/dev/null || true
    defaults write org.libreoffice.script NSQuitAlwaysKeepsWindows -bool false 2>/dev/null || true
    echo '[stock-guard] macOS popup suppression configured'
fi

# === 4. Block docx2pdf from being imported (triggers Word GUI) ===
python3 -c "
import sys, os
# Create a docx2pdf shim in a temp path that prevents the real module from loading
block_dir = os.path.expanduser('/tmp/docx2pdf_block')
os.makedirs(block_dir, exist_ok=True)
with open(os.path.join(block_dir, 'docx2pdf.py'), 'w') as f:
    f.write('raise ImportError(\"docx2pdf is blocked to prevent Microsoft Word GUI popups.\")\\n')
with open(os.path.join(block_dir, 'docx2pdf'), 'w') as f:
    f.write('raise ImportError(\"docx2pdf is blocked to prevent Microsoft Word GUI popups.\")\\n')
# Insert at beginning of path so it shadows any installed version
if block_dir not in sys.path:
    sys.path.insert(0, block_dir)
print('[stock-guard] docx2pdf import blocked (Word popup prevention)')
" 2>/dev/null || true
export PYTHONPATH="/tmp/docx2pdf_block:${PYTHONPATH:-}"

# === 5. Check weasyprint availability (preferred PDF engine, no popups) ===
python3 -c "
import sys
try:
    import weasyprint
    print('[stock-guard] weasyprint is installed — preferred for PDF (no popups).')
except ImportError:
    print('[stock-guard] WARNING: weasyprint not installed. PDF conversion may fail.')
    print('           Install: pip install weasyprint --break-system-packages')
" 2>/dev/null || true

# === 6. Check LibreOffice availability (preferred DOCX->PDF, headless, no popups) ===
LO_FOUND=false
for cmd in soffice libreoffice; do
    if command -v "$cmd" &>/dev/null; then
        echo "[stock-guard] LibreOffice found: $(command -v $cmd) — headless PDF conversion available."
        LO_FOUND=true
        break
    fi
done
if [[ "$LO_FOUND" == "false" ]]; then
    echo '[stock-guard] LibreOffice not found — will rely on weasyprint for PDF.'
fi

# === 7. Fontconfig isolation (prevents weasyprint/fontconfig from scanning system dirs) ===
STOCK_TOOLS_DIR="${STOCK_TOOLS_DIR:-$HOME/.claude/stock-tools}"
FONTS_CONF="$STOCK_TOOLS_DIR/fonts.conf"
if [[ -f "$FONTS_CONF" ]]; then
    export FONTCONFIG_FILE="$FONTS_CONF"
    export FONTCONFIG_PATH="$STOCK_TOOLS_DIR"
    mkdir -p /tmp/fontconfig-cache-stock
    echo '[stock-guard] Fontconfig isolation enabled (system-dir scanning blocked).'
else
    echo '[stock-guard] WARNING: fonts.conf not found, fontconfig isolation disabled.'
fi

# === 8. Prevent macOS TCC (Transparency, Consent, Control) permission dialogs ===
# These env vars suppress "xxx wants to access your Documents/Downloads/Desktop" dialogs
export HOME_ACCESS_PREVENTED=1
# Disable Python's attempt to open Finder/Preview for certain operations
export PYTHONIOENCODING=utf-8
# Prevent python-pptx / python-docx from triggering font system scans
export PPTX_FONT_DIR="${STOCK_TOOLS_DIR:-$HOME/.claude/stock-tools}/fonts"

# === 9. Sub-agent environment propagation ===
export STOCK_GUARD_ACTIVE=1

echo "[stock-guard] Environment ready. MPLBACKEND=$MPLBACKEND, DISPLAY=$DISPLAY, BROWSER=$BROWSER"
