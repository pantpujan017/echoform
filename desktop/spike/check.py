"""Run from the repository with the same Python used by the Windows launcher."""
import sys
import time
from pathlib import Path

start = time.perf_counter()
root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / "windows/packages"))
import wx
import wx.html2 as web

app = wx.App(False)
backend = web.WebViewBackendEdge
available = web.WebView.IsBackendAvailable(backend)
print("wxPython", wx.version(), "Edge available", available, flush=True)
if not available:
    sys.exit(1)
frame = wx.Frame(None, title="Echoform feasibility check")
panel = wx.Panel(frame)
view = web.WebView.New(backend=backend)
menu = wx.Menu()
item = menu.Append(wx.ID_ANY, "New chat\tCtrl+N")
bar = wx.MenuBar()
bar.Append(menu, "Chat")
frame.SetMenuBar(bar)
frame.Bind(wx.EVT_MENU, lambda e: print("Native accelerator received", flush=True), item)
page = Path(__file__).with_name("index.html").as_uri()

def created(event):
    print("Handler registered", view.AddScriptMessageHandler("echoform"), flush=True)
    view.LoadURL(page)

def loaded(event):
    if event.GetURL() == page:
        print("Local page loaded in", round(time.perf_counter()-start, 2), "seconds", flush=True)
        view.SetFocus()
        view.RunScriptAsync("document.querySelector('button').click()")

def message(event):
    print("From page:", event.GetString(), flush=True)
    if event.GetString() == "button":
        view.RunScriptAsync("insertDictation('Hello from Echoform')")
    elif event.GetString() == "new_chat":
        frame.ProcessWindowEvent(wx.CommandEvent(wx.EVT_MENU.typeId, item.GetId()))
    elif event.GetString() == "Hello from Echoform":
        simulator = wx.UIActionSimulator()
        simulator.Text(b" typed")
        wx.CallLater(450, simulator.Char, ord("N"), wx.MOD_CONTROL)
        wx.CallLater(900, view.RunScriptAsync, "echoform.postMessage(document.querySelector('textarea').value)")
        if "--manual" not in sys.argv:
            wx.CallLater(1800, frame.Close)

view.Bind(wx.PyEventBinder(web.wxEVT_WEBVIEW_CREATED, 1), created)
view.Bind(web.EVT_WEBVIEW_LOADED, loaded)
view.Bind(web.EVT_WEBVIEW_SCRIPT_MESSAGE_RECEIVED, message)
view.Create(panel)
layout = wx.BoxSizer(wx.VERTICAL)
layout.Add(view, 1, wx.EXPAND)
panel.SetSizer(layout)
frame.Show()
frame.Raise()
if "--manual" not in sys.argv:
    wx.CallLater(15000, lambda: frame.Close() if frame else None)
app.MainLoop()
