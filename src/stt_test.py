import time
import stt_controller

stt_controller.init_stt()

print("Hold GPIO 17-knappen, si noe på norsk, slipp knappen.")
print("Trykk Ctrl+C for å avslutte.\n")

try:
    while True:
        kommando = stt_controller.get_command()
        if kommando:
            print(f"Hørte: '{kommando}'")
        time.sleep(0.1)
except KeyboardInterrupt:
    print("\nAvslutter.")
