"""Explicit, narrowly scoped integrations for a personal desktop."""
import json
import os
import re
import subprocess
import sys
import threading
import urllib.request
from pathlib import Path


def repository(slug):
    if not isinstance(slug, str) or not re.fullmatch(r"[A-Za-z0-9-]{1,39}/[\w.-]{1,100}", slug, re.ASCII) or slug.split("/")[1] in (".",".."):
        raise ValueError("Enter a public repository as owner/name")
    url = "https://api.github.com/repos/" + slug
    request = urllib.request.Request(url, headers={"User-Agent":"NEXORA-local","Accept":"application/vnd.github+json"})
    with urllib.request.urlopen(request, timeout=15) as response:
        data = json.load(response)
    return {key: data.get(key) for key in ("full_name","description","html_url","default_branch","language","open_issues_count","pushed_at")}


def open_workspace(path):
    if sys.platform == "win32":
        os.startfile(str(path))
    else:
        command = "open" if sys.platform == "darwin" else "xdg-open"
        subprocess.run([command, str(path)], check=True, timeout=12)


_model = None
_voice_lock = threading.Lock()


def transcribe(raw, grammar=None):
    global _model
    directory = os.environ.get("NEXORA_VOSK_MODEL") or Path(__file__).resolve().parents[1] / "models" / "vosk-model-small-en-us-0.15"
    if not directory or not Path(directory).is_dir():
        raise ValueError("Run setup_voice.py once, then try Talk again")
    if not raw or len(raw) > 1_920_000 or len(raw) % 2:
        raise ValueError("Record up to 60 seconds of 16 kHz mono PCM")
    from vosk import Model, KaldiRecognizer
    with _voice_lock:
        if _model is None:
            _model = Model(str(directory))
        recognizer = (KaldiRecognizer(_model, 16000, json.dumps(grammar)) if grammar
                      else KaldiRecognizer(_model, 16000))
        parts = []
        for start in range(0, len(raw), 8000):
            if recognizer.AcceptWaveform(raw[start:start+8000]):
                parts.append(json.loads(recognizer.Result()).get("text",""))
        parts.append(json.loads(recognizer.FinalResult()).get("text",""))
    return " ".join(filter(None, parts))


def open_calculator():
    import shutil
    if sys.platform == "darwin":
        command = ["open", "-a", "Calculator"]
    elif sys.platform == "win32":
        command = [str(Path(os.environ["SystemRoot"]) / "System32" / "calc.exe")]
    else:
        program = next((path for name in ("gnome-calculator", "kcalc", "xcalc")
                        if (path := shutil.which(name))), None)
        if not program:
            raise ValueError("Install a supported desktop calculator first")
        command = [program]
    subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


_whisper = None


def transcribe_multilingual(raw, language=None):
    """Transcribe local mono PCM without translating. Fetch weights once if missing."""
    global _whisper
    if not raw or len(raw) > 1_920_000 or len(raw) % 2:
        raise ValueError("Record up to 60 seconds of 16 kHz mono PCM")
    try:
        import numpy
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise ValueError("Rerun Launch_NEXORA.bat to install multilingual voice support.") from exc
    audio = numpy.frombuffer(raw, dtype="<i2").astype("float32") / 32768
    with _voice_lock:
        if _whisper is None:
            cache = Path(__file__).resolve().parents[1] / "models" / "whisper"
            source = os.environ.get("NEXORA_WHISPER_MODEL", "small")
            try:
                _whisper = WhisperModel(source, device="cpu", compute_type="int8", download_root=str(cache))
            except Exception as exc:
                raise ValueError("Could not load multilingual speech. Connect for the first model download, "
                                 "set NEXORA_WHISPER_MODEL to a local faster-whisper model directory, "
                                 "or choose English (Vosk) in Voice options.") from exc
        if language is None:
            _, _, probabilities = _whisper.detect_language(audio=audio)
            language = max(((lang, score) for lang, score in probabilities if lang in ("hi","en")),
                           key=lambda item: item[1])[0]
        segments, _ = _whisper.transcribe(
            audio,
            language=language,
            task="transcribe",
            beam_size=5,
            vad_filter=True,
            condition_on_previous_text=False,
            initial_prompt="NEXORA, Hindi and English code switching, Hinglish, electronics, VLSI, GATE, datasheet, H2S, RS-485, Modbus, BMS, FIFO, sensor, voltage, Ollama, Qwen",
        )
        return " ".join(s.text.strip() for s in segments if s.text.strip())
