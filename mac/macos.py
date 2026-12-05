"""macOS platform helpers: paths, permissions and app activation."""

import shutil
from pathlib import Path

import AppKit
import ApplicationServices as AX
import Foundation
import Quartz
import objc

ROOT = Path(__file__).resolve().parent


def data_dir():
    folder = Path.home() / "Library" / "Application Support" / "Echoform"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def find_tool(name, *extra):
    for candidate in (*extra, ROOT / "runtime" / name):
        if Path(candidate).is_file():
            return str(candidate)
    for candidate in ROOT.glob(f"runtime/**/{name}"):
        if candidate.is_file():
            return str(candidate)
    return shutil.which(name)


def high_contrast():
    try:
        return bool(AppKit.NSWorkspace.sharedWorkspace().accessibilityDisplayShouldIncreaseContrast())
    except Exception:
        return False


def request_permissions():
    # The first launch asks once. Both can also be granted later in System Settings.
    try:
        Quartz.CGRequestScreenCaptureAccess()
    except Exception:
        pass
    try:
        options = Foundation.NSDictionary.dictionaryWithObject_forKey_(True, AX.kAXTrustedCheckOptionPrompt)
        AX.AXIsProcessTrustedWithOptions(options)
    except Exception:
        pass


def show_app():
    application = AppKit.NSApplication.sharedApplication()
    try:
        application.unhide_(True)
    except Exception:
        pass
    application.activateIgnoringOtherApps_(True)


def activate_pid(pid):
    try:
        running = AppKit.NSRunningApplication.runningApplicationWithProcessIdentifier_(pid)
        if running is not None:
            if running.isHidden():
                running.unhide()
            running.activateWithOptions_(AppKit.NSApplicationActivateIgnoringOtherApps)
    except Exception:
        pass


def keep_overlay_above(frame):
    """Make a wx overlay window paint above the active app, even when inactive."""
    try:
        view = objc.objc_object(c_void_p=frame.GetHandle())
        window = view.window()
        window.setHidesOnDeactivate_(False)
        window.setHasShadow_(False)
        window.setLevel_(getattr(AppKit, "NSScreenSaverWindowLevel", 1000))
        behavior = 0
        for name in (
            "NSWindowCollectionBehaviorCanJoinAllSpaces",
            "NSWindowCollectionBehaviorStationary",
            "NSWindowCollectionBehaviorIgnoresCycle",
            "NSWindowCollectionBehaviorFullScreenAuxiliary",
        ):
            behavior |= getattr(AppKit, name, 0)
        window.setCollectionBehavior_(behavior)
        window.setIgnoresMouseEvents_(True)
        window.orderFrontRegardless()
    except Exception:
        pass
