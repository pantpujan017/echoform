"""Launch the Echoform Windows companion."""

import ctypes
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "packages"))
ctypes.windll.user32.SetProcessDpiAwarenessContext(-4)

import wx
from main_window import Panel
from window_capture import user32


if __name__=="__main__":
    app=wx.App(False)
    instance = wx.SingleInstanceChecker("EchoformWindows-"+wx.GetUserId())
    if instance.IsAnotherRunning():
        hwnd = user32.FindWindowW(None,"Echoform | Screen companion")
        if hwnd:
            user32.ShowWindow(hwnd,9)
            user32.SetForegroundWindow(hwnd)
        sys.exit(0)
    Panel().Show()
    app.MainLoop()
