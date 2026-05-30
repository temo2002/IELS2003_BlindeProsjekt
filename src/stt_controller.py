import queue
import threading

import numpy as np
import sounddevice as sd
from faster_whisper import WhisperModel
from gpiozero import Button

SAMPLE_RATE = 16000
GPIO_PIN = 17
WHISPER_MODEL = "tiny"

_model: WhisperModel | None = None
_button: Button | None = None
_result_queue: queue.Queue[str] = queue.Queue()
_recording = False


def init_stt(model_size: str = WHISPER_MODEL) -> None:
    global _model, _button
    print("Laster STT-modell...")
    _model = WhisperModel(model_size, device="cpu")
    _button = Button(GPIO_PIN)
    _button.when_pressed = _start_recording
    _button.when_released = _stop_recording
    print("STT klar. Hold GPIO 17-knappen for å snakke.")


def _start_recording() -> None:
    global _recording
    _recording = True
    threading.Thread(target=_record_and_process, daemon=True).start()


def _stop_recording() -> None:
    global _recording
    _recording = False


def _record_and_process() -> None:
    frames: list[np.ndarray] = []
    with sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="float32") as stream:
        while _recording:
            data, _ = stream.read(1024)
            frames.append(data.copy())

    if not frames:
        return

    audio = np.concatenate(frames, axis=0).flatten()
    segments, _ = _model.transcribe(audio, language="no", beam_size=1)
    tekst = " ".join(s.text.strip() for s in segments).strip()

    if tekst:
        print(f"[STT] Transkriberte: '{tekst}'")
        _result_queue.put(tekst)


def get_command() -> str | None:
    try:
        return _result_queue.get_nowait()
    except queue.Empty:
        return None
