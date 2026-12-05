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
        self.change_button.Enable(captured and self.previous_image is not None and not listening and not self.running)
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
        if self.shortcut: self.UnregisterHotKey(201)
        self.vision.close()
        self.chats.db.close()
        self.Destroy()
