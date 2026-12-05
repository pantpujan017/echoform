"""Application state and lifecycle of the Echoform main window."""

import wx

from chats import Chats
from conversation import ConversationActions
from macos import data_dir
from screen_actions import ScreenActions
from speech import Hotkeys, Voice
from vision import Vision
from voice_actions import VoiceActions
from workspace_view import build_workspace


class Panel(ConversationActions, ScreenActions, VoiceActions, wx.Frame):
    def __init__(self,register_shortcut=True,history_path=None):
        super().__init__(None,title="Echoform · Screen companion",size=(610,550))
        self.previous_image = None
        self.snapshot = None
        self.version = 0
        self.running = False
        self.listener = None
        self.last_recording = None
        self.playback = None
        self.languages={"English":"en","Automatic":"auto","Nepali":"ne","Hindi":"hi","Spanish":"es","French":"fr","German":"de"}
        self.config=wx.Config("Echoform")
        self.chats=Chats(history_path or data_dir()/"chats.sqlite3")
        existing=self.chats.list()
        self.chat=self.config.ReadInt("selectedChat",0)
        if self.chat not in dict(existing):self.chat=existing[0][0] if existing else self.chats.create()
        self.last_guidance=""
        self.speech_language=self.config.Read("speechLanguage","en")
        if self.speech_language not in self.languages.values():self.speech_language="en"
        self.speech_model=self.config.Read("speechModel","small")
        if self.speech_model not in ("base","small"):self.speech_model="small"
        self.command_mode=False
        self.microphone = "default" 
        self.vision = Vision()
        self.voice = Voice()
        self.SetTitle("Echoform | Screen companion")
        area = wx.GetClientDisplayRect()
        self.SetSize((min(self.FromDIP(1060),area.width),min(self.FromDIP(750),area.height)))
        self.SetMinSize((min(self.FromDIP(450),area.width),min(self.FromDIP(390),area.height)))
        build_workspace(self)
        self.hotkeys = Hotkeys({
            "<cmd>+<alt>+<f8>": lambda: wx.CallAfter(self.capture,None),
            "<cmd>+<shift>+m": lambda: wx.CallAfter(self.dictate,None),
            "<cmd>+<shift>+<space>": lambda: wx.CallAfter(self.dictate,None,True),
        }) if register_shortcut else None
        self.shortcut = self.hotkeys is not None and self.hotkeys.active
        if register_shortcut and not self.shortcut:
            self.output.SetValue("Global shortcuts unavailable. Allow Accessibility for your terminal or Python in System Settings, then restart Echoform.")
        self.Bind(wx.EVT_CLOSE,self.close)

    def open_page(self,index):
        self.tabs.SetSelection(index)
        if index==1 and self.controls.GetCount():
            self.controls.SetFocus()
        elif index==0 and self.snapshot:
            self.question.SetFocus()
        else:
            self.tabs.SetFocus()

    def refresh_actions(self):
        captured=self.snapshot is not None
        listening=self.listener is not None
        self.mic_button.SetLabel("Cancel &dictation" if listening else "&Dictate")
        self.command_button.Enable(not self.running)
        self.language_choice.Enable(not listening)
        self.model_choice.Enable(not listening)
        self.change_button.Enable(captured and not listening and not self.running)
        self.error_button.Enable(captured and not listening and not self.running)
        self.find.Enable(captured)
        self.mic_button.Enable(not self.running)
        self.replay.Enable(not listening)
        self.scan_button.Enable(captured and not self.running and not listening)
        self.ask_button.Enable(not self.running and not listening)
        self.question.Enable(True)
        index=self.controls.GetSelection()
        selected=captured and 0<=index<len(self.snapshot[2])
        self.preview_button.Enable(selected)
        self.live_button.Enable(selected)
        if selected:
            self.position.SetLabel(self.location(self.snapshot[2][index][2]))
        else:
            self.position.SetLabel("No controls found." if captured else "Capture a window to list its controls.")
        count=self.controls.GetCount()
        self.tabs.SetPageText(1,f"Controls ({count})" if captured else "Controls")
        self.SetStatusText("Dictating locally..." if listening else "Analyzing locally..." if self.running else "Window captured" if captured else "Ready to capture")

    def tell(self,text):
        self.refresh_actions()
        self.last_guidance=text
        if self.chats.transcript(self.chat):self.SetStatusText(text.splitlines()[0][:160] if text else "")
        else:self.output.SetValue(text)
        if self.audio.GetValue(): self.voice.Speak(text,3)

    def close(self,event):
        self.stop_playback()
        self.cancel_listener()
        self.version+=1
        if self.hotkeys: self.hotkeys.stop()
        self.voice.close()
        self.vision.close()
        self.chats.db.close()
        self.Destroy()
