"""Application state and lifecycle of the Echoform main window."""

import os
import ctypes
import threading
import time
from announce import Announcer
from settings_dialog import first_run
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


WEB_VIEW_ID=19251
CLASSIC_VIEW_ID=19252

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
        self.chats.prune(self.chat)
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
        from web_workspace import NativeView
        self.view=NativeView(self)
        self.web_view=None
        menu=self.GetMenuBar().GetMenu(self.GetMenuBar().FindMenu("View"))
        menu.AppendSeparator()
        for key,label in ((WEB_VIEW_ID,"Modern workspace"),(CLASSIC_VIEW_ID,"Classic workspace")):
            menu.Append(key,label)
            self.Bind(wx.EVT_MENU,lambda e:self.select_interface(e.GetId()==WEB_VIEW_ID),id=key)
        if os.getenv("ECHOFORM_UI")=="web":self.select_interface(True)
        self.apply_theme()
        self.Bind(wx.EVT_SYS_COLOUR_CHANGED,self.apply_theme)
        display=wx.Display.GetFromWindow(self)
        area=wx.Display(max(0,display)).GetClientArea()
        w=min(area.width,self.config.ReadInt("width",self.Size.width))
        h=min(area.height,self.config.ReadInt("height",self.Size.height))
        self.SetSize(max(area.x,min(area.GetRight()-w+1,self.config.ReadInt("left",area.x))),max(area.y,min(area.GetBottom()-h+1,self.config.ReadInt("top",area.y))),w,h)
        self.chat_list.Bind(wx.EVT_KEY_DOWN,self.history_key)
        self.timer=wx.Timer(self); self.Bind(wx.EVT_TIMER,self.on_tick,self.timer);self.timer.Start(500)
        self.Bind(wx.EVT_CHAR_HOOK,self.key_hook)
        if register_shortcut:wx.CallAfter(self.prepare)
        self.Bind(wx.EVT_HOTKEY,self.capture,id=201)
        self.shortcut = register_shortcut and self.RegisterHotKey(201,wx.MOD_CONTROL|wx.MOD_ALT,wx.WXK_F8)
        if register_shortcut and not self.shortcut:
            self.tell("Ctrl+Alt+F8 is already used by another app. You can still use Capture window.")
        self.Bind(wx.EVT_CLOSE,self.close)

    def select_interface(self,modern):
        from web_workspace import WebView
        if modern and self.web_view is None:
            try:self.web_view=WebView(self)
            except (ImportError,RuntimeError) as error:
                self.tell(str(error)+" Using the classic workspace.")
                return
            self.view=self.web_view
        if self.web_view:self.web_view.select(modern)

    def open_page(self,index):
        self.view.focus(min(index,1),["message","controls","caption"][index])

    def find_control(self):
        self.view.focus(1,"filter")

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
        self.position.ChangeValue(self.snapshot[2][i][0]+". "+self.location(self.snapshot[2][i][2])+(" Approximate position (AI estimate)." if self.snapshot[2][i][1]=="visual estimate" else "") if selected else "Choose a control to see its position.")
        self.live_button.Enable(bool(selected))
        enabled=ctypes.c_int(1)
        ctypes.windll.user32.SystemParametersInfoW(0x1042,0,ctypes.byref(enabled),0)
        self.gauge.Show(bool(self.running and enabled.value))
        self.update_preview()
        for w in (self.copy_button,self.replay):w.Show(bool(self.last_answer()))
        self.output.GetParent().Layout()

    def tell(self,text):
        self.refresh_actions()
        self.last_guidance=text
        if text.startswith("Error:"):play("error",self.config.ReadBool("sounds",True))
        self.announcer.announce(text,"error" if text.startswith("Error:") else "info")

    def SetStatusText(self,text):
        self.announcer.announce(text)

    def ai_note(self):
        if self.config.ReadBool("aiNote",False):return ""
        self.config.WriteBool("aiNote",True)
        return " AI answers can be wrong. Echoform will say unknown when it cannot tell."

    def help(self,name):
        from workspace_view import GUIDE
        messages={"Quick start":GUIDE,"Keyboard shortcuts":"Ctrl+Alt+F8 captures. Ctrl+L focuses Message. Ctrl+F finds a control. Ctrl+1 opens Ask. Ctrl+2 opens Window. Ctrl+3 moves to the preview. Ctrl+H opens history. Ctrl+N starts a chat. Ctrl+Shift+M dictates. Ctrl+Shift+Space listens for a command. Escape stops.","About Echoform":"Echoform helps you explore Windows apps by keyboard and voice. Screenshots stay in memory. Chats are saved on this PC. Custom or protected windows may limit capture. AI labels and positions can be wrong. Sensitive text outside detected fields may remain visible."}
        if name=="Voice commands":self.run_command("help")
        else:wx.MessageBox(messages[name],name,wx.OK,self)

    def text_size(self,step):
        index=self.config.ReadInt("sizeIndex",0)
        self.config.WriteInt("sizeIndex",max(0,min(3,index+step)) if step else 0)
        self.apply_theme()

    def apply_theme(self,event=None):
        from theme import color
        font=wx.SystemSettings.GetFont(wx.SYS_DEFAULT_GUI_FONT)
        font.SetFractionalPointSize(font.GetFractionalPointSize()*[1,1.25,1.5,2][self.config.ReadInt("sizeIndex",0)])
        def visit(w):
            w.SetFont(font)
            if isinstance(w,(wx.Panel,wx.TextCtrl,wx.ListBox)):
                w.SetBackgroundColour(color("card" if isinstance(w,(wx.TextCtrl,wx.ListBox)) else "window"))
                w.SetForegroundColour(color("text"))
            for child in w.GetChildren():visit(child)
            w.Layout()
        visit(self);self.capture_button.SetFont(font.Bold());self.render_chat();self.Refresh()
        if event:event.Skip()

    def settings(self):
        self.view.open_settings()

    def prepare(self):
        if not self.config.HasEntry("speechMode"):
            from web_workspace import WebView
            if isinstance(self.view,WebView) and self.view.requested:
                if self.view.ready:self.view.settings(first=True)
                else:
                    self.pending_prepare=True
                    def fallback():
                        if self and self.pending_prepare:
                            self.pending_prepare=False
                            first_run(self)
                            self.prepare()
                    wx.CallLater(8000,fallback)
                return
            first_run(self)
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

    def history_key(self,e):
        if e.GetKeyCode()==wx.WXK_DELETE:self.manage_chat("delete")
        else:e.Skip()

    def on_tick(self,e):
        self.view.sync()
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
        if not self.IsIconized():
            for k,v in zip(("left","top","width","height"),self.GetRect()):self.config.WriteInt(k,v)
        self.chats.prune(self.chat)
        self.job+=1
        self.timer.Stop()
        self.stop_playback()
        self.cancel_listener()
        self.version+=1
        if self.shortcut: self.UnregisterHotKey(201)
        self.vision.close()
        self.chats.db.close()
        self.Destroy()
