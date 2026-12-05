"""Application state and lifecycle of the Echoform main window."""

import os
import ctypes
import threading
import time
from announce import Announcer
from settings_dialog import first_run, settings
from sounds import play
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
        self.microphone = self.config.Read("microphone","default")
        self.job=0
        self.started=0
        self.waiting=0
        self.vision = Vision()
        self.voice = com.CreateObject("SAPI.SpVoice",dynamic=True)
        self.announcer=Announcer(self)
        build_workspace(self)
        self.audio.SetValue(self.config.Read("speechMode","voice")!="off")
        self.timer=wx.Timer(self); self.Bind(wx.EVT_TIMER,self.on_tick,self.timer);self.timer.Start(500)
        self.Bind(wx.EVT_CHAR_HOOK,self.key_hook)
        if register_shortcut:wx.CallAfter(self.prepare)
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
        enabled=ctypes.c_int(1)
        ctypes.windll.user32.SystemParametersInfoW(0x1042,0,ctypes.byref(enabled),0)
        self.gauge.Show(bool(self.running and enabled.value))
        self.update_preview()
        for w in (self.copy_button,self.replay):w.Show(bool(self.chats.transcript(self.chat)))
        self.output.GetParent().Layout()

    def tell(self,text):
        self.refresh_actions()
        self.last_guidance=text
        self.announcer.announce(text,"error" if text.startswith("Error:") else "info")

    def SetStatusText(self,text):
        self.announcer.announce(text)

    def settings(self):
        settings(self)

    def prepare(self):
        if not self.config.HasEntry("speechMode"):first_run(self)
        self.tell("Getting the local AI ready. This can take up to a minute the first time.")
        runtime=self.vision
        def warm():
            try:
                runtime.ready()
                msg="Ready."
            except Exception:msg="Error: The local AI could not start. Check the model files in the README under Run the Windows app."
            wx.CallAfter(lambda:self.tell(msg) if self and not self.running and runtime is self.vision else None)
        threading.Thread(target=warm,daemon=True).start()

    def stop_work(self):
        self.waiting=0
        if self.running:
            self.job+=1;self.version+=1;self.running=False
            self.vision.close()
            self.vision=Vision()
        self.stop_audio(None)
        self.tell("Stopped.")

    def key_hook(self,e):
        if e.GetKeyCode()==wx.WXK_ESCAPE and not isinstance(wx.GetActiveWindow(),wx.Dialog):
            self.stop_work()
        else:e.Skip()

    def on_tick(self,e):
        if self.running:
            self.gauge.Pulse()
            elapsed=int(time.monotonic()-self.started)
            if elapsed>=20 and (elapsed-20)%15==0:self.announcer.announce(f"Still working. {elapsed} seconds.")
        if self.waiting:
            left=max(0,int(self.waiting-time.monotonic()+0.99))
            if left==0:
                self.waiting=0;self.capture(None)
            elif left!=self.last_tick:
                self.last_tick=left;play("tick",self.config.ReadBool("sounds",True));self.tell(f"Switch to your window. Capturing in {left}.")

    def close(self,event):
        self.timer.Stop()
        self.stop_playback()
        self.cancel_listener()
        self.version+=1
        if self.shortcut: self.UnregisterHotKey(201)
        self.vision.close()
        self.chats.db.close()
        self.Destroy()
