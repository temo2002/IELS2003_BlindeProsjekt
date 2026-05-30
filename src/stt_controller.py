import queue
import threading
import time

import numpy as np
import sounddevice as sd
from faster_whisper import WhisperModel
from gpiozero import Button

SAMPLE_RATE = 16000
GPIO_PIN = 17
WHISPER_MODEL = "base"
MAX_RECORD_SEC = 10

_model: WhisperModel | None = None
_button: Button | None = None
_result_queue: queue.Queue[str] = queue.Queue()
_recording = False
_processing = False
_start_time: float = 0.0
_rec_array: np.ndarray | None = None


def init_stt(model_size: str = WHISPER_MODEL) -> None:
    global _model, _button
    print("Laster STT-modell...")
    _model = WhisperModel(model_size, device="cpu", compute_type="int8")
    _button = Button(GPIO_PIN, bounce_time=0.05)
    _button.when_pressed = _start_recording
    _button.when_released = _stop_and_process
    print("STT klar. Hold GPIO 17-knappen for å snakke.")


def is_active() -> bool:
    return _recording or _processing


def is_recording() -> bool:
    return _recording


def _start_recording() -> None:
    global _recording, _start_time, _rec_array
    if _recording or _processing:
        return
    _recording = True
    _start_time = time.time()
    _rec_array = sd.rec(
        int(MAX_RECORD_SEC * SAMPLE_RATE),
        samplerate=SAMPLE_RATE,
        channels=1,
        dtype="float32",
    )


def _stop_and_process() -> None:
    global _recording
    if not _recording:
        return
    elapsed = time.time() - _start_time
    _recording = False
    sd.stop()

    frames = min(int(elapsed * SAMPLE_RATE), len(_rec_array))
    audio = _rec_array[:frames].flatten().copy()
    threading.Thread(target=_process, args=(audio,), daemon=True).start()


def _process(audio: np.ndarray) -> None:
    global _processing
    _processing = True
    try:
        if len(audio) < SAMPLE_RATE * 0.3:
            return
        segments, _ = _model.transcribe(audio, language="no", beam_size=1)
        tekst = " ".join(s.text.strip() for s in segments).strip()
        if tekst:
            print(f"[STT] Transkriberte: '{tekst}'")
            _result_queue.put(tekst)
    finally:
        _processing = False


def get_command() -> str | None:
    try:
        return _result_queue.get_nowait()
    except queue.Empty:
        return None
