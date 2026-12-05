import wx


WINDOWS_GUIDE = """Capture a window to get started.

1. Switch to the app you want help with.
2. Press Ctrl+Alt+F8. Or choose Capture window: Echoform waits five seconds by default.
3. Ask a question, or choose Describe window.

Everything runs on this PC. Detected text boxes and password fields are blacked out before the AI sees the screenshot."""

def button(parent,label,fn):
    w=wx.Button(parent,label=label)
    w.SetMinSize((-1,parent.FromDIP(40)))
    w.Bind(wx.EVT_BUTTON,fn)
    return w

def add(s,w,grow=0):
    s.Add(w,grow,wx.EXPAND|wx.ALL,w.FromDIP(4))
    return w

def page(f,title):
    w=wx.ScrolledWindow(f.tabs,style=wx.VSCROLL|wx.TAB_TRAVERSAL)
    w.SetScrollRate(0,w.FromDIP(12))
    box=wx.BoxSizer(wx.VERTICAL);w.SetSizer(box)
    f.tabs.AddPage(w,title)
    return w,box

def toolbar(f,parent,s,shortcut):
    row=wx.WrapSizer()
    f.capture_button=add(row,button(parent,"Capture &window",f.delayed_capture))
    f.capture_button.SetMinSize((-1,f.FromDIP(44)))
    f.capture_button.SetFont(f.capture_button.Font.Bold())
    f.source=add(row,wx.StaticText(parent,label=f"No window captured. Press {shortcut} in any app.",style=wx.ST_ELLIPSIZE_END))
    f.audio=add(row,wx.CheckBox(parent,label="&Speak answers"));f.audio.SetValue(True)
    f.audio.Bind(wx.EVT_CHECKBOX,f.toggle_audio)
    add(row,button(parent,"Settings...",lambda e:f.settings()))
    s.Add(row,0,wx.EXPAND)

def ask_page(f):
    w,s=page(f,"Ask")
    f.output=add(s,wx.TextCtrl(w,style=wx.TE_MULTILINE|wx.TE_READONLY|wx.TE_RICH2),1)
    f.output.SetName("Conversation");f.output.SetMinSize((-1,f.FromDIP(100)))
    f.status=add(s,wx.StaticText(w,label="",style=wx.ST_ELLIPSIZE_END));f.status.SetName("Status")
    f.gauge=add(s,wx.Gauge(w));f.gauge.Hide()
    row=wx.WrapSizer()
    f.replay=add(row,button(w,"Read again",lambda e:f.read_answer()))
    f.copy_button=add(row,button(w,"Copy answer",lambda e:f.copy_answer()))
    s.Add(row,0,wx.EXPAND)
    actions=wx.WrapSizer()
    f.scan_button=add(actions,button(w,"&Describe window",lambda e:f.ask(e,scan=True)))
    f.error_button=add(actions,button(w,"Explain an &error",lambda e:f.ask(e,task="error")))
    f.change_button=add(actions,button(w,"What changed?",lambda e:f.ask(e,task="changes")))
    f.find_button=add(actions,button(w,"Find a control",lambda e:f.find_control()))
    s.Add(actions,0,wx.EXPAND)
    row=wx.BoxSizer(wx.HORIZONTAL)
    f.question=add(row,wx.TextCtrl(w,style=wx.TE_PROCESS_ENTER),1)
    f.question.SetMinSize((f.FromDIP(72),f.FromDIP(40)));f.question.SetName("Message")
    f.question.SetHint('Ask about this window, for example "Where is the Save button?"')
    f.question.Bind(wx.EVT_TEXT_ENTER,f.ask)
    f.mic_button=add(row,button(w,"Ask by voice",f.dictate))
    f.ask_button=add(row,button(w,"&Ask",lambda e:f.stop_work() if f.running else f.ask(e)))
    s.Add(row,0,wx.EXPAND)

def window_page(f):
    w,s=page(f,"Window")
    f.find=add(s,wx.SearchCtrl(w,style=wx.TE_PROCESS_ENTER));f.find.SetName("Find a control")
    f.find.SetDescriptiveText("Type a name and press Enter");f.find.Bind(wx.EVT_TEXT_ENTER,f.find_next)
    halves=wx.BoxSizer(wx.HORIZONTAL)
    f.controls=add(halves,wx.ListBox(w),1);f.controls.SetName("Controls in the captured window")
    f.controls.Bind(wx.EVT_LISTBOX,lambda e:f.refresh_actions())
    f.thumbnail=add(halves,wx.StaticBitmap(w),1);f.thumbnail.SetName("Captured window preview")
    s.Add(halves,1,wx.EXPAND)
    f.position=add(s,wx.TextCtrl(w,style=wx.TE_READONLY,name="Captured window preview description"))
    f.image_note=add(s,wx.StaticText(w,label="Black boxes hide detected text and password fields from the AI."))
    f.live_button=add(s,button(w,"Show on screen",f.highlight))
    def menu(e):
        with wx.Menu() as m:
            item=m.Append(wx.ID_ANY,"Open large preview")
            m.Bind(wx.EVT_MENU,f.preview_target,item)
            w.PopupMenu(m)
    for control in (w,f.controls,f.thumbnail):control.Bind(wx.EVT_CONTEXT_MENU,menu)
    def resize(e):
        halves.SetOrientation(wx.VERTICAL if f.GetClientSize().width<f.FromDIP(700) else wx.HORIZONTAL)
        f.resize_preview(e)
    w.Bind(wx.EVT_SIZE,resize)

def windows_menus(f):
    bar=wx.MenuBar()
    groups={
      "&File":[("Capture window (after a delay)",f.delayed_capture),("Settings...\tCtrl+,",lambda e:f.settings()),("Exit",lambda e:f.Close())],
      "&Chat":[("New chat\tCtrl+N",f.new_chat),("Chat history\tCtrl+H",f.focus_chats),("Rename chat\tF2",lambda e:f.manage_chat("rename")),("Delete chat...",lambda e:f.manage_chat("delete")),("Summarize chat",lambda e:f.run_command("summarize chat")),("Read last answer again",lambda e:f.read_answer()),("Copy last answer",lambda e:f.copy_answer()),("Ask by voice\tCtrl+Shift+M",f.dictate),("Speak a command\tCtrl+Shift+Space",lambda e:f.dictate(e,True)),("Play last recording",f.play_recording),("Stop speaking",f.stop_audio)],
      "&View":[("Ask page\tCtrl+1",lambda e:f.open_page(0)),("Window page\tCtrl+2",lambda e:f.open_page(1)),("Preview\tCtrl+3",lambda e:f.open_page(2)),("Find a control\tCtrl+F",lambda e:f.find_control()),("Message box\tCtrl+L",lambda e:f.open_page(0)),("Larger text\tCtrl+=",lambda e:f.text_size(1)),("Smaller text\tCtrl+-",lambda e:f.text_size(-1)),("Reset text size\tCtrl+0",lambda e:f.text_size(0))],
      "&Help":[(name,lambda e,n=name:f.help(n.split("\t")[0])) for name in ("Quick start\tF1","Keyboard shortcuts","Voice commands","About Echoform")]}
    for name,items in groups.items():
        m=wx.Menu()
        for label,fn in items:f.Bind(wx.EVT_MENU,fn,m.Append(wx.ID_ANY,label))
        bar.Append(m,name)
    f.SetMenuBar(bar)

def build_workspace(f, shortcut, bind_menus):
    f.SetTitle("Echoform | Screen companion")
    f.SetMinSize(f.FromDIP((450,390)));f.SetSize(f.FromDIP((960,680)))
    parent=wx.Panel(f);outer=wx.BoxSizer(wx.VERTICAL)
    toolbar(f,parent,outer,shortcut)
    row=wx.BoxSizer(wx.HORIZONTAL)
    f.side=wx.Panel(parent);side=wx.BoxSizer(wx.VERTICAL)
    add(side,button(f.side,"New chat",f.new_chat))
    f.chat_list=add(side,wx.ListBox(f.side),1);f.chat_list.SetName("Chat history")
    f.chat_list.Bind(wx.EVT_LISTBOX,f.select_chat);f.side.SetSizer(side);add(row,f.side)
    f.side.Show(f.config.ReadBool("sidebar",False))
    f.tabs=add(row,wx.Notebook(parent),1);ask_page(f);window_page(f)
    outer.Add(row,1,wx.EXPAND);parent.SetSizer(outer)
    bind_menus(f);f.sync_chats();f.render_chat();f.refresh_actions()
    f.capture_button.SetFocus()
