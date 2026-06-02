"""Norsk tekst-til-tale via Piper. Kjøres i en dedikert bakgrunnstråd."""

import io
import wave
import queue
import subprocess
import threading
import time
from pathlib import Path

from piper import PiperVoice

MODEL_PATH = Path(__file__).parent / "models" / "no_NO-talesyntese-medium.onnx"
COOLDOWN_SEC = 5
DEBOUNCE_FRAMES = 5

_voice: PiperVoice | None = None
_tts_queue: queue.Queue[str] = queue.Queue(maxsize=1)
_sist_sagt: tuple | None = None
_sist_sagt_tid: float = 0.0
_debounce: dict[tuple, int] = {}

_SONE_TEKST = {
    "venstre": "til venstre",
    "midt":    "i midten",
    "hoyre":   "til høyre",
}


def init_piper(model_path: Path | str = MODEL_PATH) -> None:
    """@brief Last inn Piper-modellen og start TTS-arbeidstråden."""
    global _voice
    _voice = PiperVoice.load(str(model_path))
    threading.Thread(target=_tts_worker, daemon=True).start()


def _tts_worker() -> None:
    """@brief Arbeidstråd som syntetiserer og spiller av tekst fra køen."""
    while True:
        tekst = _tts_queue.get()
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            _voice.synthesize_wav(tekst, wf)
        buf.seek(0)
        subprocess.run(["pw-play", "-"], input=buf.read())


def trigger_tts(frukt: str, sone: str) -> None:
    """@brief Utløs TTS for en detektert frukt etter debounce og cooldown.

    Krever DEBOUNCE_FRAMES sammenhengende deteksjoner av samme (frukt, sone)
    og at COOLDOWN_SEC har gått siden forrige gang samme kombinasjon ble sagt.
    """
    global _sist_sagt, _sist_sagt_tid

    key = (frukt, sone)
    _debounce[key] = _debounce.get(key, 0) + 1

    if _debounce[key] < DEBOUNCE_FRAMES:
        return

    now = time.time()
    if key == _sist_sagt and now - _sist_sagt_tid < COOLDOWN_SEC:
        return

    tekst = f"{frukt} {_SONE_TEKST.get(sone, sone)}"

    try:
        _tts_queue.put_nowait(tekst)
        _sist_sagt = key
        _sist_sagt_tid = now
    except queue.Full:
        pass


def speak(tekst: str) -> None:
    """@brief Spill av tekst direkte, uten debounce eller cooldown.

    Brukes for Claude API-svar der vi alltid vil høre svaret.
    """
    try:
        _tts_queue.put_nowait(tekst)
    except queue.Full:
        pass


def reset_debounce(aktive_keys: set[tuple]) -> None:
    """@brief Fjern debounce-teller for (frukt, sone)-par som ikke lenger er synlige."""
    for key in list(_debounce):
        if key not in aktive_keys:
            del _debounce[key]
