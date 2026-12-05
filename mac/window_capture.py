"""Find the frontmost window, capture it and read its Accessibility controls."""

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import AppKit
import ApplicationServices as AX
import Quartz
from PIL import Image, ImageDraw


def select_window(pid):
    options = Quartz.kCGWindowListOptionOnScreenOnly | Quartz.kCGWindowListExcludeDesktopElements
    windows = Quartz.CGWindowListCopyWindowInfo(options, Quartz.kCGNullWindowID) or []
    for window in windows:  # front to back
        if window.get(Quartz.kCGWindowOwnerPID) != pid:
            continue
        if window.get(Quartz.kCGWindowLayer, 0) != 0:
            continue
        if float(window.get(Quartz.kCGWindowAlpha, 1)) <= 0:
            continue
        bounds = window.get(Quartz.kCGWindowBounds) or {}
        width, height = float(bounds.get("Width", 0)), float(bounds.get("Height", 0))
        if width < 80 or height < 40:
            continue
        left, top = int(bounds.get("X", 0)), int(bounds.get("Y", 0))
        number = window.get(Quartz.kCGWindowNumber)
        if number is None:
            continue
        return {
            "pid": pid,
            "id": int(number),
            "box": (left, top, left + int(width), top + int(height)),
            "title": window.get(Quartz.kCGWindowName) or window.get(Quartz.kCGWindowOwnerName) or "Application",
        }
    return None


def front_window():
    application = AppKit.NSWorkspace.sharedWorkspace().frontmostApplication()
    if application is None:
        return None
    pid = application.processIdentifier()
    if not pid or pid == os.getpid():
        return None
    return select_window(pid)


def window_bounds(window_id):
    windows = Quartz.CGWindowListCopyWindowInfo(Quartz.kCGWindowListOptionAll, Quartz.kCGNullWindowID) or []
    for window in windows:
        number = window.get(Quartz.kCGWindowNumber)
        if number is None or int(number) != window_id:
            continue
        bounds = window.get(Quartz.kCGWindowBounds) or {}
        left, top = int(bounds.get("X", 0)), int(bounds.get("Y", 0))
        return (left, top, left + int(bounds.get("Width", 0)), top + int(bounds.get("Height", 0)))
    return None


def capture_pixels(window):
    # screencapture renders the window itself, even when another window covers it.
    with tempfile.TemporaryDirectory(prefix="echoform-window-") as folder:
        path = Path(folder) / "window.png"
        tool = shutil.which("screencapture") or "/usr/sbin/screencapture"
        result = subprocess.run([tool, "-x", "-o", "-l", str(window["id"]), str(path)],
                                capture_output=True, text=True)
        if result.returncode or not path.is_file():
            if not Quartz.CGPreflightScreenCaptureAccess():
                raise RuntimeError("Allow Screen Recording for your terminal or Python in System Settings, then restart Echoform.")
            raise RuntimeError("This window did not provide an image.")
        with Image.open(path) as shot:
            return shot.convert("RGB")


def ax_value(element, attribute):
    try:
        error, value = AX.AXUIElementCopyAttributeValue(element, attribute, None)
    except Exception:
        return None
    return value if error == 0 else None


def ax_rect(element):
    position = ax_value(element, AX.kAXPositionAttribute)
    size = ax_value(element, AX.kAXSizeAttribute)
    if position is None or size is None:
        return None
    ok, point = AX.AXValueGetValue(position, AX.kAXValueCGPointType, None)
    if not ok:
        return None
    ok, area = AX.AXValueGetValue(size, AX.kAXValueCGSizeType, None)
    if not ok:
        return None
    return (int(point.x), int(point.y), int(point.x + area.width), int(point.y + area.height))


SKIP_ROLES = {
    "AXGroup", "AXWindow", "AXScrollArea", "AXSplitGroup", "AXLayoutArea",
    "AXLayoutItem", "AXUnknown", "AXMenuBar", "AXMenuBarItem", "AXMenu",
    "AXMenuItem", "AXToolbar", "AXStaticText", "AXImage", "AXWebArea",
    "AXHeading", "AXOpaqueProviderGroup", "AXList", "AXColumn", "AXSplitter",
}
ROLE_NAMES = {
    "AXButton": "button", "AXCheckBox": "check box", "AXRadioButton": "radio button",
    "AXPopUpButton": "pop up button", "AXMenuButton": "menu button",
    "AXTextField": "text field", "AXTextArea": "text area", "AXSearchField": "search field",
    "AXComboBox": "combo box", "AXSlider": "slider", "AXLink": "link", "AXTab": "tab",
    "AXTable": "table", "AXRow": "row", "AXCell": "cell", "AXOutline": "outline",
    "AXDisclosureTriangle": "disclosure triangle", "AXColorWell": "color well",
}
GEOMETRY_ROLES = {
    "AXButton", "AXCheckBox", "AXRadioButton", "AXPopUpButton", "AXMenuButton",
    "AXTextField", "AXTextArea", "AXSearchField", "AXComboBox", "AXSlider",
    "AXLink", "AXTab", "AXDisclosureTriangle", "AXColorWell", "AXImage",
}


def inspect_window(window):
    if not AX.AXIsProcessTrusted():
        raise RuntimeError("Allow Accessibility for your terminal or Python in System Settings, then restart Echoform.")
    application = AX.AXUIElementCreateApplication(window["pid"])
    try:
        AX.AXUIElementSetMessagingTimeout(application, 2.0)
    except Exception:
        pass
    window_element = ax_value(application, AX.kAXFocusedWindowAttribute)
    if window_element is None:
        candidates = ax_value(application, AX.kAXWindowsAttribute) or []
        window_element = candidates[0] if candidates else application
    title = str(ax_value(window_element, AX.kAXTitleAttribute) or window["title"])
    controls, masks, geometry = [], [], []
    seen, seen_geometry, visited = set(), set(), 0
    left, top, right, bottom = window["box"]

    def walk(node, depth=0):
        nonlocal visited
        if visited >= 4000 or depth > 30 or (len(controls) >= 150 and len(geometry) >= 600):
            return
        visited += 1
        role = ax_value(node, AX.kAXRoleAttribute)
        subrole = ax_value(node, AX.kAXSubroleAttribute)
        rect = ax_rect(node)
        if rect is not None:
            clipped = (max(rect[0], left), max(rect[1], top), min(rect[2], right), min(rect[3], bottom))
            visible = clipped[2] > clipped[0] and clipped[3] > clipped[1]
            if visible and (subrole == "AXSecureTextField" or role == "AXSecureTextField"):
                masks.append(clipped)
            name = None
            if visible and role and (role in GEOMETRY_ROLES or role not in SKIP_ROLES):
                name = (ax_value(node, AX.kAXTitleAttribute)
                        or ax_value(node, AX.kAXDescriptionAttribute)
                        or ax_value(node, AX.kAXPlaceholderValueAttribute))
            if visible and role in GEOMETRY_ROLES and len(geometry) < 600:
                key = (role, clipped)
                if key not in seen_geometry:
                    seen_geometry.add(key)
                    geometry.append((str(role), str(name or ""), clipped))
            if visible and role and role not in SKIP_ROLES:
                if name and len(str(name)) <= 200:
                    key = (str(name), role, clipped)
                    if key not in seen:
                        seen.add(key)
                        controls.append((str(name), ROLE_NAMES.get(role) or str(role)[2:].lower(), clipped))
        if len(controls) < 150 or len(geometry) < 600:
            for child in ax_value(node, AX.kAXChildrenAttribute) or []:
                walk(child, depth + 1)

    walk(window_element)
    image = capture_pixels(window)
    draw = ImageDraw.Draw(image)
    scale_x = image.width / max(1, right - left)
    scale_y = image.height / max(1, bottom - top)
    for l, t, r, b in masks:
        draw.rectangle(((l - left) * scale_x, (t - top) * scale_y,
                        (r - left) * scale_x, (b - top) * scale_y), fill="black")
    image.thumbnail((1400, 1000))
    return title, window["box"], controls, image, geometry
