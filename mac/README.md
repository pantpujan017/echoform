# Echoform on macOS

A native macOS companion built from the Windows client. It captures the frontmost
window, reads its controls through the macOS Accessibility API, and asks a local
Gemma model about the screenshot. Speech runs locally with whisper.cpp, and
guidance is spoken with the built-in `say` command.

The [Windows app](../README.md) in `windows/` remains the upstream client and now shares the automatic highlight behavior.

## Setup

Use Python 3.11 or newer from [python.org](https://www.python.org/downloads/macos/)
or Homebrew. From the repository root:

```bash
python3 -m venv mac/.venv
mac/.venv/bin/python -m pip install -r mac/requirements.txt
```

Then add the local components:

| Component | Where it goes |
| --- | --- |
| [llama.cpp macOS arm64 build b12977](https://github.com/ggml-org/llama.cpp/releases/tag/b12977) (`llama-b12977-bin-macos-arm64.tar.gz`) | Extract it and move its contents into `mac/runtime/` so `mac/runtime/llama-server` exists. On an Intel Mac use the `macos-x64` archive. `brew install llama.cpp` also works. |
| [Gemma 4 E2B GGUF weights and vision projector](https://huggingface.co/ggml-org/gemma-4-E2B-it-GGUF/tree/main) | `mac/models/gemma-4-E2B-it-Q4_0.gguf` and `mac/models/mmproj-gemma-4-E2B-it-Q8_0.gguf`. The app also reuses files from `windows/models/`. |
| [whisper.cpp](https://github.com/ggml-org/whisper.cpp) | Already installed at `mac/speech/whisper-cli` (static arm64 build, whisper.cpp 1.9.6). To rebuild, clone the project, build the `whisper-cli` target, and copy `build/bin/whisper-cli` here. `brew install whisper.cpp` also works. |
| [Multilingual Whisper models](https://huggingface.co/ggerganov/whisper.cpp/tree/main) | `mac/speech/ggml-small.bin` and `mac/speech/ggml-base.bin`. The quantized `ggml-small-q5_1.bin` and `ggml-base-q5_1.bin` names also work. Reusing `windows/speech/` via symlinks is fine. |

Models are shared formats: the same GGUF and ggml files work on both platforms.

A quick way to place the pinned macOS server:

```bash
mkdir -p mac/runtime
tar -xzf ~/Downloads/llama-b12977-bin-macos-arm64.tar.gz -C mac/runtime --strip-components=1
mac/runtime/llama-server --version
```

If macOS blocks the downloaded binary, clear its quarantine flag:

```bash
xattr -dr com.apple.quarantine mac/runtime
```

## Permissions

macOS attributes these to the app that launches Python, usually Terminal or iTerm.
Open **System Settings → Privacy & Security** and enable:

- **Screen Recording** — capture the window image
- **Accessibility** — list controls and listen for global shortcuts
- **Input Monitoring** — allow keyboard listening if the global shortcuts do not fire
- **Microphone** — dictation

Echoform asks for Screen Recording and Accessibility on first launch, and macOS
asks for Microphone the first time you dictate. After changing a permission,
quit and reopen Echoform.

## Run

```bash
mac/.venv/bin/python mac/companion.py
```

Or double-click `mac/Start Echoform.command`.

| Action | Shortcut |
| --- | --- |
| Capture the frontmost window | Cmd+Option+F8 |
| Guidance, controls, or snapshot | Cmd+1, Cmd+2, or Cmd+3 |
| Dictate a question | Cmd+Shift+M |
| Speak one Echoform command | Cmd+Shift+Space |
| Stop speech or cancel recording | Esc |

Function keys may require holding **fn**. The **Capture window** button always
works and gives you five seconds to switch apps. Each question re-captures the
target window first, so the answer reflects the screen as it is when you ask.
Chat-only summaries skip the re-capture.

Ask a question that names a control — for example **“where is the search button?”**
or **“highlight the bold button”** — and Echoform selects the matching control,
brings the captured app forward, and draws an orange overlay around it for a
few seconds. The same works by voice: say **“highlight the bold button”** or
**“where is the search field?”**. Use **Show in original window** to repeat the
overlay for the currently selected control.

## Code layout

The macOS app mirrors the Windows split so both are easy to navigate:

| File | Responsibility |
| --- | --- |
| `companion.py` | Small launcher: permissions, single instance, main loop. |
| `main_window.py` | `Panel` state, startup, status, and shutdown. |
| `workspace_view.py` | Builds the wxPython controls, menus, and layout. |
| `conversation.py` | Chat list, history, and question handling. |
| `screen_actions.py` | Capture, control search, preview, and highlight overlay. |
| `voice_actions.py` | Dictation, speech playback, and voice commands. |
| `window_capture.py` | `CGWindowList`, `screencapture`, and the Accessibility tree. |
| `macos.py` | Paths, permissions, app activation, and tool lookup. |
| `vision.py` | Starts `llama-server` and talks to its local API. |
| `speech.py` | `say` wrapper, beep, and global hotkeys. |
| `speech_input.py` | Microphone recording and `whisper-cli` transcription. |
| `chats.py` | SQLite chat storage and conversation context. |

## How it works

- `CGWindowListCopyWindowInfo` finds the frontmost app and its window bounds.
- `screencapture -l <window id>` renders that window without its shadow, even
  when another window covers it.
- The Accessibility API (`AXUIElement`) supplies control names, roles, and
  rectangles. Password fields are painted black before the image is sent.
- `llama-server` answers locally; `whisper-cli` handles dictation.
- Chats live in `~/Library/Application Support/Echoform/chats.sqlite3`.
  Screenshots stay in memory.

Some apps do not expose names for every control (games, canvas-based apps, some
Electron apps). Echoform still tries to make them usable:

- Named Accessibility controls fill the Controls list with exact rectangles.
- If a location question has no matching named control, the vision model returns
  a center point. Echoform first tries to snap that point to a nearby unnamed
  Accessibility control for an exact rectangle; if none exists, it zooms into the
  area and asks for a tight box. That result is added as a visual estimate and
  highlighted.
- **Describe screen** adds visual estimates for up to three visible controls.

Visual estimates are approximate; named Accessibility controls are exact. If a
window is on another Space or minimized, bring it forward before capturing.
