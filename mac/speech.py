"""Spoken output and global keyboard shortcuts."""

import subprocess
import threading

import wx


def beep():
    try:
        subprocess.Popen(["afplay", "/System/Library/Sounds/Tink.aiff"],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        wx.Bell()


class Voice:
    def __init__(self):
        self.process = None
        self.lock = threading.Lock()

    def Speak(self, text, priority=0):
        with self.lock:
            if self.process is not None and self.process.poll() is None:
                self.process.terminate()
            self.process = None
            if not text:
                return
            try:
                self.process = subprocess.Popen(["say", text],
                                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except OSError:
                pass

    def close(self):
        self.Speak("", 3)


class Hotkeys:
    def __init__(self, bindings):
        self.listener = None
        try:
            from pynput import keyboard
            self.listener = keyboard.GlobalHotKeys(bindings)
            self.listener.daemon = True
            self.listener.start()
        except Exception:
            self.listener = None

    @property
    def active(self):
        return self.listener is not None

    def stop(self):
        if self.listener is not None:
            self.listener.stop()
            self.listener = None
