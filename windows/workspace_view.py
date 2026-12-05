"""Platform entry point for the shared desktop workspace."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "desktop"))
import echoform_workspace as workspace

GUIDE = workspace.WINDOWS_GUIDE

def build_workspace(frame):
    workspace.build_workspace(frame, "Ctrl+Alt+F8", workspace.windows_menus)
