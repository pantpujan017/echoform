import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

@unittest.skipUnless(sys.platform=="win32","Windows UI")
class WorkspaceTest(unittest.TestCase):
    def test_states(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
        import companion as c
        from PIL import Image
        from window_capture import capture_pixels
        app=c.wx.GetApp() or c.wx.App(False)
        with tempfile.TemporaryDirectory() as tmp:
            config=c.wx.FileConfig(localFilename=str(Path(tmp)/"prefs"))
            with patch.object(c.wx,"Config",return_value=config):
                frame=c.Panel(False,Path(tmp)/"history.db")
            try:
                frame.Show(); app.Yield()
                if os.getenv("ECHO_SCREENSHOT"):
                    size=frame.GetSize()
                    capture_pixels(frame.GetHandle(),size.width,size.height).save(os.environ["ECHO_SCREENSHOT"])
                    print("Window DPI:",frame.GetDPI())
                frame.snapshot=("Fixture",(0,0,300,200),[],Image.new("RGB",(300,200)))
                for busy,listening in ((False,None),(True,None),(False,object())):
                    frame.running=busy; frame.listener=listening; frame.refresh_actions()
            finally:
                frame.listener=None;frame.running=False;frame.close(None)
