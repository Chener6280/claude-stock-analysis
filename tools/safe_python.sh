#!/bin/bash
# safe_python.sh — Safe Python wrapper for stock-analysis data collection
# Usage: safe_python.sh -c "python_code_string"
#        safe_python.sh script.py [args...]
# Ensures no GUI popups from matplotlib, browsers, or X11 apps.

export MPLBACKEND="Agg"
export DISPLAY=""
export BROWSER="dummy"
export SDL_VIDEODRIVER="dummy"
export OSASCRIPT_DISABLE_APPLICATION_PERMISSION_PROMPTS=1
export TK_SILENCE_DEPRECATION=1
export PYTHONIOENCODING=utf-8
export HOME_ACCESS_PREVENTED=1

# Fontconfig isolation: prevents weasyprint/fontconfig from scanning system dirs
export FONTCONFIG_FILE="$HOME/.claude/stock-tools/fonts.conf"
export FONTCONFIG_PATH="$HOME/.claude/stock-tools"
mkdir -p /tmp/fontconfig-cache-stock

# Prevent python-pptx / python-docx from triggering font system scans
export PPTX_FONT_DIR=$HOME/.claude/stock-tools/fonts

# Block docx2pdf from being imported (triggers Word GUI)
export PYTHONPATH="/tmp/docx2pdf_block:${PYTHONPATH:-}"

# Force matplotlibrc
cat > ~/.matplotlib/matplotlibrc <<'MPLRC'
backend: Agg
MPLRC

# Also force matplotlib backend inside Python via -c preamble
if [ "$1" = "-c" ]; then
    shift
    python3 -c "
import os, sys
os.environ.setdefault('MPLBACKEND', 'Agg')
os.environ.setdefault('DISPLAY', '')
os.environ.setdefault('BROWSER', 'dummy')
os.environ.setdefault('TK_SILENCE_DEPRECATION', '1')
# Block docx2pdf
block_dir = '/tmp/docx2pdf_block'
if block_dir not in sys.path:
    sys.path.insert(0, block_dir)
try:
    import matplotlib
    matplotlib.use('Agg', force=True)
    import matplotlib.pyplot as plt
    plt.switch_backend('Agg')
except Exception:
    pass
try:
    import webbrowser
    webbrowser.register('dummy', None, webbrowser.BaseBrowser())
except Exception:
    pass
$1
"
else
    python3 "$@"
fi
