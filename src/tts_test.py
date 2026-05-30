import time
import tts_controller

tts_controller.init_piper()

testmeldinger = [
    ("eple",      "venstre"),
    ("appelsin",  "midt"),
    ("banan",     "hoyre"),
]

for frukt, sone in testmeldinger:
    print(f"Sier: '{frukt} til {sone}'")
    # simuler 5 frames for å passere debounce
    for _ in range(5):
        tts_controller.trigger_tts(frukt, sone)
    time.sleep(3)

print("Test ferdig.")
