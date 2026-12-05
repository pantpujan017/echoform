"""Local Edge view of the existing Windows workspace."""
import base64
import io
import json
import logging
import os
from pathlib import Path

import wx

from PIL import ImageDraw

PAGE = (Path(__file__).parent / "ui" / "index.html").resolve().as_uri()
SIMPLE = {"ready","capture","stop","dictate","command","show_on_screen","new_chat",
          "rename_chat","delete_chat","delete_all","remove_capture","open_settings",
          "first_done","help","larger","smaller","reset"}
FIELDS = {"ask":"text","draft":"text","quick_action":"action","select_control":"index",
          "read_answer":"index","copy_answer":"index","select_chat":"id",
          "save_settings":"values","sample":"values"}

def decode(raw):
    if len(raw)>100000:return None
    try: data=json.loads(raw)
    except ValueError:return None
    if not isinstance(data,dict) or not isinstance(data.get("type"),str):return None
    kind=data["type"]
    if kind in SIMPLE:return data
    field=FIELDS.get(kind)
    if not field:return None
    value=data.get(field)
    expected={"values":dict,"index":int,"id":int,"action":str,"text":str}[field]
    if type(value) is not expected:return None
    if kind=="quick_action" and value not in {"describe","changes","error"}:return None
    return data

class NativeView:
    """Native controls also supply the state used by the optional web view."""
    ready=False

    def __init__(self,frame):
        self.f=frame

    def sync(self):
        # Native wx controls update immediately through their normal setters.
        return

    def focus(self,page,target):
        self.f.tabs.SetSelection(page)
        {"message":self.f.question,"filter":self.f.find,"controls":self.f.controls,
         "caption":self.f.position}[target].SetFocus()

    def open_settings(self):
        from settings_dialog import settings
        settings(self.f)

class WebView(NativeView):
    def __init__(self, frame):
        import wx.html2 as html
        self.f=frame
        self.cache={}
        self.ready=False
        self.requested=True
        self.connected=False
        self.first=False
        self.stamp=None
        self.picture=None
        self.options={}
        if not html.WebView.IsBackendAvailable(html.WebViewBackendEdge):
            raise RuntimeError("The Edge runtime is unavailable.")
        self.native=frame.capture_button.GetParent()
        self.panel=wx.Panel(frame)
        self.browser=html.WebView.New(backend=html.WebViewBackendEdge)
        self.browser.Bind(wx.PyEventBinder(html.wxEVT_WEBVIEW_CREATED,1),self.created)
        self.browser.Bind(html.EVT_WEBVIEW_SCRIPT_MESSAGE_RECEIVED,self.message)
        self.browser.Bind(html.EVT_WEBVIEW_NAVIGATING,self.navigation)
        self.browser.Bind(html.EVT_WEBVIEW_NEWWINDOW,lambda e:e.Veto())
        self.browser.Bind(html.EVT_WEBVIEW_LOADED,self.loaded)
        self.browser.Create(self.panel)
        box=wx.BoxSizer(wx.VERTICAL);box.Add(self.browser,1,wx.EXPAND);self.panel.SetSizer(box)
        layout=wx.BoxSizer(wx.VERTICAL);layout.Add(self.native,1,wx.EXPAND);layout.Add(self.panel,1,wx.EXPAND)
        self.panel.Hide();frame.SetSizer(layout);frame.Layout()

    def select(self,modern):
        self.requested=modern
        self.ready=modern and self.connected
        self.panel.Show(self.ready)
        self.native.Show(not self.ready)
        self.f.Layout()
        if self.ready:
            self.sync()
            self.browser.SetFocus()
        else:self.f.capture_button.SetFocus()

    def loaded(self,event):
        if event.GetURL()==PAGE and not self.ready:
            self.browser.RunScriptAsync("window.echoform.postMessage(JSON.stringify({type:'ready'}))")

    def focus(self,page,target):
        if self.ready:self.emit("focus",page=page,id=target)
        else:super().focus(page,target)

    def open_settings(self):
        if self.ready:self.settings()
        else:super().open_settings()

    def navigation(self,event):
        if event.GetURL() not in (PAGE,"about:blank"):event.Veto()
        else:event.Skip()

    def created(self,event):
        self.browser.EnableContextMenu(False)
        self.browser.EnableAccessToDevTools(os.getenv("ECHOFORM_DEBUG")=="1")
        if self.browser.AddScriptMessageHandler("echoform"):self.browser.LoadURL(PAGE)

    def emit(self,kind,**fields):
        if self.ready:
            data=json.dumps(dict(type=kind,**fields),ensure_ascii=True)
            self.browser.RunScriptAsync("window.echoformReceive("+data+")")

    def changed(self,kind,**fields):
        if self.cache.get(kind)!=fields:
            self.cache[kind]=fields;self.emit(kind,**fields)

    def sync(self):
        if not self.ready:return
        f=self.f;s=f.snapshot;i=f.controls.GetSelection()
        mode=f.config.Read("speechMode","voice") if f.audio.Value else "off"
        self.changed("state",captured=bool(s),title=s[0] if s else "",count=len(s[2]) if s else 0,
                     previous=f.previous_image is not None,busy=f.running,listening=f.listener is not None,
                     mode=mode,scale=f.config.ReadInt("sizeIndex",0))
        stamp=(f.chat,f.chats.db.total_changes)
        if stamp!=self.stamp:
            self.changed("messages",id=f.chat,turns=f.chats.turns(f.chat))
            self.changed("chats",id=f.chat,rows=f.chats.list());self.stamp=stamp
        self.changed("controls",rows=f.controls.GetStrings(),index=i,caption=f.position.Value)
        key=(f.version,bool(s),i)
        if key!=self.picture:
            self.picture=key;url=""
            if s:
                image=s[3].copy();image.thumbnail((640,420))
                if 0<=i<len(s[2]):
                    x,y,r,b=s[1];l,t,u,v=s[2][i][2]
                    ImageDraw.Draw(image).rectangle(((l-x)*image.width/(r-x),(t-y)*image.height/(b-y),(u-x)*image.width/(r-x),(v-y)*image.height/(b-y)),outline="#FFAB00",width=3)
                buf=io.BytesIO();image.save(buf,"PNG")
                url="data:image/png;base64,"+base64.b64encode(buf.getvalue()).decode("ascii")
            self.emit("preview",url=url)
        self.changed("draft",text=f.question.Value)
        self.changed("status",text=f.status.Label)

    def message(self,event):
        if self.browser.GetCurrentURL()!=PAGE:return
        data=decode(event.GetString())
        if not data:
            logging.warning("Ignored invalid Echoform view message");return
        if not self.ready and data["type"]!="ready":return
        self.dispatch(data)
        self.sync()

    def dispatch(self,d):
        f=self.f;k=d["type"]
        if k=="ready":
            self.connected=True
            self.select(self.requested)
            self.sync()
            if getattr(f,"pending_prepare",False):f.pending_prepare=False;f.prepare()
        elif k=="draft":
            f.question.ChangeValue(d["text"]);self.cache["draft"]={"text":d["text"]}
        elif k=="ask":
            f.question.ChangeValue(d["text"]);f.ask(None)
        elif k=="capture":f.delayed_capture(None)
        elif k=="quick_action":f.ask(None,scan=d["action"]=="describe",task=None if d["action"]=="describe" else d["action"])
        elif k=="stop":f.stop_work()
        elif k in ("dictate","command"):f.dictate(None,k=="command")
        elif k=="select_control" and 0<=d["index"]<f.controls.Count:
            f.controls.SetSelection(d["index"]);f.refresh_actions()
        elif k=="show_on_screen":f.highlight(None)
        elif k=="new_chat":f.new_chat(None)
        elif k=="select_chat" and d["id"] in f.chat_ids:f.switch_chat(d["id"])
        elif k in ("rename_chat","delete_chat","delete_all"):f.manage_chat({"rename_chat":"rename","delete_chat":"delete","delete_all":"all"}[k])
        elif k in ("read_answer","copy_answer"):
            rows=f.chats.turns(f.chat);i=d["index"]
            if 0<=i<len(rows) and rows[i][0]=="Echoform":
                text=rows[i][1]
                if k=="read_answer":
                    if f.config.Read("speechMode","voice")=="reader":self.emit("read",text=text)
                    else:f.announcer.previous=None;f.tell(text)
                elif wx.TheClipboard.Open():
                    try:wx.TheClipboard.SetData(wx.TextDataObject(text))
                    finally:wx.TheClipboard.Close()
                    f.tell("Answer copied.")
        elif k=="remove_capture":
            f.stop_work();f.version+=1;f.target=f.previous_image=f.snapshot=None
            f.controls.Clear();f.source.SetLabel("No window captured");f.refresh_actions()
        elif k=="open_settings":self.settings()
        elif k in ("save_settings","sample"):self.save(d["values"],k=="sample")
        elif k=="first_done" and self.first:
            self.first=False
            if not f.config.HasEntry("speechMode"):f.config.Write("speechMode","voice")
            f.prepare()
        elif k=="help":f.help("Quick start")
        elif k in ("larger","smaller","reset"):f.text_size({"larger":1,"smaller":-1,"reset":0}[k])

    def settings(self,first=False):
        f=self.f;c=f.config;self.first=first
        fields=[]
        def add(key,label,options,value):
            options=[(str(k),str(v)) for k,v in options]
            fields.append((key,label,options,str(value)))
        add("speechMode","Speaking answers",[("voice","Echoform voice"),("reader","My screen reader"),("off","Off")],c.Read("speechMode","voice"))
        if not first:
            import sounddevice as sd
            devices=[("default","Windows default input")]
            try:devices.extend((i,x["name"]) for i,x in enumerate(sd.query_devices()) if x["max_input_channels"])
            except sd.PortAudioError:pass
            add("microphone","Microphone",devices,f.microphone)
            add("rate","Speech speed",[(i,i) for i in range(-10,11)],c.ReadInt("rate",0))
            add("speechLanguage","Language you speak",[(v,k) for k,v in f.languages.items()],f.speech_language)
            add("speechModel","Recognition",[("small","More accurate"),("base","Faster")],f.speech_model)
            add("delay","Capture delay",[(i,str(i)+" seconds") for i in (3,5,10)],c.ReadInt("delay",5))
            for key,label in [("sounds","Play sounds"),("hide","Hide Echoform during countdown")]:
                add(key,label,[(1,"On"),(0,"Off")],int(c.ReadBool(key,True)))
            add("sizeIndex","Text size",enumerate(["100%","125%","150%","200%"]),c.ReadInt("sizeIndex",0))
        self.options={key:{v for v,_ in options} for key,_,options,_ in fields}
        self.emit("settings",fields=fields,first=first)

    def save(self,values,sample):
        if set(values)!=set(self.options) or any(type(v)!=str or v not in self.options[k] for k,v in values.items()):return
        f=self.f
        if sample:
            if values["speechMode"]=="voice":
                f.voice.Rate=int(values["rate"]);f.voice.Speak("This is how Echoform speaks.",3)
            elif values["speechMode"]=="reader":self.emit("read",text="This is how Echoform speaks.")
            return
        f.announcer.stop()
        for k,v in values.items():
            if k in ("rate","delay","sizeIndex"):f.config.WriteInt(k,int(v))
            elif k in ("sounds","hide"):f.config.WriteBool(k,v=="1")
            else:f.config.Write(k,v)
        f.audio.SetValue(values["speechMode"]!="off")
        f.speech_language=values.get("speechLanguage",f.speech_language)
        f.speech_model=values.get("speechModel",f.speech_model)
        f.microphone=values.get("microphone",f.microphone)
        f.config.Flush();f.apply_theme()
