import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

@unittest.skipUnless(sys.platform=="win32","Windows WebView2")
class WebWorkspaceTest(unittest.TestCase):
    def test_web_workspace(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
        import companion as c
        from web_workspace import decode
        for raw in ('[]','{"type":"bad"}','{"type":"ask","text":3}','{'):
            self.assertIsNone(decode(raw))
        app=c.wx.GetApp() or c.wx.App(False)
        errors=[]
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ,ECHOFORM_UI="web"):
            with patch.object(c.wx,"Config",return_value=c.wx.FileConfig(localFilename=temp+"/prefs")):
                f=c.Panel(False,Path(temp)/"history")
            f.Show()
            def verify():
                try:
                    self.assertTrue(f.view.ready,(f.view.browser.GetCurrentURL(),f.view.browser.RunScript("document.title")))
                    f.chats.add(f.chat,"You","Test question")
                    f.chats.add(f.chat,"Echoform","Fixture answer","windows")
                    f.view.sync()
                    from PIL import Image
                    f.snapshot=("Fixture",(0,0,200,120),[("Save","button",(10,10,50,40))],Image.new("RGB",(200,120),"white"),[])
                    f.controls.Set(["Save - Windows button"])
                    f.audio.Value=False
                    f.view.sync()
                    c.wx.CallLater(300,check_page)
                except Exception as e:finish(e)
            def check_page():
                try:
                    run=f.view.browser.RunScript
                    self.assertIn("Fixture answer",run("document.querySelector('#log').textContent")[1])
                    self.assertEqual(run("document.querySelector('#preview').naturalWidth.toString()")[1],"200")
                    self.assertTrue(run("document.querySelector('#contextName').textContent")[1].endswith("1 control"))
                    self.highlight_patch=patch.object(f,"highlight")
                    self.highlight_mock=self.highlight_patch.start()
                    self.addCleanup(self.highlight_patch.stop)
                    run("document.querySelector('#message').value='Where is Save?';document.querySelector('#send').click()")
                    c.wx.CallLater(300,check_answer)
                except Exception as e:finish(e)
            def check_answer():
                try:
                    self.assertEqual(f.controls.GetSelection(),0)
                    self.assertEqual(f.chats.turns(f.chat)[-1][2],"windows")
                    self.highlight_mock.assert_called_once()
                    f.view.browser.RunScript("document.querySelector('#settings').click()")
                    c.wx.CallLater(300,check_settings)
                except Exception as e:finish(e)
            def check_settings():
                try:
                    self.assertEqual(f.view.browser.RunScript("String(document.querySelector('dialog').open)")[1],"true")
                    f.view.browser.RunScript("document.querySelector('#cancel').click();document.querySelector('[data-action=new_chat]').click()")
                    c.wx.CallLater(300,check_chat)
                except Exception as e:finish(e)
            def check_chat():
                try:
                    self.assertEqual(len(f.chats.list()),2)
                    selected=f.chat
                    from main_window import CLASSIC_VIEW_ID, WEB_VIEW_ID
                    import ctypes
                    from ctypes import wintypes
                    send=ctypes.windll.user32.SendMessageW
                    send.argtypes=[wintypes.HWND,wintypes.UINT,wintypes.WPARAM,wintypes.LPARAM]
                    send(f.GetHandle(),0x0111,CLASSIC_VIEW_ID,0)
                    self.assertTrue(f.web_view.native.IsShown())
                    self.assertFalse(f.web_view.panel.IsShown())
                    send(f.GetHandle(),0x0111,WEB_VIEW_ID,0)
                    self.assertTrue(f.view.ready and f.web_view.panel.IsShown())
                    self.assertEqual(f.chat,selected)
                except Exception as e:finish(e);return
                finish()
            def finish(error=None):
                if error:errors.append(error)
                f.close(None)
                app.ExitMainLoop()
            c.wx.CallLater(2800,verify)
            app.MainLoop()
            if errors:raise errors[0]
