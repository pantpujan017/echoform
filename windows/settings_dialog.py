import wx

MODES=["Echoform voice","My screen reader","Off"]
KEYS=["voice","reader","off"]

def first_run(f):
    with wx.SingleChoiceDialog(f,"If you use a screen reader, choose My screen reader so you don't hear two voices.","How should Echoform speak answers?",MODES) as d:
        d.SetSelection(0)
        if d.ShowModal()==wx.ID_OK:
            mode=KEYS[d.GetSelection()]
            f.config.Write("speechMode",mode);f.audio.SetValue(mode!="off")
        else:f.config.Write("speechMode","voice")

def settings(f):
    import sounddevice as sd
    with wx.Dialog(f,title="Settings",style=wx.DEFAULT_DIALOG_STYLE|wx.RESIZE_BORDER) as d:
        outer=wx.BoxSizer(wx.VERTICAL)
        pane=wx.ScrolledWindow(d,style=wx.VSCROLL|wx.TAB_TRAVERSAL);pane.SetScrollRate(0,d.FromDIP(12));s=wx.BoxSizer(wx.VERTICAL)
        def put(w):s.Add(w,0,wx.ALL|wx.EXPAND,d.FromDIP(4));return w
        def choice(label,values,index):
            put(wx.StaticText(pane,label=label));w=put(wx.Choice(pane,choices=values));w.SetName(label);w.SetSelection(index);return w
        mode=choice("Speaking answers",MODES,KEYS.index(f.config.Read("speechMode","voice")))
        put(wx.StaticText(pane,label="Speech speed"));rate=put(wx.Slider(pane,value=f.config.ReadInt("rate",0),minValue=-10,maxValue=10,name="Speech speed"))
        sample=put(wx.Button(pane,label="Hear a sample"))
        def hear(e):
            old=f.config.Read("speechMode","voice");speed=f.config.ReadInt("rate",0);enabled=f.audio.GetValue()
            f.config.Write("speechMode",KEYS[mode.Selection]);f.config.WriteInt("rate",rate.Value);f.audio.SetValue(mode.Selection!=2)
            f.tell("This is how Echoform speaks.");f.config.Write("speechMode",old);f.config.WriteInt("rate",speed);f.audio.SetValue(enabled)
        sample.Bind(wx.EVT_BUTTON,hear)
        sound=put(wx.CheckBox(pane,label="Play sounds"));sound.SetValue(f.config.ReadBool("sounds",True))
        lang=choice("Language you speak",list(f.languages),list(f.languages.values()).index(f.speech_language))
        model=choice("Recognition",["More accurate (slower)","Faster"],int(f.speech_model=="base"))
        devices=[("default","Windows default input")]
        try:devices.extend((str(i),x["name"]) for i,x in enumerate(sd.query_devices()) if x["max_input_channels"])
        except sd.PortAudioError:pass
        mic=choice("Microphone",[v for _,v in devices],next((i for i,(k,v) in enumerate(devices) if k==f.microphone),0))
        delay=choice("Wait before capturing",["3 seconds","5 seconds","10 seconds"],[3,5,10].index(f.config.ReadInt("delay",5)))
        hide=put(wx.CheckBox(pane,label="Hide Echoform while waiting"));hide.SetValue(f.config.ReadBool("hide",True))
        size=choice("Text size",["100%","125%","150%","200%"],f.config.ReadInt("sizeIndex",0))
        put(wx.StaticText(pane,label="Chats stay on this PC in %LOCALAPPDATA%\\Echoform\\chats.sqlite3. Screenshots stay in memory."))
        delete=put(wx.Button(pane,label="Delete all chats..."));delete.Bind(wx.EVT_BUTTON,lambda e:f.manage_chat("all"))
        pane.SetSizer(s);outer.Add(pane,1,wx.EXPAND);outer.Add(d.CreateButtonSizer(wx.OK|wx.CANCEL),0,wx.ALL,d.FromDIP(8));d.SetSizer(outer);d.SetSize(d.FromDIP((440,540)))
        if d.ShowModal()!=wx.ID_OK:return
        f.announcer.stop()
        f.speech_language=list(f.languages.values())[lang.Selection];f.speech_model=["small","base"][model.Selection];f.microphone=devices[mic.Selection][0]
        for k,v in (("speechMode",KEYS[mode.Selection]),("speechLanguage",f.speech_language),("speechModel",f.speech_model),("microphone",f.microphone)):f.config.Write(k,v)
        f.audio.SetValue(mode.Selection!=2)
        f.config.WriteBool("sounds",sound.Value);f.config.WriteBool("hide",hide.Value)
        f.config.WriteInt("rate",rate.Value);f.config.WriteInt("delay",[3,5,10][delay.Selection]);f.config.WriteInt("sizeIndex",size.Selection)
        f.config.Flush();f.apply_theme()

