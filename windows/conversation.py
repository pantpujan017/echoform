"""Chat navigation, persistent history and question answering."""

import json
import re
import threading

import wx
from PIL import Image

from chats import context_for


LOCATION_ALIASES = {
    "volume": {"volume", "mute", "speaker", "sound", "audio"},
    "mute": {"volume", "mute", "speaker", "sound", "audio"},
    "speaker": {"volume", "mute", "speaker", "sound", "audio"},
    "sound": {"volume", "mute", "speaker", "sound", "audio"},
    "audio": {"volume", "mute", "speaker", "sound", "audio"},
    "play": {"play", "pause"},
    "pause": {"play", "pause"},
    "search": {"search", "find", "lookup"},
    "find": {"search", "find", "lookup"},
    "settings": {"settings", "preferences", "options"},
    "preferences": {"settings", "preferences", "options"},
    "fullscreen": {"full screen", "fullscreen"},
    "captions": {"captions", "subtitles", "subtitle"},
    "subtitles": {"captions", "subtitles", "subtitle"},
}

STOPWORDS = {
    "where", "what", "which", "who", "is", "are", "the", "a", "an", "can", "could",
    "would", "you", "please", "highlight", "show", "me", "find", "locate", "button",
    "control", "item", "on", "in", "of", "to", "for", "it", "this", "that", "there",
    "here", "my", "our", "your",
}

ACTION_WORDS = {
    "change", "adjust", "turn", "set", "click", "press", "tap", "increase", "decrease",
    "raise", "lower", "louder", "quieter", "mute", "unmute",
}

SUMMARY_REQUESTS = {
    "summarize", "summarise", "summarize it", "summarise it",
    "summarize this chat", "summarize the whole chat", "summarize our conversation",
}


def target_box(target):
    """Accept box, box_2d [ymin,xmin,ymax,xmax], or explicit edge keys."""
    if not isinstance(target,dict):
        return None
    try:
        if all(key in target for key in ("left","top","right","bottom")):
            box=(target["left"],target["top"],target["right"],target["bottom"])
        elif "box_2d" in target:
            y1,x1,y2,x2=target["box_2d"]
            box=(x1,y1,x2,y2)
        elif "box" in target:
            box=tuple(target["box"])
        else:
            return None
        x1,y1,x2,y2=map(float,box)
    except (TypeError,ValueError):
        return None
    if not (0<=x1<x2<=1000 and 0<=y1<y2<=1000):
        return None
    return x1,y1,x2,y2


def target_point(target):
    if not isinstance(target,dict) or "point" not in target:
        return None
    try:
        x,y=map(float,target["point"])
    except (TypeError,ValueError):
        return None
    return (x,y) if 0<=x<=1000 and 0<=y<=1000 else None


def name_matches(name, query):
    """Allow unnamed controls, or named controls related to the question."""
    control=str(name or "").casefold().strip()
    if not control:
        return True
    text=query.casefold()
    if control not in STOPWORDS and control in text:
        return True
    words=set(re.findall(r"[a-z]+",text))
    content=[word for word in words if len(word)>2 and word not in STOPWORDS]
    wanted=set()
    for word in content:
        wanted |= LOCATION_ALIASES.get(word,set())
    if any(term and term in control for term in wanted):
        return True
    return bool(content) and all(word in control for word in content)


class ConversationActions:
    def snap_rect(self, rect, query=""):
        """Snap a coarse model box to a nearby UI Automation rectangle, if one fits."""
        if not self.snapshot or len(self.snapshot) < 5:
            return rect
        geometry=self.snapshot[4]
        left,top,right,bottom=self.snapshot[1]
        window_area=max(1,(right-left)*(bottom-top))
        x1,y1,x2,y2=rect
        area=max(1,(x2-x1)*(y2-y1))
        cx,cy=(x1+x2)/2,(y1+y2)/2
        diagonal=max(1,((x2-x1)**2+(y2-y1)**2)**0.5)
        best=None
        best_score=0.0
        for role,name,candidate in geometry:
            if query and not name_matches(name, query):
                continue
            cl,ct,cr,cb=candidate
            candidate_area=max(1,(cr-cl)*(cb-ct))
            if candidate_area > window_area*0.4 or candidate_area < 16:
                continue
            overlap_w=min(x2,cr)-max(x1,cl)
            overlap_h=min(y2,cb)-max(y1,ct)
            if overlap_w<=0 or overlap_h<=0:
                continue
            overlap=overlap_w*overlap_h
            union=area+candidate_area-overlap
            iou=overlap/union if union else 0.0
            candidate_cx,candidate_cy=(cl+cr)/2,(ct+cb)/2
            distance=((cx-candidate_cx)**2+(cy-candidate_cy)**2)**0.5
            if iou<0.04 and distance>diagonal*0.9:
                continue
            proximity=max(0.0,1.0-distance/(diagonal*1.5))
            size_similarity=min(area,candidate_area)/max(area,candidate_area)
            score=iou*5.0+proximity*2.0+size_similarity*2.0
            if score>best_score:
                best_score=score
                best=candidate
        return best if best is not None and best_score>=0.8 else rect

    def snap_point(self, x, y, query=""):
        """Return the smallest UI Automation rectangle containing a model point."""
        if not self.snapshot or len(self.snapshot) < 5:
            return None
        left,top,right,bottom=self.snapshot[1]
        window_area=max(1,(right-left)*(bottom-top))
        best=None
        best_area=None
        for role,name,(cl,ct,cr,cb) in self.snapshot[4]:
            if query and not name_matches(name, query):
                continue
            area=(cr-cl)*(cb-ct)
            if area<16 or area>window_area*0.75:
                continue
            if not (cl-10<=x<=cr+10 and ct-10<=y<=cb+10):
                continue
            if best is None or area<best_area:
                best=(cl,ct,cr,cb)
                best_area=area
        return best

    def point_box(self, point):
        if not self.snapshot:
            return None
        left,top,right,bottom=self.snapshot[1]
        half_x=24/max(1,right-left)*1000
        half_y=24/max(1,bottom-top)*1000
        x,y=point
        return [max(0,x-half_x),max(0,y-half_y),min(1000,x+half_x),min(1000,y+half_y)]

    def refine_grounding(self, answer, image, query, runtime):
        """Use the model's center point, then snap to UIA or zoom in for a tight box."""
        if image is None or not self.snapshot:
            return answer
        def parse(text):
            try:
                return json.loads(text[text.index("{"):text.rindex("}")+1])
            except Exception:
                return None
        data=parse(answer)
        targets=data.get("targets",[]) if data else []
        first=targets[0] if targets else None
        summary=str((data or {}).get("summary") or "Located it visually.")
        name=str((first or {}).get("name") or "target")[:120]
        point=target_point(first) if first else None
        if point is None:
            strict=('Return only valid JSON in this exact shape: {"name":"object name","point":[x,y]}. '
                    'Locate the center of the object the user asked for: '+query+'. '
                    'point must be integers 0 through 1000 relative to this screenshot. '
                    'The object is visible; give your best approximate point. Do not write prose.')
            try:
                retry=parse(runtime.ask(image,strict))
            except Exception:
                retry=None
            if retry:
                retry_targets=retry.get("targets",[])
                retry_target=retry_targets[0] if retry_targets else retry
                point=target_point(retry_target)
                if point is not None:
                    name=str(retry_target.get("name") or name)[:120]
                    summary=str((data or {}).get("summary") or retry.get("summary") or summary)
        if point is None:
            return answer
        try:
            left,top,right,bottom=self.snapshot[1]
            window_width=max(1,right-left)
            window_height=max(1,bottom-top)
            screen_x=left+point[0]/1000*window_width
            screen_y=top+point[1]/1000*window_height
            snapped=self.snap_point(screen_x,screen_y,query)
            if snapped is not None:
                cl,ct,cr,cb=snapped
                box=[(cl-left)/window_width*1000,(ct-top)/window_height*1000,
                     (cr-left)/window_width*1000,(cb-top)/window_height*1000]
                return json.dumps({"summary":summary,"targets":[{"name":name,"box":box}]})
            image_width,image_height=image.size
            crop_screen=max(120,min(240,int(min(window_width,window_height)*0.3)))
            half_x=crop_screen/2*image_width/window_width
            half_y=crop_screen/2*image_height/window_height
            px,py=point[0]/1000*image_width,point[1]/1000*image_height
            cx1,cy1=max(0,int(px-half_x)),max(0,int(py-half_y))
            cx2,cy2=min(image_width,int(px+half_x)),min(image_height,int(py+half_y))
            if cx2<=cx1 or cy2<=cy1:
                fallback=self.point_box(point)
                return json.dumps({"summary":summary,"targets":[{"name":name,"box":fallback}]}) if fallback else answer
            crop=image.crop((cx1,cy1,cx2,cy2))
            scale=max(1,min(4,int(1024/max(crop.width,crop.height))))
            if scale>1:
                crop=crop.resize((crop.width*scale,crop.height*scale),Image.LANCZOS)
            prompt=('This is a close-up crop of a screenshot. The user is looking for: '+query+'. '
                    'Return ONLY JSON with keys summary (one short sentence) and targets with exactly one object. '
                    'Each target must have name, left, top, right, bottom as integers 0 through 1000 relative to THIS crop. '
                    'These four numbers are the tight edges of the object itself, not the surrounding area. '
                    'right must be greater than left and bottom must be greater than top. '
                    'Use an empty targets list if uncertain.')
            refined=runtime.ask(crop,prompt)
            refined_data=json.loads(refined[refined.index("{"):refined.rindex("}")+1])
            refined_targets=refined_data.get("targets",[])
            refined_target=refined_targets[0] if refined_targets else None
            refined_name=str(refined_target.get("name") or "") if refined_target else ""
            box=(target_box(refined_target)
                 if refined_target and (not refined_name or name_matches(refined_name,query)) else None)
            if box is None:
                fallback=self.point_box(point)
                return json.dumps({"summary":summary,"targets":[{"name":name,"box":fallback}]}) if fallback else answer
            rx1,ry1,rx2,ry2=box
            full_x1=(cx1+rx1/1000*(cx2-cx1))/image_width*1000
            full_y1=(cy1+ry1/1000*(cy2-cy1))/image_height*1000
            full_x2=(cx1+rx2/1000*(cx2-cx1))/image_width*1000
            full_y2=(cy1+ry2/1000*(cy2-cy1))/image_height*1000
            return json.dumps({"summary":summary,"targets":[{"name":name,"box":[
                round(full_x1),round(full_y1),round(full_x2),round(full_y2)]}]})
        except Exception:
            return answer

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
        if self.view.ready:self.view.emit("history");return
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
            self.target=None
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
        if (scan or task) and not self.snapshot and not getattr(self,"target",None):self.tell("Capture a window first.");return
        if not (scan or task or self.question.GetValue().strip() or self.snapshot):self.tell("Type a message to begin.");return
        typed=self.question.GetValue().strip()
        chat_summary=not (scan or task) and typed.casefold().strip(" .?!") in SUMMARY_REQUESTS
        if getattr(self,"target",None) and not chat_summary and not self.refresh_capture():return
        q=typed or "Summarize this application screen in one sentence."
        original_q=q
        ground=False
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
            words=set(re.findall(r"[a-z]+",q.casefold()))
            content=[word for word in words if len(word)>2 and word not in STOPWORDS]
            wanted=set()
            for word in content:
                wanted |= LOCATION_ALIASES.get(word,set())
            location_intent=bool(words & {"find","where","locate","highlight"}) or {"show","me"} <= words
            if not location_intent and wanted and words & ACTION_WORDS:
                location_intent=True
            matched=None
            fallback=None
            for i,(name,role,rect) in enumerate(self.snapshot[2] if self.snapshot else []):
                control=name.casefold()
                if not location_intent or len(name)<=2 or control in STOPWORDS:continue
                if control in q.casefold():
                    matched=i
                    break
                if fallback is None and any(term in control for term in wanted):
                    fallback=i
            if matched is None:
                matched=fallback
            if matched is not None:
                name,role,rect=self.snapshot[2][matched]
                self.controls.SetSelection(matched)
                self.tabs.SetSelection(1)
                self.controls.SetFocus()
                reply=name+" selected. "+self.location(rect)+" Highlighting it in the original window."
                self.chats.add(self.chat,"You",q)
                self.chats.add(self.chat,"Echoform",reply,"ai" if role=="visual estimate" else "windows")
                self.sync_chats();self.render_chat()
                self.question.Clear()
                self.tell(reply)
                wx.CallAfter(self.highlight,None,False,5000)
                return
            if location_intent and self.snapshot:
                ground=True
                scan=True
                q=('Output valid JSON only; do not write any prose outside it. '
                   'Inspect the screenshot. The user asks: "'+original_q+'". '
                   'Return a JSON object with keys summary (one short sentence) and targets containing exactly one object with name and point. '
                   'point is [x,y] as integers 0 through 1000 relative to the image, at the center of the object itself. '
                   'If the object is small, give your best approximate center. '
                   'Use an empty targets list only if the object is truly not visible.')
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
        prompt_label=original_q if ground else "Describe screen" if scan else "Explain error" if task=="error" else "What changed?" if task=="changes" else q
        self.chats.add(origin,"You",prompt_label)
        self.sync_chats();self.render_chat()
        self.question.Clear()
        image=self.snapshot[3] if self.snapshot else None
        summary=q.casefold().strip(" .?!") in SUMMARY_REQUESTS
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
                if ground and self.job==job and self.version==ticket:
                    answer=self.refine_grounding(answer,image,original_q,runtime)
            except Exception: answer="Error: I could not get an answer. Check the local AI files or restart Echoform."
            wx.CallAfter(done,answer)
        def done(answer):
            if not self or self.job!=job:return
            self.running=False
            self.refresh_actions()
            current=self.chat==origin and self.version==ticket
            locate_index=None
            if scan:
                try:
                    data=json.loads(answer[answer.index("{"):answer.rindex("}")+1])
                    summary=str(data["summary"])
                    if not current:
                        self.chats.add(origin,"Echoform",summary,"ai")
                        if self.chat==origin:self.render_chat()
                        return
                    l,t,r,b=self.snapshot[1]
                    start=len(self.snapshot[2])
                    for target in data.get("targets",[])[:3]:
                        box=target_box(target)
                        if box is None:
                            point=target_point(target)
                            box=self.point_box(point) if point is not None else None
                        if box is None:continue
                        x,y,z,w=box
                        rect=(int(l+x*(r-l)/1000),int(t+y*(b-t)/1000),int(l+z*(r-l)/1000),int(t+w*(b-t)/1000))
                        rect=self.snap_rect(rect, original_q if ground else "")
                        name=str(target.get("name") or "target")[:120]
                        self.snapshot[2].append((name,"visual estimate",rect))
                        self.controls.Append(name+" \u00b7 AI estimate")
                    answer=summary
                    if ground and len(self.snapshot[2])>start:
                        query_words=[word for word in re.findall(r"[a-z]+",original_q.casefold()) if len(word)>2 and word not in STOPWORDS]
                        aliases=set()
                        for word in query_words:
                            aliases |= LOCATION_ALIASES.get(word,set())
                        best=start
                        best_score=-1
                        for index in range(start,len(self.snapshot[2])):
                            target_name=self.snapshot[2][index][0].casefold()
                            score=2*sum(1 for word in query_words if word in target_name)
                            score+=sum(1 for term in aliases if term in target_name)
                            if score>best_score:
                                best_score=score
                                best=index
                        locate_index=best
                        self.controls.SetSelection(best)
                        self.tabs.SetSelection(1)
                        answer=summary+" Highlighting it on screen."
                    elif self.controls.GetCount() and self.controls.GetSelection()<0:
                        self.controls.SetSelection(0)
                    if ground and locate_index is None:
                        answer=summary+" I could not place a reliable highlight."
                    self.refresh_actions()
                except (ValueError,TypeError,KeyError):
                    if not answer.startswith("Error:"):answer="Could not reliably locate visual controls. Try asking a specific question."
            notice=self.ai_note() if not answer.startswith("Error:") else ""
            self.chats.add(origin,"Echoform",answer+notice,"ai")
            if self.chat==origin:
                self.render_chat()
                if current:self.tell(answer+notice)
                if current and locate_index is not None:
                    wx.CallAfter(self.highlight,None,False,5000)
        threading.Thread(target=work,daemon=True).start()
