import ast
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from chats import Chats

class StorageTest(unittest.TestCase):
    def test_old_database(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"old"
            db=sqlite3.connect(path)
            db.executescript("CREATE TABLE chat(id INTEGER PRIMARY KEY,title TEXT);CREATE TABLE turn(id INTEGER PRIMARY KEY,chat_id INTEGER,speaker TEXT,body TEXT);INSERT INTO chat VALUES(1,'Earlier');INSERT INTO turn VALUES(1,1,'You','Hello');")
            db.close()
            chats=Chats(path)
            self.assertEqual(chats.turns(1),[("You","Hello",None)])
            chats.add(1,"Echoform","Search","windows")
            self.assertEqual(chats.transcript(1),"You: Hello\n\nEchoform: Search")
            chats.create();chats.prune(1);self.assertEqual(chats.list(),[(1,"Earlier")])
            chats.db.close()

@unittest.skipUnless(sys.platform=="win32","Windows UI")
class AccessibilityTest(unittest.TestCase):
    def test_contrast(self):
        import companion
        from theme import LIGHT
        def lum(k):
            v=bytes.fromhex(LIGHT[k][1:])
            rgb=[x/255 for x in v]
            return sum(w*(x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4) for x,w in zip(rgb,(.2126,.7152,.0722)))
        for fg,bg in [("text","window"),("text_muted","card"),("on_accent","accent"),("recording","card")]+[(k+"_fg",k+"_bg") for k in ("windows","ai","info","ok","warn","error")]:
            a,b=sorted([lum(fg),lum(bg)])
            self.assertGreaterEqual((b+.05)/(a+.05),4.5,(fg,bg))

    def test_navigation(self):
        import companion as c
        app=c.wx.GetApp() or c.wx.App(False)
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(c.wx,"Config",return_value=c.wx.FileConfig(localFilename=str(Path(tmp)/"prefs"))):
                f=c.Panel(False,Path(tmp)/"test.db")
            try:
                f.Show();app.Yield()
                self.assertEqual(f.tabs.GetPageCount(),2)
                self.assertFalse(f.scan_button.IsShown())
                self.assertFalse(f.side.IsShown())
                keys=[]
                def check(w):
                    if isinstance(w,(c.wx.Button,c.wx.CheckBox,c.wx.TextCtrl,c.wx.ListBox)):
                        self.assertTrue(w.GetName())
                        if w.IsShownOnScreen() and "&" in w.Label:keys.append(w.Label.split("&")[1][0].lower())
                    for child in w.GetChildren():check(child)
                check(f)
                keys.extend(m.split("&")[1][0].lower() for _,m in f.GetMenuBar().GetMenus())
                self.assertEqual(len(keys),len(set(keys)))
                f.audio.SetValue(False)
                f.announcer.announce("Test status")
                self.assertEqual(f.status.Label,"Test status")
                f.new_chat(None);self.assertEqual(len(f.chats.list()),1)
                f.SetSize(f.FromDIP((450,390)));f.text_size(1);f.text_size(1);f.text_size(1)
                for pg in (0,1,2):f.open_page(pg);app.Yield()
            finally:f.close(None)

