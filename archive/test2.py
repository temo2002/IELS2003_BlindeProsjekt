import cv2
import time
import socket
import numpy as np
import subprocess
from gpiozero import Button
from ultralytics import YOLO
import google.generativeai as genai
from PIL import Image

# ==========================================
# KONFIGURASJON
# ==========================================
UDP_IP = "192.168.1.234"
UDP_PORT = 9966

# Gemini API (Sett inn din nøkkel her)
genai.configure(api_key="DIN_GEMINI_API_NØKKEL_HER")
gemini_model = genai.GenerativeModel('gemini-1.5-flash')

# Oppsett av UDP Socket
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

# GPIO Knapper
# Bouncetime forhindrer at maskinen registrerer ett trykk som flere
btn_mode = Button(17, bounce_time=0.3)
btn_gemini = Button(18, bounce_time=0.3)

# Tilstandsmaskin & Globale variabler
current_mode = "FRUIT"
trigger_gemini = False
current_motor_states = [0] * 7  # Holder styr på hvilke motorer som er PÅ akkurat nå
last_speech_time = 0

# Frukt-oversettelser (COCO dataset IDer)
FRUIT_CLASSES = {
    46: "banan",
    47: "eple",
    49: "appelsin"
}
TRAFFIC_LIGHT_CLASS = 9

# ==========================================
# HJELPEFUNKSJONER
# ==========================================

def speak(text, force=False):
    """Spiller av tekst via Bluetooth-headset (espeak-ng) og printer til terminal."""
    global last_speech_time
    
    # Spiller bare av hvis det har gått 3 sekunder siden sist, for å unngå spam
    # 'force' overstyrer dette (f.eks. for Gemini-svar)
    if force or (time.time() - last_speech_time > 3):
        print(f"[LYD] -> {text}")
        # Popen kjører asynkront slik at video-streamen ikke fryser mens den snakker
        subprocess.Popen(['espeak-ng', '-v', 'no', text])
        last_speech_time = time.time()

def update_motors(target_states):
    """Sender bare UDP-pakke hvis motoren faktisk skal bytte tilstand (sparer båndbredde)."""
    global current_motor_states
    for i in range(7):
        if target_states[i] != current_motor_states[i]:
            message = f"{i},{target_states[i]}"
            sock.sendto(message.encode(), (UDP_IP, UDP_PORT))
            current_motor_states[i] = target_states[i]

def is_light_green(frame, box):
    """Bruk ren matematikk på YOLO-boksen for å sjekke om trafikklyset lyser grønt."""
    x1, y1, x2, y2 = map(int, box)
    crop = frame[y1:y2, x1:x2]
    
    if crop.size == 0:
        return False
        
    hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
    
    # Definerer 'grønn' i HSV fargerommet
    lower_green = np.array([40, 50, 50])
    upper_green = np.array([90, 255, 255])
    
    mask = cv2.inRange(hsv, lower_green, upper_green)
    green_pixels = cv2.countNonZero(mask)
    
    # Hvis det er mer enn 50 grønne piksler inni boksen, regner vi det som grønt lys
    return green_pixels > 50 

def call_gemini(frame):
    """Sender et bilde til skyen og returnerer tekst."""
    print("Venter på svar fra Gemini...")
    speak("Analyserer bildet...", force=True)
    
    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    pil_img = Image.fromarray(rgb_frame)
    
    prompt = (
        "Du er en assistent for en svaksynt bruker. Beskriv hindringer, "
        "tekst eller viktige objekter rett foran kameraet i én kortfattet setning på norsk."
    )
    
    try:
        response = gemini_model.generate_content([prompt, pil_img])
        return response.text
    except Exception as e:
        print(f"API Error: {e}")
        return "Beklager, noe gikk galt med analysen."

# ==========================================
# INTERRUPTS (KNAPPE-HÅNDTERING)
# ==========================================

def toggle_mode():
    global current_mode
    if current_mode == "FRUIT":
        current_mode = "STREET"
    else:
        current_mode = "FRUIT"
    speak(f"Modus byttet til {current_mode}", force=True)

def flag_gemini():
    global trigger_gemini
    trigger_gemini = True

# Knytt funksjonene til knappene
btn_mode.when_pressed = toggle_mode
btn_gemini.when_pressed = flag_gemini

# ==========================================
# HOVEDLØKKE
# ==========================================

print("Laster YOLO modell...")
model = YOLO("yolov8n.pt") 

cap = cv2.VideoCapture(0)
cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*'MJPG'))
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1920)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 1080)

print("Systemet er aktivt! Kjører...")
speak("Systemet er klart", force=True)

try:
    while True:
        ret, frame = cap.read()
        if not ret:
            print("Feil: Klarte ikke å hente bilde fra kamera.")
            break
            
        frame_width = frame.shape[1]

        # 1. Sjekk om Gemini-knappen er trykket inn
        if trigger_gemini:
            # Stopp alle motorer mens vi venter
            update_motors([0] * 7)
            
            # Send bildet til Gemini og spill av svaret
            beskrivelse = call_gemini(frame)
            speak(beskrivelse, force=True)
            
            # Reset flagget for å fortsette normal drift
            trigger_gemini = False
            continue

        # 2. Kjør AI
        results = model(frame, imgsz=320, verbose=False)
        boxes = results[0].boxes
        
        # Setter opp en "blank" tilstand for motorene denne framen
        target_motors = [0] * 7
        
        # 3. Prosesser basert på tilstandsmaskinen
        if current_mode == "STREET":
            for box in boxes:
                class_id = int(box.cls[0])
                if class_id == TRAFFIC_LIGHT_CLASS:
                    coords = box.xyxy[0].cpu().numpy()
                    
                    if is_light_green(frame, coords):
                        # Fyll hele beltet med vibrasjon (alle 7)
                        target_motors = [4095] * 7
                        speak("Trafikklys er grønt, det er klart.")
                    else:
                        # Rødt/gult lys -> Motorene er stille
                        pass 

        elif current_mode == "FRUIT":
            for box in boxes:
                class_id = int(box.cls[0])
                
                if class_id in FRUIT_CLASSES:
                    frukt_navn = FRUIT_CLASSES[class_id]
                    coords = box.xyxy[0].cpu().numpy()
                    
                    # Finn senter på x-aksen for frukten
                    center_x = (coords[0] + coords[2]) / 2
                    
                    # -----------------------------
                    # MOTOR LOGIKK (Del i 7)
                    # -----------------------------
                    segment_width = frame_width / 7
                    # Finner hvilken av de 7 delene frukten er i (0 til 6)
                    screen_segment = int(center_x / segment_width)
                    # Sørg for at den aldri går over 6
                    screen_segment = min(screen_segment, 6)
                    
                    # Mapping: Skjerm venstre (0) er motor 6. Skjerm høyre (6) er motor 0.
                    motor_index = 6 - screen_segment
                    target_motors[motor_index] = 4095
                    
                    # -----------------------------
                    # AUDIO LOGIKK (Del i 3)
                    # -----------------------------
                    if center_x < (frame_width / 3):
                        retning = "til venstre"
                    elif center_x < (2 * frame_width / 3):
                        retning = "i midten"
                    else:
                        retning = "til høyre"
                        
                    speak(f"{frukt_navn} {retning}")

        # Oppdater det fysiske vibrasjonsbeltet til slutt i framen
        update_motors(target_motors)

except KeyboardInterrupt:
    print("Avslutter...")
finally:
    # Skru av alle motorer trygt
    update_motors([0] * 7)
    cap.release()
    cv2.destroyAllWindows()