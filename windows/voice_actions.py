"""Recorder preferences, playback, dictation and spoken commands."""

import base64
import json
import subprocess
import sys
import threading
from pathlib import Path

import wx

ROOT = Path(__file__).resolve().parent


class VoiceActions:
    def choose_language(self,event):
        self.open_page(0)
        self.language_choice.SetFocus()

    def recorder_settings(self,event):
        self.speech_language=self.languages[self.language_choice.GetStringSelection()]
        self.speech_model=["small","base"][self.model_choice.GetSelection()]
        self.config.Write("speechLanguage",self.speech_language)
        self.config.Write("speechModel",self.speech_model)
        self.config.Flush()

    def run_command(self,text):
        import re
        command=" ".join(re.findall(r"[a-z]+",text.casefold()))
        self.refresh_actions()
        if command in ("help","show help","command help"):
            self.tell("Say new chat, chat history, summarize chat, explain error, what changed, show snapshot, capture window, show guidance, show controls, next control, previous control, preview highlight, highlight a control, describe screen, dictate question, ask question, or read again.")
        elif command=="new chat":self.new_chat(None)
        elif command=="chat history":self.focus_chats(None)
        elif command=="summarize chat":
            self.question.SetValue("Summarize this chat")
            self.ask(None)
        elif command=="explain error":self.ask(None,task="error")
        elif command=="what changed":self.ask(None,task="changes")
        elif command=="show snapshot":self.open_page(2)
        elif command=="capture window":self.delayed_capture(None)
        elif command in ("show guidance","show controls"):self.open_page(int(command=="show controls"))
        elif command=="read again":self.voice.Speak(self.last_guidance or self.output.GetValue(),3)
        elif command=="dictate question":self.dictate(None)
        elif command=="describe screen":self.ask(None,scan=True)
        elif command=="ask question" and self.question.GetValue().strip():self.ask(None)
        elif command=="preview highlight":self.preview_target(None)
        elif command.startswith(("find ","where ","locate ","highlight ")):
            self.question.SetValue(text)
            self.ask(None)
        elif command in ("next control","previous control") and self.controls.GetCount():
            index=max(0,min(self.controls.GetCount()-1,self.controls.GetSelection()+(1 if command=="next control" else -1)))
            self.controls.SetSelection(index)
            self.open_page(1)
            self.tell(self.controls.GetString(index)+". "+self.location(self.snapshot[2][index][2]))
        else:self.tell("Command unavailable: "+text+". Say Help for commands.")

    def choose_microphone(self,event):
        import sounddevice as sd
        devices=[("default","Windows default input")]
        try:
            for i,d in enumerate(sd.query_devices()):
                if d["max_input_channels"]:
                    api=sd.query_hostapis(d["hostapi"])["name"]
                    devices.append((str(i),d["name"]+" ("+api+")"))
        except sd.PortAudioError:pass
        with wx.SingleChoiceDialog(self,"Select your input device.","Choose microphone",[name for _,name in devices]) as dialog:
            dialog.SetSelection(next((i for i,(key,_) in enumerate(devices) if key==self.microphone),0))
            if dialog.ShowModal()==wx.ID_OK:self.microphone=devices[dialog.GetSelection()][0]

    def stop_playback(self):
        if self.playback and self.playback.poll() is None:self.playback.terminate()
        self.playback=None

    def play_recording(self,event):
        if self.listener:return
        if not self.last_recording:
            self.tell("Dictate a question first to hear the recording.")
            return
        self.stop_playback()
        self.voice.Speak("",3)
        player=subprocess.Popen([sys.executable,"-c","import sys,winsound;winsound.PlaySound(sys.stdin.buffer.read(),winsound.SND_MEMORY)"],
                                stdin=subprocess.PIPE,creationflags=subprocess.CREATE_NO_WINDOW)
        self.playback=player
        threading.Thread(target=player.communicate,args=(self.last_recording,),daemon=True).start()

    def cancel_listener(self):
        proc=self.listener
        self.listener=None
        if proc and proc.poll() is None:
            proc.terminate()

    def stop_audio(self,event):
        self.stop_playback()
        listening=self.listener is not None
        self.cancel_listener()
        self.voice.Speak("",3)
        if listening:
            self.SetStatusText("Dictation canceled.")
            self.refresh_actions()
            self.question.SetFocus()

    def dictate(self,event,command=False):
        if self.listener:
            self.stop_audio(event)
            return
        if self.running:return
        self.command_mode=command
        if not command:self.tabs.SetSelection(0)
        self.voice.Speak("",3)
        try:
            self.stop_playback()
            self.last_recording=None
            proc=subprocess.Popen([sys.executable,str(ROOT/"speech_input.py"),self.speech_language,self.microphone,self.speech_model,"command" if command else "question"],
                stdout=subprocess.PIPE,stderr=subprocess.PIPE,encoding="utf-8",errors="replace",
                creationflags=subprocess.CREATE_NO_WINDOW)
        except OSError:
            self.tell("Local dictation could not start.")
            return
        self.listener=proc
        self.refresh_actions()
        self.SetStatusText("Say a command after the tone." if command else "Speak after the tone. Escape cancels.")
        def receive():
            try:
                output,_=proc.communicate(timeout=125)
                result=json.loads(output)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.communicate()
                result={"error":"Dictation timed out. Try a shorter question."}
            except (ValueError,OSError):
                result={"error":"Local dictation could not finish."}
            wx.CallAfter(self.finish_dictation,proc,result)
        threading.Thread(target=receive,daemon=True).start()

    def finish_dictation(self,proc,result):
        if not self or self.listener is not proc:return
        self.listener=None
        import winsound
        try:winsound.Beep(540,100)
        except RuntimeError:pass
        self.question.SetFocus()
        self.last_recording=base64.b64decode(result["audio"]) if result.get("audio") else None
        text=result.get("text","").strip()
        if text and self.command_mode:
            self.run_command(text)
        elif text:
            self.question.SetValue(text)
            self.question.SetInsertionPointEnd()
            self.tell("Heard: "+text+". Press Enter to ask, or edit the question.")
        else:
            self.tell(result.get("error","No speech recognized."))

    def toggle_audio(self,event):
        if not self.audio.GetValue(): self.voice.Speak("",3)
