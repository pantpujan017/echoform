"""Build the native wxPython workspace and bind its controls."""

import ctypes
from ctypes import wintypes

import wx
from PIL import Image

from window_capture import user32


def build_workspace(frame):
    frame.SetTitle("Echoform | Screen companion")
    area = wx.GetClientDisplayRect()
    frame.SetSize((min(frame.FromDIP(1060),area.width),min(frame.FromDIP(750),area.height)))
    frame.SetMinSize((min(frame.FromDIP(450),area.width),min(frame.FromDIP(390),area.height)))
    panel = wx.Panel(frame)
    panel.SetFont(wx.SystemSettings.GetFont(wx.SYS_DEFAULT_GUI_FONT).Larger())
    outer = wx.BoxSizer(wx.VERTICAL)
    def heading(parent,text,size):
        label=wx.StaticText(parent,label=text)
        font=label.GetFont()
        font.SetPointSize(size)
        font.SetWeight(wx.FONTWEIGHT_BOLD)
        label.SetFont(font)
        return label
    def button(parent,label,handler):
        item=wx.Button(parent,label=label)
        item.SetMinSize((-1,frame.FromDIP(37)))
        item.Bind(wx.EVT_BUTTON,handler)
        return item

    hero=wx.Panel(panel)
    # HIGHCONTRAST contains a pointer, so use its native alignment.
    class HighContrast(ctypes.Structure):
        _fields_=[("size",wintypes.UINT),("flags",wintypes.DWORD),("scheme",wintypes.LPWSTR)]
    hc=HighContrast()
    hc.size=ctypes.sizeof(hc)
    user32.SystemParametersInfoW(0x42,hc.size,ctypes.byref(hc),0)
    if not hc.flags & 1:
        panel.SetBackgroundColour("#F2F5EF")
        hero.SetBackgroundColour("#173D42")
        hero.SetForegroundColour("#FFFFFF")
    hbox=wx.BoxSizer(wx.VERTICAL)
    top=wx.BoxSizer(wx.HORIZONTAL)
    if not hc.flags & 1:
        from PIL import ImageDraw
        mark=Image.new("RGB",(58,58),"#173D42")
        ink=ImageDraw.Draw(mark)
        ink.rounded_rectangle((2,2,56,56),radius=17,fill="#CEEF93")
        for x,height in zip((12,20,28,36,44),(12,24,38,22,10)):
            ink.rounded_rectangle((x,29-height//2,x+4,29+height//2),radius=2,fill="#173D42")
        icon=wx.Bitmap.FromBuffer(58,58,mark.tobytes())
        top.Add(wx.StaticBitmap(hero,bitmap=icon),0,wx.ALIGN_CENTER_VERTICAL|wx.RIGHT,12)
        frame.SetIcon(wx.Icon(icon))
    top.Add(heading(hero,"Echoform",26),1,wx.ALIGN_CENTER_VERTICAL)
    frame.capture_button=button(hero,"&Capture window",frame.delayed_capture)
    frame.capture_button.SetToolTip("Gives you five seconds to switch to the window you want.")
    top.Add(frame.capture_button,0,wx.ALIGN_CENTER_VERTICAL)
    hbox.Add(top,0,wx.EXPAND|wx.ALL,16)
    frame.source=wx.StaticText(hero,label="In another app, press Ctrl+Alt+F8 to capture its window.",style=wx.ST_ELLIPSIZE_END)
    hbox.Add(frame.source,0,wx.EXPAND|wx.LEFT|wx.RIGHT|wx.BOTTOM,16)
    hero.SetSizer(hbox)
    outer.Add(hero,0,wx.EXPAND)

    frame.tabs=wx.Notebook(panel)
    frame.tabs.SetName("Companion workspace")
    def page(title):
        view=wx.ScrolledWindow(frame.tabs,style=wx.VSCROLL|wx.TAB_TRAVERSAL)
        if not hc.flags & 1:view.SetBackgroundColour("#FAFBF6")
        view.SetScrollRate(0,12)
        content=wx.BoxSizer(wx.VERTICAL)
        wrapper=wx.BoxSizer(wx.VERTICAL)
        wrapper.Add(content,1,wx.EXPAND|wx.ALL,14)
        view.SetSizer(wrapper)
        frame.tabs.AddPage(view,title)
        return view,content
    guidance,body=page("Guidance")
    line=wx.BoxSizer(wx.HORIZONTAL)
    line.Add(heading(guidance,"Conversation",16),1,wx.ALIGN_CENTER_VERTICAL)
    frame.scan_button=button(guidance,"&Describe screen",lambda event:frame.ask(event,scan=True))
    line.Add(frame.scan_button)
    body.Add(line,0,wx.EXPAND|wx.BOTTOM,9)
    tools=wx.WrapSizer()
    frame.error_button=button(guidance,"Explain an &error",lambda event:frame.ask(event,task="error"))
    frame.change_button=button(guidance,"What &changed?",lambda event:frame.ask(event,task="changes"))
    frame.change_button.SetToolTip("Compare the current screen with the previous capture of the same window.")
    for item in (frame.error_button,frame.change_button):tools.Add(item,0,wx.RIGHT|wx.BOTTOM,7)
    body.Add(tools,0,wx.EXPAND)

    frame.output=wx.TextCtrl(guidance,value="Capture a window to hear a summary, ask a question, or find a control.",style=wx.TE_MULTILINE|wx.TE_READONLY)
    if not hc.flags & 1:
        frame.output.SetBackgroundColour("#EDF3E4")
        frame.output.SetForegroundColour("#153B32")
    frame.output.SetName("Screen guidance")
    frame.output.SetMinSize((-1,frame.FromDIP(76)))
    body.Add(frame.output,1,wx.EXPAND|wx.BOTTOM,12)
    body.Add(wx.StaticText(guidance,label="&Question about this window"),0,wx.BOTTOM,4)
    qrow=wx.BoxSizer(wx.HORIZONTAL)
    frame.question=wx.TextCtrl(guidance,style=wx.TE_PROCESS_ENTER)
    frame.question.SetName("Question about this window")
    frame.question.SetHint("Where is the search button?")
    frame.question.Bind(wx.EVT_TEXT_ENTER,frame.ask)
    qrow.Add(frame.question,1,wx.ALIGN_CENTER_VERTICAL|wx.RIGHT,6)
    frame.ask_button=button(guidance,"&Ask",frame.ask)
    frame.mic_button=button(guidance,"&Dictate",frame.dictate)
    frame.mic_button.SetToolTip("Dictate a question locally (Ctrl+Shift+M). Press Escape to cancel.")
    qrow.Add(frame.mic_button,0,wx.RIGHT,6)
    qrow.Add(frame.ask_button)
    body.Add(qrow,0,wx.EXPAND)

    options=wx.WrapSizer()
    frame.language_choice=wx.Choice(guidance,choices=list(frame.languages))
    frame.model_choice=wx.Choice(guidance,choices=["Whisper Small","Whisper Base"])
    frame.language_choice.SetSelection(list(frame.languages.values()).index(frame.speech_language))
    frame.model_choice.SetSelection(["small","base"].index(frame.speech_model))
    for label,choice in (("Spoken language",frame.language_choice),("Speech model",frame.model_choice)):
        options.Add(wx.StaticText(guidance,label=label),0,wx.ALIGN_CENTER_VERTICAL|wx.RIGHT,4)
        choice.SetName(label)
        choice.Bind(wx.EVT_CHOICE,frame.recorder_settings)
        options.Add(choice,0,wx.RIGHT,10)
    body.Add(options,0,wx.EXPAND|wx.TOP,6)
    targets,body=page("Controls")
    body.Add(heading(targets,"Find a control",16),0,wx.BOTTOM,6)
    frame.find=wx.SearchCtrl(targets,style=wx.TE_PROCESS_ENTER)
    frame.find.SetName("Find next matching control")
    frame.find.SetDescriptiveText("Type a control name and press Enter")
    frame.find.Bind(wx.EVT_TEXT_ENTER,frame.find_next)
    body.Add(frame.find,0,wx.EXPAND|wx.BOTTOM,6)
    frame.controls=wx.ListBox(targets)
    frame.controls.SetName("Controls in the captured window")
    frame.controls.Bind(wx.EVT_LISTBOX,lambda e:frame.refresh_actions())
    frame.controls.Bind(wx.EVT_LISTBOX_DCLICK,frame.preview_target)
    body.Add(frame.controls,1,wx.EXPAND|wx.BOTTOM,6)
    frame.position=wx.StaticText(targets,label="Capture a window to list its controls.")
    body.Add(frame.position,0,wx.BOTTOM,8)
    actions=wx.WrapSizer()
    frame.preview_button=button(targets,"&Preview highlight",frame.preview_target)
    frame.live_button=button(targets,"Show in &original window",frame.highlight)
    for item in (frame.preview_button,frame.live_button): actions.Add(item,0,wx.RIGHT,6)
    body.Add(actions,0,wx.EXPAND)
    screen,screen_layout=page("Snapshot")
    screen_layout.Add(heading(screen,"Captured window",16),0,wx.BOTTOM,8)
    frame.image_note=wx.StaticText(screen,label="Capture a window to preview it here.",style=wx.ST_ELLIPSIZE_END)
    screen_layout.Add(frame.image_note,0,wx.EXPAND|wx.BOTTOM,8)
    frame.thumbnail=wx.StaticBitmap(screen)
    frame.thumbnail.SetName("Captured window preview")
    screen_layout.Add(frame.thumbnail,0,wx.ALIGN_CENTER_HORIZONTAL)
    screen.Bind(wx.EVT_SIZE,frame.resize_preview)
    workspace=wx.BoxSizer(wx.HORIZONTAL)
    frame.side=wx.Panel(panel)
    sidebar=wx.BoxSizer(wx.VERTICAL)
    sidebar.Add(heading(frame.side,"Chats",16),0,wx.BOTTOM,6)
    sidebar.Add(button(frame.side,"&New chat",frame.new_chat),0,wx.EXPAND|wx.BOTTOM,6)
    frame.chat_list=wx.ListBox(frame.side,size=(frame.FromDIP(160),-1),style=wx.LB_SINGLE)
    frame.chat_list.SetName("Saved conversations")
    frame.chat_list.Bind(wx.EVT_LISTBOX,frame.select_chat)
    sidebar.Add(frame.chat_list,1,wx.EXPAND)
    frame.side.SetSizer(sidebar)
    workspace.Add(frame.side,0,wx.EXPAND|wx.LEFT|wx.TOP|wx.BOTTOM,12)
    workspace.Add(frame.tabs,1,wx.EXPAND|wx.ALL,12)
    outer.Add(workspace,1,wx.EXPAND)
    frame.sidebar_toggle=button(hero,"Chats",frame.toggle_sidebar)
    top.Insert(0,frame.sidebar_toggle,0,wx.ALIGN_CENTER_VERTICAL|wx.RIGHT,8)
    if area.width<740:frame.side.Hide()
    frame.sync_chats()
    frame.render_chat()
    footer=wx.WrapSizer()
    frame.audio=wx.CheckBox(panel,label="&Speak guidance")
    frame.audio.SetValue(True)
    frame.audio.Bind(wx.EVT_CHECKBOX,frame.toggle_audio)
    footer.Add(frame.audio,0,wx.ALIGN_CENTER_VERTICAL|wx.RIGHT,12)
    frame.replay=button(panel,"&Read again",lambda e:frame.voice.Speak(frame.last_guidance or frame.output.GetValue(),3))
    footer.Add(frame.replay)
    frame.command_button=button(panel,"Voice &command",lambda e:frame.dictate(e,True))
    frame.command_button.SetToolTip("Ctrl+Shift+Space. Say Help for available commands.")
    footer.Add(frame.command_button,0,wx.LEFT,8)
    outer.Add(footer,0,wx.LEFT|wx.RIGHT|wx.BOTTOM,14)
    panel.SetSizer(outer)
    menu_bar=wx.MenuBar()
    navigate=wx.Menu()
    for label,handler in (
        ("&New chat\tCtrl+N",frame.new_chat),
        ("Chat &history\tCtrl+H",frame.focus_chats),
        ("&Guidance tab\tCtrl+1",lambda e:frame.open_page(0)),
        ("&Controls tab\tCtrl+2",lambda e:frame.open_page(1)),
        ("&Snapshot tab\tCtrl+3",lambda e:frame.open_page(2)),
        ("&Dictate question\tCtrl+Shift+M",frame.dictate),
        ("Stop audio\tEsc",frame.stop_audio),
    ):
        item=navigate.Append(wx.ID_ANY,label)
        frame.Bind(wx.EVT_MENU,handler,item)
    menu_bar.Append(navigate,"&Navigate")
    voice_menu=wx.Menu()
    for label,callback in (("Voice &command\tCtrl+Shift+Space",lambda e:frame.dictate(e,True)),
                           ("Command &help",lambda e:frame.run_command("help")),
                           ("Choose &microphone...",frame.choose_microphone),
                           ("Dictation &language...",frame.choose_language),
                           ("Play last &recording",frame.play_recording)):
        frame.Bind(wx.EVT_MENU,callback,voice_menu.Append(wx.ID_ANY,label))
    menu_bar.Append(voice_menu,"&Voice")
    frame.SetMenuBar(menu_bar)
    frame.CreateStatusBar()
    frame.refresh_actions()
    frame.capture_button.SetFocus()
