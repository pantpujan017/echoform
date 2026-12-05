"""Read accessibility metadata and render one Windows window."""

import ctypes
from ctypes import wintypes

import comtypes.client as com
from PIL import Image, ImageDraw

user32 = ctypes.windll.user32
user32.GetForegroundWindow.restype = wintypes.HWND
com.GetModule("UIAutomationCore.dll")
from comtypes.gen import UIAutomationClient as UIA


def capture_pixels(hwnd, width, height):
    # Render only this window even when another window covers it.
    if width * height > 40_000_000:
        raise ValueError("Window too large to capture.")
    gdi = ctypes.windll.gdi32
    for name in ("CreateCompatibleDC", "CreateDIBSection", "SelectObject"):
        getattr(gdi, name).restype = wintypes.HANDLE
    dc = wintypes.HDC(gdi.CreateCompatibleDC(None))
    import struct
    header = struct.pack("<IiiHHIIiiII", 40,width,-height,1,32,0,0,0,0,0,0)
    bits = ctypes.c_void_p()
    bmp = wintypes.HANDLE(gdi.CreateDIBSection(dc,header,0,ctypes.byref(bits),None,0))
    old = wintypes.HANDLE(gdi.SelectObject(dc,bmp))
    try:
        if not bits.value or not user32.PrintWindow(hwnd,dc,2):
            raise ValueError("This application does not expose a window image.")
        return Image.frombytes("RGB",(width,height),ctypes.string_at(bits,width*height*4),"raw","BGRX")
    finally:
        gdi.SelectObject(dc,old)
        gdi.DeleteObject(bmp)
        gdi.DeleteDC(dc)


def inspect_window(hwnd):
    rect = wintypes.RECT()
    if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
        raise ValueError("The window is unavailable.")
    box = (rect.left, rect.top, rect.right, rect.bottom)
    if box[2] <= box[0] or box[3] <= box[1]:
        raise ValueError("The window has no visible area.")
    automation = com.CreateObject(UIA.CUIAutomation, interface=UIA.IUIAutomation)
    root = automation.ElementFromHandle(hwnd)
    title = root.CurrentName or "Application"
    nodes = root.FindAll(4, automation.CreateTrueCondition())
    controls, masks = [], []
    if nodes.Length > 3500:
        raise ValueError("This window is too complex to inspect safely.")
    for index in range(nodes.Length):
        node = nodes.GetElement(index)
        if node.CurrentIsOffscreen:
            continue
        r = node.CurrentBoundingRectangle
        coords = (max(r.left,box[0]), max(r.top,box[1]), min(r.right,box[2]), min(r.bottom,box[3]))
        if coords[2] <= coords[0] or coords[3] <= coords[1]:
            continue
        if node.CurrentIsPassword or node.CurrentControlType == 50004:
            masks.append(coords)
        if node.CurrentIsPassword or not node.CurrentIsControlElement:
            continue
        role = node.CurrentLocalizedControlType
        if role in ("pane", "window", "group", "text", "document"): continue
        name = node.CurrentName or "Unlabeled " + role
        if len(controls)<150: controls.append((name,role,coords))
    image = capture_pixels(hwnd,box[2]-box[0],box[3]-box[1])
    draw = ImageDraw.Draw(image)
    for l,t,r,b in masks: draw.rectangle((l-box[0],t-box[1],r-box[0],b-box[1]),fill="black")
    image.thumbnail((1400,1000))
    return title,box,controls,image
