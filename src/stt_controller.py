import json
import queue
import threading

import numpy as np
import sounddevice as sd
from gpiozero import Button
from vosk import KaldiRecognizer, Model

SAMPLE_RATE = 16000
GPIO_PIN = 17
MODEL_PATH = "src/models/vosk-model-no"

_model: Model | None = None
_button: Button | None = None
_result_queue: queue.Queue[str] = queue.Queue()
_recording = False


def init_stt(model_path: str = MODEL_PATH) -> None:
    global _model, _button
    _model = Model(model_path)
    _button = Button(GPIO_PIN)
    _button.when_pressed = _start_recording
    _button.when_released = _stop_recording


def _start_recording() -> None:
    global _recording
    _recording = True
    threading.Thread(target=_record_and_process, daemon=True).start()


def _stop_recording() -> None:
    global _recording
    _recording = False


def _record_and_process() -> None:
    frames: list[bytes] = []
    with sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="int16") as stream:
        while _recording:
            data, _ = stream.read(1024)
            frames.append(bytes(data))

    if not frames:
        return

    rec = KaldiRecognizer(_model, SAMPLE_RATE)
    rec.AcceptWaveform(b"".join(frames))
    result = json.loads(rec.FinalResult())
    tekst = result.get("text", "").strip()
    if tekst:
        _result_queue.put(tekst)


def get_command() -> str | None:
    try:
        return _result_queue.get_nowait()
    except queue.Empty:
        return None
