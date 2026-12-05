import base64
import io
import json
from pathlib import Path
import subprocess
import sys
import wave
import winsound

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "packages"))
import numpy as np
import sounddevice as sd


def record(device):
    rate = int(sd.query_devices(device, "input")["default_samplerate"])
    block = rate // 10
    chunks = []
    active = quiet = 0
    with sd.InputStream(device=device, channels=1, samplerate=rate, dtype="float32") as mic:
        from sounds import play
        play("start",len(sys.argv)<6 or sys.argv[5]=="1")
        mic.read(block * 2)
        for i in range(200):
            samples, overflow = mic.read(block)
            samples = samples[:, 0].copy()
            chunks.append(samples)
            if np.sqrt(np.mean(samples*samples)) > 0.003:
                active += 1
                quiet = 0
            else:
                quiet += 1
            if (active >= 2 and quiet >= 18) or (i >= 79 and not active):
                break
    signal = np.concatenate(chunks)
    resampled = np.interp(np.arange(0,len(signal),rate/16000),np.arange(len(signal)),signal)
    audio = io.BytesIO()
    with wave.open(audio,"wb") as wav:
        wav.setparams((1,2,16000,0,"NONE","not compressed"))
        wav.writeframes((np.clip(resampled,-1,1)*32767).astype("<i2").tobytes())
    return audio.getvalue(), active >= 2


def recognize(audio,language,model='small',translate=False):
    if model not in ('small','base'): raise ValueError('Unknown speech model.')
    command = [str(ROOT/"speech/Release/whisper-cli.exe"),"-m",str(ROOT/"speech"/f"ggml-{model}.bin"),
               "-l",language,"-nt","-np","-otxt","-of","-","-f","-"]
    if translate: command.append("-tr")
    import tempfile
    with tempfile.TemporaryDirectory(prefix="echoform-dictation-") as folder:
        output=Path(folder)/"question"
        command[command.index("-of")+1]=str(output)
        response=subprocess.run(command,input=audio,capture_output=True,timeout=90,
                                creationflags=subprocess.CREATE_NO_WINDOW)
        transcript=output.with_suffix(".txt")
        if response.returncode or not transcript.exists():
            raise RuntimeError("The local speech model could not process this recording.")
        return transcript.read_text(encoding="utf-8-sig").strip()



if __name__=="__main__":
    result = {}
    try:
        audio,heard = record(None if sys.argv[2]=="default" else int(sys.argv[2]))
        result["audio"] = base64.b64encode(audio).decode()
        if not heard:
            raise ValueError("The microphone signal was too quiet. Replay the recording or choose a microphone in the Voice menu.")
        result["text"] = recognize(audio,sys.argv[1],sys.argv[3],sys.argv[4]=="command" and sys.argv[1]!="en")
    except sd.PortAudioError:
        result["error"]="Cannot open this microphone. Choose a microphone in the Voice menu and check Windows microphone access."
    except Exception as error:
        result["error"]=str(error)
    print(json.dumps(result))
