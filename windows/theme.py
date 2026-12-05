import ctypes
from ctypes import wintypes
import wx

LIGHT = {"window":"#F6F7F5","card":"#FFFFFF","text":"#1B2422","text_muted":"#4B5855","divider":"#D5DAD6","input_border":"#6B7773","accent":"#0B5560","accent_hover":"#094651","accent_press":"#073A43","on_accent":"#FFFFFF","brand_dark":"#173D42","brand_lime":"#CEEF93","windows_fg":"#0B4A52","windows_bg":"#DCEFEE","ai_fg":"#6A4600","ai_bg":"#FFF0C7","info_fg":"#17497A","info_bg":"#E3EFFB","ok_fg":"#1B5E34","ok_bg":"#E1F3E6","warn_fg":"#6A4600","warn_bg":"#FFF0C7","error_fg":"#9B1C27","error_bg":"#FCE8EA","recording":"#B3261E","highlight":"#FFAB00"}

def is_high_contrast():
    class HC(ctypes.Structure):
        _fields_=[("size",wintypes.UINT),("flags",wintypes.DWORD),("scheme",wintypes.LPWSTR)]
    hc=HC()
    hc.size=ctypes.sizeof(hc)
    ctypes.windll.user32.SystemParametersInfoW(0x42,ctypes.sizeof(hc),ctypes.byref(hc),0)
    return bool(hc.flags & 1)

def color(key):
    if not is_high_contrast():return wx.Colour(LIGHT[key])
    system=wx.SYS_COLOUR_WINDOW if key in ("window","card") or key.endswith("_bg") else wx.SYS_COLOUR_HIGHLIGHT if key=="highlight" else wx.SYS_COLOUR_WINDOWTEXT
    return wx.SystemSettings.GetColour(system)

