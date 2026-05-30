import numpy as np
import sounddevice as sd
from faster_whisper import WhisperModel

SAMPLE_RATE = 16000
OPPTAK_SEK = 3

print("Laster modell...")
model = WhisperModel("tiny", device="cpu")
print(f"Klar. Tar opp {OPPTAK_SEK} sek om gangen. Trykk Ctrl+C for å stoppe.\n")

try:
    while True:
        print("Lytter...")
        audio = sd.rec(int(OPPTAK_SEK * SAMPLE_RATE), samplerate=SAMPLE_RATE, channels=1, dtype="float32")
        sd.wait()
        audio = audio.flatten()

        segments, _ = model.transcribe(audio, language="no", beam_size=1)
        tekst = " ".join(s.text.strip() for s in segments).strip()

        if tekst:
            print(f"Hørte: '{tekst}'\n")
        else:
            print("(ingenting)\n")

except KeyboardInterrupt:
    print("\nAvslutter.")
