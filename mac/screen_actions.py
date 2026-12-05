"""Capture, locate and highlight controls in a target window."""

import time

import AppKit
import wx
from PIL import ImageDraw

from macos import activate_pid, keep_overlay_above, show_app
from window_capture import front_window, inspect_window, window_bounds


class ScreenActions:
    def resize_preview(self,event):
        event.Skip()
        if self and self.snapshot:
            wx.CallAfter(self.update_preview)

    def update_preview(self):
        if not self:return
        if not self.snapshot:
            self.thumbnail.SetBitmap(wx.NullBitmap)
            self.image_note.SetLabel("Capture a window to preview it here.")
            return
        image=self.snapshot[3].copy()
        w,h=self.tabs.GetClientSize()
        width=w//2 if self.GetClientSize().width>=self.FromDIP(700) else w
        image.thumbnail((max(80,width-64),max(60,h//2-60)))
        self.thumbnail.SetBitmap(wx.Bitmap.FromBuffer(image.width,image.height,image.tobytes()))
        self.image_note.SetLabel(self.snapshot[0])
        self.thumbnail.GetParent().Layout()

    def find_next(self,event):
        query=self.find.GetValue().strip().casefold()
        count=self.controls.GetCount()
        if not query:return
        for step in range(1,count+1):
            index=(self.controls.GetSelection()+step)%count
            if query in self.controls.GetString(index).casefold():
                self.controls.SetSelection(index)
                self.tell(self.controls.GetString(index)+". "+self.location(self.snapshot[2][index][2]))
                return
        self.tell("No matching control.")

    def delayed_capture(self,event):
        self.tell("Switch to the target application. Capture in five seconds.")
        self.Iconize(True)
        AppKit.NSApplication.sharedApplication().hide_(True)
        def finish():
            if not self:return
            self.capture(None)
            if not self.snapshot:
                self.Restore();self.Show();show_app()
        wx.CallLater(5000,finish)

    def capture(self,event):
        self.cancel_listener()
        window = front_window()
        if not window:
            self.tell("Switch to the application you want to inspect and press Cmd+Option+F8."); return
        prior=self.snapshot if getattr(self,"target",None) and self.target["id"]==window["id"] else None
        self.previous_image=None
        self.version += 1
        self.snapshot = None
        self.target = None
        self.update_preview()
        self.controls.Clear()
        self.source.SetLabel("No window captured")
        try: self.snapshot = inspect_window(window)
        except Exception as e: self.tell("Capture unavailable. "+str(e)); return
        self.tabs.ChangeSelection(0)
        self.question.Clear()
        self.target = window
        self.previous_image=prior[3] if prior else None
        self.update_preview()
        self.find.Clear()
        title,box,items,image,_ = self.snapshot
        self.source.SetLabel("Captured window: "+title)
        self.controls.Set([f"{name} - macOS {role}" for name,role,_ in items])
        if items: self.controls.SetSelection(0)
        show_app()
        self.Show(); self.Restore(); self.Raise()
        self.tell(f"{title}. {len(items)} accessible controls. Choose a control or ask about the screen.")
        self.question.SetFocus()

    def refresh_capture(self):
        """Recapture the target window so a question uses the current screen."""
        target=getattr(self,"target",None)
        if not target:
            return False
        box=window_bounds(target["id"])
        if box is None:
            self.tell("The captured window is no longer available. Capture it again.")
            return False
        window=dict(target,box=box)
        self.SetStatusText("Capturing the latest view...")
        try:
            snapshot=inspect_window(window)
        except Exception as e:
            self.tell("Capture unavailable. "+str(e))
            return False
        if self.snapshot:
            self.previous_image=self.snapshot[3]
        self.version+=1
        self.snapshot=snapshot
        title,_,items,_,_=snapshot
        window["title"]=title
        self.target=window
        self.source.SetLabel("Captured window: "+title)
        self.controls.Set([f"{name} - macOS {role}" for name,role,_ in items])
        if items:self.controls.SetSelection(0)
        self.update_preview()
        return True

    def location(self,rect):
        l,t,r,b = self.snapshot[1]
        x=(rect[0]+rect[2]-2*l)/(2*(r-l))
        y=(rect[1]+rect[3]-2*t)/(2*(b-t))
        return ("Upper" if y<.33 else "Lower" if y>.67 else "Middle")+" "+("left" if x<.33 else "right" if x>.67 else "center")+" of the window."

    def preview_target(self,event):
        index = self.controls.GetSelection()
        if not self.snapshot or index<0:
            self.tell("Select a captured control first.")
            return
        _,box,items,original,_ = self.snapshot
        name,role,target = items[index]
        image = original.copy()
        image.thumbnail((max(200,wx.GetDisplaySize().width-120),max(120,wx.GetDisplaySize().height-220)))
        sx,sy = image.width/(box[2]-box[0]),image.height/(box[3]-box[1])
        l,t,r,b = target
        rectangle=((l-box[0])*sx,(t-box[1])*sy,(r-box[0])*sx,(b-box[1])*sy)
        draw=ImageDraw.Draw(image)
        draw.rectangle(rectangle,outline="black",width=6)
        draw.rectangle(rectangle,outline="#ffbc28",width=3)
        dialog=wx.Dialog(self,title="Highlighted control")
        layout=wx.BoxSizer(wx.VERTICAL)
        caption=name+". "+self.location(target)
        layout.Add(wx.StaticText(dialog,label=caption),0,wx.ALL,6)
        bitmap=wx.Bitmap.FromBuffer(image.width,image.height,image.tobytes())
        layout.Add(wx.StaticBitmap(dialog,bitmap=bitmap))
        close=wx.Button(dialog,wx.ID_CANCEL,"Close preview")
        layout.Add(close,0,wx.ALL,6)
        dialog.SetSizerAndFit(layout)
        close.SetFocus()
        if self.audio.GetValue():self.voice.Speak(caption,3)
        try:dialog.ShowModal()
        finally:dialog.Destroy()

    def highlight(self,event,speak=True,duration=2200):
        index = self.controls.GetSelection()
        if not self.snapshot or index<0:
            self.tell("Select a captured control first.");return
        if not getattr(self,"target",None):
            self.tell("Capture a window first.");return
        name,role,(l,t,r,b) = self.snapshot[2][index]
        activate_pid(self.target["pid"])
        deadline = time.monotonic()+12
        ticket = self.version
        def outline():
            if not self or self.version!=ticket:return
            front=AppKit.NSWorkspace.sharedWorkspace().frontmostApplication()
            if front is None or front.processIdentifier()!=self.target["pid"]:
                if time.monotonic()<deadline:
                    activate_pid(self.target["pid"])
                    wx.CallLater(200,outline)
                else:
                    self.Restore()
                    self.tell("The target is covered. Switch to it and capture again.")
                return
            current=window_bounds(self.target["id"])
            if current is None:
                if time.monotonic()<deadline:
                    wx.CallLater(200,outline)
                else:
                    self.Restore()
                    self.tell("The target is covered. Switch to it and capture again.")
                return
            dx,dy=current[0]-self.snapshot[1][0],current[1]-self.snapshot[1][1]
            edges=[]
            for x,y,w,h in [(l,t,r-l,4),(l,b-4,r-l,4),(l,t,4,b-t),(r-4,t,4,b-t)]:
                edge=wx.Frame(None,style=wx.FRAME_NO_TASKBAR|wx.STAY_ON_TOP)
                edge.SetBackgroundColour("#ffab00");edge.SetSize(x+dx,y+dy,w,h)
                edge.ShowWithoutActivating();keep_overlay_above(edge);edges.append(edge)
            wx.CallLater(duration,lambda:[edge.Destroy() for edge in edges])
            if speak and self.audio.GetValue(): self.voice.Speak(name+" highlighted.",3)
        wx.CallLater(250,outline)
