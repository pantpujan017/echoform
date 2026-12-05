# Echoform

Echoform helps blind and low-vision users explore Windows applications by keyboard or voice. Capture the active window, ask where a control is, and hear an answer. Screen analysis and speech recognition run locally.

## A first conversation

1. Open an application and press **Ctrl+Alt+F8** to capture its window.
2. Type **Where is the search button?** or press **Ctrl+Shift+M** to dictate. Review the transcript and press **Enter**.
3. Select **Preview highlight** to see the target on the captured screen. For an unfamiliar screen, choose **Describe screen**.
4. After a form changes, capture the same window again and choose **What changed?** Choose **Explain an error** to ask about a visible validation message.
5. Type **summarize** for a recap of the current chat. **Ctrl+N** starts another conversation and **Ctrl+H** opens saved chats.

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
| Guidance, controls, or snapshot | Ctrl+1, Ctrl+2, or Ctrl+3 |
| Dictate a question | Ctrl+Shift+M |
| Speak one Echoform command | Ctrl+Shift+Space |
| Stop speech or cancel recording | Esc |

For voice commands, say **Help** to hear the choices. Use the recorder selectors to change language or switch between Whisper Small and Base. The Voice menu lets you select the microphone and replay your last recording.

## How it works

The Windows client reads accessible names and bounds through UI Automation. For visual questions, it renders the target window, masks detected editable and password fields, and sends the image to a local Gemma process. Visually inferred labels and positions can be inaccurate. Protected or custom interfaces can limit capture, and sensitive text elsewhere in a window may still be visible.

Conversation text is stored in SQLite under `%LOCALAPPDATA%\Echoform\chats.sqlite3`. Each chat has its own context. Screenshots stay in memory during use.

## Other prototypes

- [Android companion](android/README.md) uses an accessibility service to describe the focused control. A debug APK has been built. TalkBack and on-device model performance still need a physical-device test.
- [Python icon API](app.py) accepts an image, a screen ID, and a control ID. Run `python -m pip install -r requirements.txt`, then `python app.py`. Open `http://127.0.0.1:8765/label` or run `python example.py Cart` from a second terminal.

The Windows workflow has been exercised with synthetic screens and audio. Evaluation with blind and low-vision users remains an important next step.
