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
        self.tabs.SetSelection(min(index,1))
        if index==2:
            self.position.SetFocus()
            return
        if index==1 and self.controls.GetCount():
            self.controls.SetFocus()
        elif index==0 and self.snapshot:
            self.question.SetFocus()
        else:
            self.tabs.SetFocus()

    def refresh_actions(self):
        captured=self.snapshot is not None
        listening=self.listener is not None
        self.mic_button.SetLabel("Stop listening" if listening else "Ask by voice")
        for action in (self.change_button,self.error_button,self.scan_button,self.find_button):
            action.Show(captured and (action!=self.change_button or self.previous_image is not None))
        self.output.GetParent().Layout()
        self.change_button.Enable(captured and not listening and not self.running)
        self.error_button.Enable(captured and not listening and not self.running)
        self.find.Enable(captured)
        self.mic_button.Enable(not self.running)
        self.replay.Enable(not listening)
        self.scan_button.Enable(captured and not self.running and not listening)
        self.ask_button.SetLabel("Stop" if self.running else "&Ask")
        self.ask_button.Enable(not listening)
        self.question.Enable(True)
        index=self.controls.GetSelection()
        selected=captured and 0<=index<len(self.snapshot[2])
        self.copy_button.Enable(bool(self.last_answer()))
        self.live_button.Enable(selected)
        if selected:
            self.position.ChangeValue(self.location(self.snapshot[2][index][2]))
        else:
            self.position.ChangeValue("No controls found." if captured else "Capture a window to list its controls.")

        self.SetStatusText("Dictating locally..." if listening else "Analyzing locally..." if self.running else "Window captured" if captured else "Ready to capture")

    def stop_work(self):
        self.vision.close()
        self.vision=Vision()
        self.running=False
        self.tell("Stopped.")

    def find_control(self):
        self.open_page(1)
        self.find.SetFocus()

    def last_answer(self):
        row=self.chats.db.execute("SELECT body FROM turn WHERE chat_id=? AND speaker=? ORDER BY id DESC LIMIT 1",(self.chat,"Echoform")).fetchone()
        return row[0] if row else ""

    def read_answer(self):
        self.voice.Speak(self.last_answer() or self.last_guidance or self.output.GetValue(),3)

    def copy_answer(self):
        text=self.last_answer()
        if text and wx.TheClipboard.Open():
            try:wx.TheClipboard.SetData(wx.TextDataObject(text))
            finally:wx.TheClipboard.Close()

    def settings(self):
        with wx.SingleChoiceDialog(self,"Choose a recorder setting.","Settings",["Spoken language","Speech model","Microphone"]) as dialog:
            if dialog.ShowModal()!=wx.ID_OK:return
            choice=dialog.GetSelection()
        if choice==2:
            self.choose_microphone(None)
            return
        names=list(self.languages) if choice==0 else ["Whisper Small","Whisper Base"]
        values=list(self.languages.values()) if choice==0 else ["small","base"]
        current=self.speech_language if choice==0 else self.speech_model
        with wx.SingleChoiceDialog(self,"Choose an option.",["Spoken language","Speech model"][choice],names) as dialog:
            dialog.SetSelection(values.index(current))
            if dialog.ShowModal()!=wx.ID_OK:return
            value=values[dialog.GetSelection()]
        if choice==0:self.speech_language=value
        else:self.speech_model=value
        self.config.Write(["speechLanguage","speechModel"][choice],value)
        self.config.Flush()

    def SetStatusText(self,text):
        self.status.SetLabel(text)
        super().SetStatusText(text)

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
