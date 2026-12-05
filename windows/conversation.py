"""Chat navigation, persistent history and question answering."""

import json
import threading

import wx
from PIL import Image

from chats import context_for


class ConversationActions:
    def sync_chats(self):
        rows=self.chats.list()
        self.chat_ids=[row[0] for row in rows]
        self.chat_list.Set([row[1] for row in rows])
        self.chat_list.SetSelection(self.chat_ids.index(self.chat))

    def render_chat(self):
        from theme import color
        from workspace_view import GUIDE
        caret=self.output.GetInsertionPoint()
        follow=caret>=self.output.GetLastPosition()
        self.output.Freeze()
        try:
            self.output.ChangeValue("")
            turns=self.chats.turns(self.chat)
            for speaker,body,source in turns:
                tag={"windows":"from Windows","ai":"AI answer"}.get(source)
                self.output.SetDefaultStyle(wx.TextAttr(color("text"),color("card"),self.output.Font.Bold()))
                self.output.AppendText(speaker+(" - "+tag if tag else "")+"\n")
                self.output.SetDefaultStyle(wx.TextAttr(color("text"),color("card"),self.output.Font))
                self.output.AppendText(body+"\n\n")
            if not turns:self.output.ChangeValue(GUIDE if not self.snapshot else "Ask a question about this window.")
            point=self.output.GetLastPosition() if follow else min(caret,self.output.GetLastPosition())
            self.output.SetInsertionPoint(point);self.output.ShowPosition(point)
        finally:self.output.Thaw()

    def last_answer(self):
        return next((body for speaker,body,_ in reversed(self.chats.turns(self.chat)) if speaker=="Echoform"),"")

    def read_answer(self):
        self.announcer.previous=None
        self.tell(self.last_answer() or "No answer yet.")

    def copy_answer(self):
        answer=self.last_answer()
        if answer and wx.TheClipboard.Open():
            try:wx.TheClipboard.SetData(wx.TextDataObject(answer))
            finally:wx.TheClipboard.Close()
            self.tell("Answer copied.")

    def focus_chats(self,event):
        if self.GetSize().width<self.FromDIP(700):
            with wx.Dialog(self,title="Chat history") as d:
                s=wx.BoxSizer(wx.VERTICAL);rows=self.chats.list()
                lb=wx.ListBox(d,choices=[title for _,title in rows],name="Chat history")
                lb.SetSelection([i for i,_ in rows].index(self.chat));s.Add(lb,1,wx.EXPAND)
                def act(action):
                    i=lb.GetSelection()
                    if i>=0:self.switch_chat(rows[i][0])
                    d.EndModal(wx.ID_OK)
                    if action=="New chat":self.new_chat(None)
                    if action in ("Rename","Delete"):self.manage_chat(action.lower())
                row=wx.WrapSizer()
                for name in ("Open","New chat","Rename","Delete"):
                    w=wx.Button(d,label=name);row.Add(w);w.Bind(wx.EVT_BUTTON,lambda e,n=name:act(n))
                s.Add(row);d.SetSizerAndFit(s);d.ShowModal()
            return
        self.side.Show(not self.side.IsShown())
        self.config.WriteBool("sidebar",self.side.IsShown())
        self.side.GetParent().Layout()
        if self.side.IsShown():self.chat_list.SetFocus()

    def manage_chat(self,action):
        if self.running:self.tell("Stop the answer before changing chats.");return
        if action=="rename":
            with wx.TextEntryDialog(self,"Enter a chat name.","Rename chat",dict(self.chats.list())[self.chat]) as d:
                if d.ShowModal()==wx.ID_OK and d.Value.strip():self.chats.rename(self.chat,d.Value.strip());self.sync_chats()
            return
        message="Delete all saved chats?" if action=="all" else "Delete this chat?"
        if wx.MessageBox(message,"Delete chats",wx.YES_NO|wx.NO_DEFAULT|wx.ICON_WARNING,self)!=wx.YES:return
        self.chats.delete(self.chat_ids if action=="all" else [self.chat])
        rows=self.chats.list()
        self.chat=-1
        self.switch_chat(rows[0][0] if rows else self.chats.create())

    def new_chat(self,event):
        self.switch_chat(self.chats.create() if self.chats.turns(self.chat) else self.chat)

    def select_chat(self,event):
        self.switch_chat(self.chat_ids[self.chat_list.GetSelection()])

    def switch_chat(self,chat):
        if chat!=self.chat:
            self.cancel_listener()
            self.stop_playback()
            self.last_recording=None
            self.announcer.stop()
            self.version+=1
            self.last_guidance=""
            self.chat=chat
            self.previous_image=self.snapshot=None
            self.controls.Clear()
            self.question.Clear()
            self.find.Clear()
            self.source.SetLabel("Capture a window with Ctrl+Alt+F8.")
            self.update_preview()
            self.config.WriteInt("selectedChat",chat)
            self.config.Flush()
        self.sync_chats()
        self.render_chat()
        self.tabs.ChangeSelection(0)
        self.refresh_actions()
        self.question.SetFocus()

    def ask(self,event,scan=False,task=None):
        if self.listener:return
        if self.running:return
        if (scan or task) and not self.snapshot:self.tell("Capture a window first.");return
        if not (scan or task or self.question.GetValue().strip() or self.snapshot):self.tell("Type a message to begin.");return
        q=self.question.GetValue().strip() or "Summarize this application screen in one sentence."
        if task=="error":
            q="Quote any visible error or validation message. Briefly explain it and one next step supported by the screen. If no error is visible, say so."
        elif task=="changes":
            if self.previous_image is None:
                self.tell("Capture the same window twice to compare changes.")
                return
            q="The left screenshot is BEFORE and the right screenshot is AFTER. Briefly describe the visible change. If no change is clear, say so."
        elif scan:
            q = ('Inspect the screenshot. Return ONLY JSON with keys summary (one short sentence) '
                 'and targets (up to three objects, each with name and box). '
                 'box is [left,top,right,bottom] expressed in integers 0 through 1000 relative to the image. '
                 'Only include clearly visible interactive controls. Use an empty list if uncertain.')
        else:
            for i,(name,role,rect) in enumerate(self.snapshot[2] if self.snapshot else []):
                if len(name)>2 and name.casefold() in q.casefold() and q.lower().startswith(("find","where","locate","highlight")):
                    self.controls.SetSelection(i)
                    self.tabs.SetSelection(1)
                    self.controls.SetFocus()
                    reply=name+" selected. "+self.location(rect)+" See the outline on the Window page."
                    self.chats.add(self.chat,"You",q)
                    self.chats.add(self.chat,"Echoform",reply,"ai" if role=="visual estimate" else "windows")
                    self.sync_chats();self.render_chat()
                    self.question.Clear()
                    self.tell(reply)
                    return
        if self.running: self.tell("A local answer is already being generated.");return
        self.running=True
        import time
        self.started=time.monotonic()
        self.job+=1
        job=self.job
        runtime=self.vision
        ticket=self.version
        origin=self.chat
        history=self.chats.transcript(origin)
        prompt_label="Describe screen" if scan else "Explain error" if task=="error" else "What changed?" if task=="changes" else q
        self.chats.add(origin,"You",prompt_label)
        self.sync_chats();self.render_chat()
        self.question.Clear()
        image=self.snapshot[3] if self.snapshot else None
        summary=q.casefold().strip(" .?!") in ("summarize","summarise","summarize it","summarise it","summarize this chat","summarize the whole chat","summarize our conversation")
        if summary:
            image=None
            q="Summarize the whole conversation below, including early topics, decisions and unresolved questions."
        if task=="changes":
            before=self.previous_image.copy()
            after=image.copy()
            before.thumbnail((760,760));after.thumbnail((760,760))
            image=Image.new("RGB",(before.width+after.width+12,max(before.height,after.height)),"white")
            image.paste(before,(0,0));image.paste(after,(before.width+12,0))
        self.tell("Comparing the two captures locally." if task=="changes" else "Thinking on this PC...")
        def work():
            try:
                context=context_for(history,runtime) if history else ""
                prompt=("Previous conversation:\n"+context+"\n\nCurrent request:\n" if context else "")+q
                answer=runtime.ask(image,prompt)
            except Exception: answer="Error: I could not get an answer. Check the local AI files or restart Echoform."
            wx.CallAfter(done,answer)
        def done(answer):
            if not self or self.job!=job:return
            self.running=False
            self.refresh_actions()
            current=self.chat==origin and self.version==ticket
            if scan:
                try:
                    data=json.loads(answer[answer.index("{"):answer.rindex("}")+1])
                    summary=str(data["summary"])
                    if not current:
                        self.chats.add(origin,"Echoform",summary,"ai")
                        if self.chat==origin:self.render_chat()
                        return
                    l,t,r,b=self.snapshot[1]
                    for target in data.get("targets",[])[:3]:
                        x,y,z,w=map(float,target["box"])
                        if not (0<=x<z<=1000 and 0<=y<w<=1000):continue
                        rect=(int(l+x*(r-l)/1000),int(t+y*(b-t)/1000),int(l+z*(r-l)/1000),int(t+w*(b-t)/1000))
                        name=str(target["name"])[:120]
                        self.snapshot[2].append((name,"visual estimate",rect))
                        self.controls.Append(name+" \u00b7 AI estimate")
                    if self.controls.GetCount() and self.controls.GetSelection()<0:self.controls.SetSelection(0)
                    answer=summary
                except (ValueError,TypeError,KeyError):
                    if not answer.startswith("Error:"):answer="Could not reliably locate visual controls. Try asking a specific question."
            notice=self.ai_note() if not answer.startswith("Error:") else ""
            self.chats.add(origin,"Echoform",answer+notice,"ai")
            if self.chat==origin:
                self.render_chat()
                if current:self.tell(answer+notice)
        threading.Thread(target=work,daemon=True).start()
