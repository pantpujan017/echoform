import ctypes
import time
import wx
from comtypes import IUnknown
from comtypes.automation import BSTR
from theme import color

class Announcer:
    def __init__(self,frame):
        self.frame=frame
        self.previous=None
        self.when=0
        self.reader=None

    def stop(self):
        self.frame.voice.Speak("",3)
        if self.reader:
            self.reader.silence()

    def announce(self,text,kind="info"):
        f=self.frame
        f.status.SetLabel(text)
        f.status.SetToolTip(text)
        f.status.SetForegroundColour(color("error_fg" if kind=="error" else "text"))
        f.status.Wrap(max(f.FromDIP(160),f.output.GetClientSize().width))
        f.status.GetParent().Layout()
        now=time.monotonic()
        if text==self.previous and now-self.when<10:return
        self.previous,self.when=text,now
        if not f.audio.GetValue():return
        mode=f.config.Read("speechMode","voice")
        if mode=="voice":
            f.voice.Rate=f.config.ReadInt("rate",0)
            f.voice.Speak(text,3)
        elif mode=="reader":
            if getattr(getattr(f,"view",None),"ready",False):return
            try:
                if self.reader is None:
                    from accessible_output2.outputs.auto import Auto
                    self.reader=Auto()
                self.reader.speak(text,interrupt=True)
            except (ImportError,OSError,RuntimeError):
                dll=ctypes.windll.UIAutomationCore
                provider=ctypes.POINTER(IUnknown)()
                if dll.UiaHostProviderFromHwnd(ctypes.c_void_p(f.status.GetHandle()),ctypes.byref(provider))==0 and provider:
                    dll.UiaRaiseNotificationEvent(provider,4,1,BSTR(text),BSTR("Echoform status"))

