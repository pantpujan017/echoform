"""Application state and lifecycle of the Echoform main window."""

import os
from pathlib import Path

import comtypes.client as com
import wx

from chats import Chats
from conversation import ConversationActions
from screen_actions import ScreenActions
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
        self.chats=Chats(history_path or Path(os.environ["LOCALAPPDATA"])/"Echoform"/"chats.sqlite3")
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
        self.voice = com.CreateObject("SAPI.SpVoice",dynamic=True)
        build_workspace(self)
        self.Bind(wx.EVT_HOTKEY,self.capture,id=201)
        self.shortcut = register_shortcut and self.RegisterHotKey(201,wx.MOD_CONTROL|wx.MOD_ALT,wx.WXK_F8)
        if register_shortcut and not self.shortcut:
            self.output.SetValue("Shortcut unavailable. Close the other app using Ctrl+Alt+F8 and reopen Echoform.")
        self.Bind(wx.EVT_CLOSE,self.close)

    def open_page(self,index):
        self.tabs.SetSelection(min(index,1))
        (self.question if index==0 else self.position if index==2 else self.controls).SetFocus()

    def find_control(self):
        self.open_page(1);self.find.SetFocus()

    def refresh_actions(self):
        captured=bool(self.snapshot)
        busy=self.running or bool(self.listener)
        for w in (self.scan_button,self.error_button,self.find_button,self.change_button):
            w.Show(captured and (w!=self.change_button or self.previous_image is not None))
            w.Enable(not busy)
        self.mic_button.SetLabel("Stop listening" if self.listener else "Ask by voice")
        self.mic_button.Enable(not self.running)
        self.ask_button.SetLabel("Stop" if self.running else "&Ask")
        self.ask_button.Enable(not self.listener)
        i=self.controls.GetSelection()
        selected=captured and 0<=i<len(self.snapshot[2])
        self.position.SetLabel(self.snapshot[2][i][0]+". "+self.location(self.snapshot[2][i][2]) if selected else "Choose a control to see its position.")
        self.live_button.Enable(bool(selected))
        self.update_preview()
        for w in (self.copy_button,self.replay):w.Show(bool(self.chats.transcript(self.chat)))
        self.output.GetParent().Layout()

    def tell(self,text):
        self.refresh_actions()
        self.last_guidance=text
        self.status.SetLabel(text)
        if self.audio.GetValue():self.voice.Speak(text,3)

    def SetStatusText(self,text):
        self.status.SetLabel(text)

    def close(self,event):
        self.stop_playback()
        self.cancel_listener()
        self.version+=1
        if self.shortcut: self.UnregisterHotKey(201)
        self.vision.close()
        self.chats.db.close()
        self.Destroy()
