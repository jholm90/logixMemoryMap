"""Double-click launcher for the L5X Memory Analyzer UI -- no command prompt.

Runs the code in this repository, not an installed copy, so a `git pull` takes
effect at the next launch; a server still running older code is replaced. The
dependencies come from the environment Setup.cmd made. Starts the server with no file
pre-loaded -- use the File Open... button in the browser once it opens.

To make a desktop shortcut: right-click this file ->
Send to -> Desktop (create shortcut). Windows runs .pyw files with
pythonw.exe by default, which has no console window, so double-clicking the
shortcut just opens your browser straight to the tool.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from l5x_memory_analyzer.ui.server import run  # noqa: E402

# One server however many times the shortcut is clicked; it exits 60 minutes after
# the last browser tab closes.
if __name__ == "__main__":
    run(None, open_browser=True, idle_exit_minutes=60)
