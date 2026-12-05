<h1 align="center"><img src="docs/media/echoform-header.png" width="100%" alt="Echoform: a screen companion for keyboard and voice"></h1>

<p align="center">Explore Windows applications by ear. Ask what a message means, find a control, or hear what changed since your last capture. Screen analysis and speech recognition run on your PC.</p>

<p align="center">
  <a href="#modern-workspace"><img src="docs/media/nav-demo.png" width="20" height="20" alt=""> See the workspace</a>
  &nbsp;&nbsp;
  <a href="#run-the-windows-app"><img src="docs/media/nav-install.png" width="20" height="20" alt=""> Install on Windows</a>
  &nbsp;&nbsp;
  <a href="#keyboard-and-voice"><img src="docs/media/nav-keys.png" width="20" height="20" alt=""> Keyboard and voice</a>
  &nbsp;&nbsp;
  <a href="#how-it-works"><img src="docs/media/nav-internals.png" width="20" height="20" alt=""> How it works</a>
</p>

## Modern workspace

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/media/echoform-web-dark.png">
  <img src="docs/media/echoform-web-light.png" alt="Echoform answering Where is the Save button? The answer is labeled From Windows. The Window panel lists the controls and outlines File in the captured preview.">
</picture>

The wide layout keeps the conversation beside the captured window. In this offline demo, you can read the answer, check its source, and find the corresponding control in the preview.

<details>
<summary>See the compact Ask view</summary>

<img src="docs/media/echoform-web-narrow.png" width="450" alt="Compact Echoform workspace with Ask selected, a conversation about Save, and a Window tab for inspecting controls.">

</details>

**Open it on Windows.** Choose **View > Modern workspace** in Echoform or run `windows/Start Echoform Web.cmd`. Choose **View > Classic workspace** to switch back with the same chat open. The regular launcher starts in the classic view by default. The modern view requires Edge WebView2 and wxPython with Edge support.

**Try the local demo.** Open the repository's `desktop/ui/index.html` in a browser and append `?demo=1` to the address. Use the demo state selector to explore capture, listening, thinking, and error states. The screenshots above use this demo's sample data.

## What does Echoform mean?

**Echo** is the guidance you hear back. **Form** is the shape of an interface: its fields, buttons, messages, and their positions. Together, *Echoform* describes the idea of giving a visual interface a voice.

## Try these next

- **Compare two moments.** Capture the same window before and after submitting a form, then choose **What changed?**
- **Ask by voice.** Press **Ctrl+Shift+M**, speak after the tone, review the words, and press **Enter**. For a spoken command, press **Ctrl+Shift+Space** and say "Show controls."
- **Pick up an earlier conversation.** Press **Ctrl+H** to open saved chats. Type **summarize** for a recap of the selected conversation, or **Ctrl+N** to start a new one.

## Run the Windows app

Use 64-bit Windows and Python 3.13. From the repository root, install the Python dependencies and launch the interface:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install wxPython comtypes Pillow requests numpy sounddevice
.\.venv\Scripts\python.exe windows\companion.py
```

Window capture, native control lookup, and Windows speech output are available with the Python installation. For local AI answers and dictation, download these additional components and use the filenames below. Restart Echoform after setup.

| Component | Install location relative to the repository |
| --- | --- |
| [llama.cpp Windows CPU x64 build b12977](https://github.com/ggml-org/llama.cpp/releases/tag/b12977) | Extract the server and its companion DLLs together into `windows/runtime/` so `windows/runtime/llama-server.exe` exists. |
| [Gemma 4 E2B GGUF weights and vision projector](https://huggingface.co/ggml-org/gemma-4-E2B-it-GGUF/tree/main) | Put `gemma-4-E2B-it-Q4_0.gguf` and `mmproj-gemma-4-E2B-it-Q8_0.gguf` in `windows/models/`. |
| [whisper.cpp Windows x64 release v1.8.2](https://github.com/ggml-org/whisper.cpp/releases/tag/v1.8.2) | Extract the binary release under `windows/speech/` so the CLI is at `windows/speech/Release/whisper-cli.exe`. |
| [Multilingual Whisper models](https://huggingface.co/ggerganov/whisper.cpp/tree/main) | Place `ggml-small-q5_1.bin` and `ggml-base-q5_1.bin` in `windows/speech/`, renamed to `ggml-small.bin` and `ggml-base.bin`. |

## Keyboard and voice

| Action | Shortcut |
| --- | --- |
| Capture the foreground window | Ctrl+Alt+F8 |
| Ask, Window, or preview | Ctrl+1, Ctrl+2, or Ctrl+3 |
| Dictate a question | Ctrl+Shift+M |
| Speak one Echoform command | Ctrl+Shift+Space |
| Stop speech or cancel recording | Esc |

For voice commands, say **Help** to hear the choices. Use the recorder selectors to change language or switch between Whisper Small and Base. The Voice menu lets you select the microphone and replay your last recording.

## How it works

The Windows client reads accessible names and bounds through UI Automation. Location questions automatically outline a named control. If no named control matches, the vision model returns a center point; Echoform snaps it to an unnamed UI Automation rectangle when one fits, or zooms into a crop for a tighter visual estimate, then outlines it. For visual questions, it renders the target window, masks detected editable and password fields, and sends the image to a local Gemma process. Each question re-captures the target window first, so answers reflect the current screen; chat-only summaries skip the re-capture. Visually inferred labels and positions can be inaccurate. Protected or custom interfaces can limit capture, and sensitive text elsewhere in a window may still be visible.

Conversation text is stored in SQLite under `%LOCALAPPDATA%\Echoform\chats.sqlite3`. Each chat has its own context. Screenshots stay in memory during use.

## Other prototypes

- [macOS companion](mac/README.md) ports the same capture, accessibility, local-model, and dictation workflow to macOS with Quartz, the Accessibility API, `say`, and whisper.cpp.
- [Android companion](android/README.md) uses an accessibility service to describe the focused control. A debug APK has been built. TalkBack and on-device model performance still need a physical-device test.
- [Python icon API](app.py) accepts an image, a screen ID, and a control ID. Run `python -m pip install -r requirements.txt`, then `python app.py`. Open `http://127.0.0.1:8765/label` or run `python example.py Cart` from a second terminal.

The Windows workflow has been exercised with synthetic screens and audio. Evaluation with blind and low-vision users remains an important next step.

## The workspace across devices

Open **Ask** to ask a question and **Window** to inspect what Echoform captured. Windows and macOS share a native desktop layout with a conversation, recorder settings, control search, and a preview. On Android, type a question in Ask, switch to another app, focus a control with TalkBack, and use the Echoform shortcut. Return to Window to review the result and its source. Mobile works with one focused control at a time.
