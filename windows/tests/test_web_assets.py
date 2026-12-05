import re
import unittest
from pathlib import Path

UI=Path(__file__).resolve().parents[2]/"desktop"/"ui"
def luminance(value):
    value=value[1:]
    if len(value)==3:value="".join(c*2 for c in value)
    rgb=[int(value[i:i+2],16)/255 for i in (0,2,4)]
    return sum(w*(x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4) for w,x in zip((.2126,.7152,.0722),rgb))

class WebAssetsTest(unittest.TestCase):
    def test_palettes(self):
        css=(UI/"app.css").read_text("utf-8-sig")
        for block in re.findall(r":root\{([^}]+)",css)[:2]:
            palette=dict(re.findall(r"--([\w-]+):(#[0-9a-fA-F]+)",block))
            for a,b,minimum in [("text","bg",4.5),("text","surface",4.5),("text","bubble",4.5),
                                 ("muted","bg",4.5),("on","accent",4.5),("on","press",4.5),
                                 ("win","win-bg",4.5),("ai","ai-bg",4.5),("error","surface",4.5),
                                 ("record","surface",4.5),("stroke","surface",3),("focus","bg",3)]:
                low,high=sorted(map(luminance,(palette[a],palette[b])))
                self.assertGreaterEqual((high+.05)/(low+.05),minimum,(a,b))
    def test_offline_and_plain_text(self):
        for name in ("index.html","app.css","app.js"):
            code=(UI/name).read_text("utf-8-sig")
            self.assertNotRegex(code,r"https?://")
            self.assertNotRegex(code,r"\.innerHTML\s*=")
