"""
Import this module at the top of any data collection script
to prevent matplotlib / GUI popups on macOS.
"""
import os
import sys

# Force non-interactive matplotlib backend
os.environ.setdefault("MPLBACKEND", "Agg")
os.environ.setdefault("DISPLAY", "")

try:
    import matplotlib
    matplotlib.use("Agg", force=True)
except Exception:
    pass

try:
    # Prevent akshare / other libs from opening browser windows
    import webbrowser
    webbrowser.register("dummy", None, webbrowser.BaseBrowser())
    os.environ.setdefault("BROWSER", "dummy")
except Exception:
    pass

print("[anti_popup] GUI popups disabled for headless execution.")
