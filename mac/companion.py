"""Launch the Echoform macOS companion. Cmd+Option+F8 captures the frontmost window."""

import sys

import AppKit
import wx

from main_window import Panel
from macos import request_permissions, show_app


if __name__ == "__main__":
    app = wx.App(False)
    app.SetAppName("Echoform")
    AppKit.NSProcessInfo.processInfo().setProcessName_("Echoform")
    instance = wx.SingleInstanceChecker("EchoformMac")
    if instance.IsAnotherRunning():
        print("Echoform is already running.")
        sys.exit(0)
    request_permissions()
    panel = Panel()
    panel.Show()
    show_app()
    panel.Raise()
    app.MainLoop()
