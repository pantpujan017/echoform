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


GEOMETRY_TYPES = {
    50000,  # button
    50002,  # check box
    50003,  # combo box
    50004,  # edit
    50005,  # hyperlink
    50006,  # image
    50007,  # list item
    50011,  # menu item
    50013,  # radio button
    50014,  # scroll bar
    50015,  # slider
    50016,  # spinner
    50019,  # tab item
    50025,  # custom
    50027,  # thumb
    50029,  # data item
    50031,  # split button
}

NAMED_CONTAINER_TYPES = {
    50026,  # group
    50033,  # pane
}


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
    controls, geometry, masks = [], [], []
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
        control_type = node.CurrentControlType
        password = node.CurrentIsPassword
        if password or control_type == 50004:
            masks.append(coords)
        role = node.CurrentLocalizedControlType or "control"
        name = node.CurrentName or ""
        named_container = control_type in NAMED_CONTAINER_TYPES and bool(name)
        if not password and (control_type in GEOMETRY_TYPES or named_container) and len(geometry) < 800:
            # Keep the real name. Unnamed controls are what let visual
            # estimates snap to icons the Accessibility tree does not label.
            geometry.append((role, name, coords))
        if password or not node.CurrentIsControlElement:
            continue
        if role in ("pane", "window", "group", "text", "document"): continue
        label = name or "Unlabeled " + role
        if len(controls)<150: controls.append((label,role,coords))
    image = capture_pixels(hwnd,box[2]-box[0],box[3]-box[1])
    draw = ImageDraw.Draw(image)
    for l,t,r,b in masks: draw.rectangle((l-box[0],t-box[1],r-box[0],b-box[1]),fill="black")
    image.thumbnail((1400,1000))
    return title,box,controls,image,geometry
