"""Platform entry point for the shared desktop workspace."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "desktop"))
import echoform_workspace as workspace

import wx

def mac_menus(frame):
    menu_bar=wx.MenuBar()
    navigate=wx.Menu()
    for label,handler in (
        ("&New chat\tCtrl+N",frame.new_chat),
        ("Chat &history\tCtrl+H",frame.focus_chats),
        ("&Ask page\tCtrl+1",lambda e:frame.open_page(0)),
        ("&Window page\tCtrl+2",lambda e:frame.open_page(1)),
        ("&Preview\tCtrl+3",lambda e:frame.open_page(2)),
        ("&Dictate question",frame.dictate),
        ("Summarize chat",lambda e:frame.run_command("summarize chat")),
        ("Stop audio\tEsc",frame.stop_audio),
    ):
        item=navigate.Append(wx.ID_ANY,label)
        frame.Bind(wx.EVT_MENU,handler,item)
    menu_bar.Append(navigate,"&Navigate")
    voice_menu=wx.Menu()
    for label,callback in (("Voice &command",lambda e:frame.dictate(e,True)),
                           ("Command &help",lambda e:frame.run_command("help")),
                           ("Choose &microphone...",frame.choose_microphone),
                           ("Dictation &language...",frame.choose_language),
                           ("Play last &recording",frame.play_recording)):
        frame.Bind(wx.EVT_MENU,callback,voice_menu.Append(wx.ID_ANY,label))
    menu_bar.Append(voice_menu,"&Voice")
    frame.SetMenuBar(menu_bar)
    frame.CreateStatusBar()

def build_workspace(frame):
    workspace.build_workspace(frame, "Cmd+Option+F8", mac_menus)
