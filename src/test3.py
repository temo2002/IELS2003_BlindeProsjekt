import cv2
import time
import socket
import numpy as np
import subprocess
import os
import threading
from gpiozero import Button
from ultralytics import YOLO
import google.generativeai as genai
from PIL import Image
from flask import Flask, Response, jsonify, render_template_string

# ==========================================
# KONFIGURASJON
# ==========================================
UDP_IP = "192.168.1.234"
UDP_PORT = 9966

# GPIO Pinner
PIN_MODE_BUTTON = 17          # Fysisk Pin 11
PIN_GEMINI_IMAGE_BUTTON = 18  # Fysisk Pin 12
PIN_ASK_BUTTON = 27           # Fysisk Pin 13

# AI Modeller (Dine spesialtrente filer)
# Sørg for at disse filene ligger i samme mappe som scriptet
TRAFFIC_MODEL_PATH = "yolo26_trafikk.pt"
FRUIT_MODEL_PATH = "yolo26_frukt.pt"

# Gemini Konfigurasjon
genai.configure(api_key="DIN_GEMINI_API_NØKKEL_HER")
gemini_model = genai.GenerativeModel('gemini-1.5-flash')

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

btn_mode = Button(PIN_MODE_BUTTON, bounce_time=0.3, pull_up=True)
btn_gemini_img = Button(PIN_GEMINI_IMAGE_BUTTON, bounce_time=0.3, pull_up=True)
btn_ask = Button(PIN_ASK_BUTTON, pull_up=True)

current_mode = "STREET"  # Starter i gatemodus
previous_mode = "STREET" 
trigger_image_analysis = False

current_motor_states = [0] * 7
last_speech_time = 0
AUDIO_FILE = "/tmp/blindtur_query.wav"

# ==========================================
# CUSTOM KLASSE-ID KARTLEGGING
# ==========================================
# Oppdater disse tallene basert på hvordan du trener modellene dine!

CUSTOM_FRUIT_CLASSES = {
    0: "eple",
    1: "banan",
    2: "appelsin"
}

CUSTOM_TRAFFIC_CLASSES = {
    0: "trafikklys",
    1: "gangfelt"
}

# ==========================================
# WEB SERVER OPPESTT (FLASK)
# ==========================================
app = Flask(__name__)

system_state = {
    "mode": "Oppstartssekvens...",
    "status": "Laster inn AI-modeller...",
    "last_detection": "Ingen",
    "action_advice": "Venter...",
    "gemini_response": "Venter på spørsmål..."
}

output_frame = None
lock = threading.Lock()

HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="no">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Blindtur Kontrollsenter</title>
    <style>
        body { font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background-color: #1e1e2e; color: #cdd6f4; margin: 0; padding: 20px; }
        .container { max-width: 800px; margin: 0 auto; }
        .card { background-color: #313244; padding: 20px; border-radius: 12px; margin-bottom: 20px; box-shadow: 0 4px 6px rgba(0,0,0,0.3); }
        h1 { color: #89b4fa; text-align: center; }
        .status-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 15px; }
        .val { font-size: 1.2em; font-weight: bold; color: #89b4fa; }
        .gemini-box { border-left: 4px solid #f9e2af; padding-left: 15px; font-style: italic; color: #bac2de;}
        img { width: 100%; border-radius: 8px; border: 2px solid #45475a; }
        .alert-box { padding: 15px; border-radius: 8px; text-align: center; font-size: 1.5em; font-weight: bold; margin-top: 10px; background-color: #181825; border: 2px solid #45475a;}
    </style>
</head>
<body>
    <div class="container">
        <h1>👁️ Blindtur Dashboard</h1>
        
        <div class="card">
            <div class="status-grid">
                <div>
                    <h3>Aktiv Modus</h3>
                    <span class="val" id="ui-mode">Laster...</span>
                </div>
                <div>
                    <h3>Systemstatus (<span id="ui-last-det">Ingen</span>)</h3>
                    <span class="val" id="ui-status">Laster...</span>
                </div>
            </div>
            <div class="alert-box" id="ui-advice">Starter opp...</div>
        </div>

        <div class="card">
            <h3>🤖 Siste Gemini Analyse</h3>
            <div class="gemini-box" id="ui-gemini">Venter på data...</div>
        </div>

        <div class="card">
            <h3>📷 Live Videostrøm</h3>
            <img src="/video_feed" alt="Live Camera Feed">
        </div>
    </div>

    <script>
        setInterval(() => {
            fetch('/api/status')
                .then(response => response.json())
                .then(data => {
                    document.getElementById('ui-mode').innerText = data.mode;
                    document.getElementById('ui-status').innerText = data.status;
                    document.getElementById('ui-last-det').innerText = data.last_detection;
                    document.getElementById('ui-gemini').innerText = data.gemini_response;
                    
                    const adviceEl = document.getElementById('ui-advice');
                    adviceEl.innerText = data.action_advice;
                    if (data.action_advice.includes("TRYGT") || data.action_advice.includes("Fant")) {
                        adviceEl.style.color = "#a6e3a1";
                        adviceEl.style.borderColor = "#a6e3a1";
                    } else if (data.action_advice.includes("IKKE GÅ")) {
                        adviceEl.style.color = "#f38ba8";
                        adviceEl.style.borderColor = "#f38ba8";
                    } else {
                        adviceEl.style.color = "#f9e2af";
                        adviceEl.style.borderColor = "#45475a";
                    }
                });
        }, 1000);
    </script>
</body>
</html>
"""

@app.route('/')
def index(): return render_template_string(HTML_TEMPLATE)

@app.route('/api/status')
def get_status(): return jsonify(system_state)

def generate_frames():
    global output_frame, lock
    while True:
        with lock:
            if output_frame is None: continue
            (flag, encodedImage) = cv2.imencode(".jpg", output_frame)
            if not flag: continue
        yield(b'--frame\r\n' b'Content-Type: image/jpeg\r\n\r\n' + bytearray(encodedImage) + b'\r\n')

@app.route('/video_feed')
def video_feed(): return Response(generate_frames(), mimetype='multipart/x-mixed-replace; boundary=frame')

def start_flask(): app.run(host="0.0.0.0", port=5000, debug=False, use_reloader=False)

# ==========================================
# HJELPEFUNKSJONER
# ==========================================

def speak(text, force=False):
    global last_speech_time
    if force or (time.time() - last_speech_time > 3):
        print(f"[LYD UT] -> {text}")
        subprocess.Popen(['espeak-ng', '-v', 'no', text])
        last_speech_time = time.time()

def update_motors(target_states):
    global current_motor_states
    for i in range(7):
        if target_states[i] != current_motor_states[i]:
            message = f"{i},{target_states[i]}"
            sock.sendto(message.encode(), (UDP_IP, UDP_PORT))
            current_motor_states[i] = target_states[i]

def is_light_green(frame, box):
    # Fortsetter å bruke OpenCV for fargefiltrering på trafikklyset
    x1, y1, x2, y2 = map(int, box)
    crop = frame[y1:y2, x1:x2]
    if crop.size == 0: return False
    hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
    lower_green = np.array([40, 50, 50])
    upper_green = np.array([90, 255, 255])
    return cv2.countNonZero(cv2.inRange(hsv, lower_green, upper_green)) > 50

# ==========================================
# INTERRUPTS & LYD
# ==========================================

def toggle_mode():
    global current_mode, previous_mode, system_state
    if current_mode == "ASK": return
    current_mode = "STREET" if current_mode == "FRUIT" else "FRUIT"
    previous_mode = current_mode
    system_state["mode"] = current_mode
    speak(f"Modus byttet til {current_mode}", force=True)

def flag_image_analysis():
    global trigger_image_analysis
    if current_mode != "ASK": trigger_image_analysis = True

def start_audio_mode():
    global current_mode, system_state
    if current_mode == "ASK": return
    update_motors([0] * 7)
    current_mode = "ASK"
    system_state["mode"] = "LYTTER..."
    system_state["status"] = "Tar opp lyd fra mikrofon"
    system_state["action_advice"] = "🎤 Snakker..."
    speak("Spør meg om hva som helst", force=True)
    time.sleep(0.5)
    global recording_process
    recording_process = subprocess.Popen(['arecord', '-D', 'sysdefault', '-f', 'S16_LE', '-r', '16000', '-d', '15', AUDIO_FILE])

def stop_audio_mode():
    global current_mode, previous_mode, recording_process, system_state
    if current_mode != "ASK": return
    try:
        recording_process.terminate()
        recording_process.wait()
    except: pass

    system_state["status"] = "Kontakter Gemini Cloud..."
    system_state["action_advice"] = "⏳ Behandler forespørsel..."
    speak("Behandler spørsmål...", force=True)
    
    if os.path.exists(AUDIO_FILE) and os.path.getsize(AUDIO_FILE) > 1000:
        try:
            audio_data = genai.upload_file(path=AUDIO_FILE)
            prompt = (
                "Du er den integrerte AI-hjernen i et bærbart hjelpemiddel for en person uten syn (Blindtur-enheten). "
                "Brukeren har stilt deg et spørsmål via mikrofonen som ligger vedlagt i lydfilen. "
                "Svar direkte, konsist og strukturert på norsk. Svaret ditt blir lest opp av en enkel syntetisk "
                "tekst-til-tale-motor (TTS), så unngå punktlister, spesialtegn, emojier, eller unødvendige høflighetsfraser. "
                "Hold svaret kort og lettfattelig slik at det er trygt og behagelig å lytte til under gange."
            )
            response = gemini_model.generate_content([prompt, audio_data])
            speak(response.text, force=True)
            system_state["gemini_response"] = response.text
            os.remove(AUDIO_FILE)
        except Exception as e:
            system_state["status"] = "Feil ved sky-analyse"
            speak("Beklager, jeg klarte ikke å fullføre forespørselen.", force=True)
    else:
        speak("Opptaket var for kort, prøv igjen.", force=True)
        
    current_mode = previous_mode
    system_state["mode"] = current_mode
    system_state["status"] = "Normal Drift"
    system_state["action_advice"] = "Gjenopptar sporing..."

btn_mode.when_pressed = toggle_mode
btn_gemini_img.when_pressed = flag_image_analysis
btn_ask.when_pressed = start_audio_mode
btn_ask.when_released = stop_audio_mode

# ==========================================
# HOVEDLØKKE
# ==========================================

if __name__ == '__main__':
    print("Starter Web Server i bakgrunnen...")
    flask_thread = threading.Thread(target=start_flask, daemon=True)
    flask_thread.start()

    print("Laster opp Trafikk-modell og Frukt-modell til RAM...")
    # Hvis du ikke har trent egne modeller ennå, bytt begge disse ut med "yolov8n.pt" midlertidig
    try:
        model_traffic = YOLO(TRAFFIC_MODEL_PATH)
        model_fruit = YOLO(FRUIT_MODEL_PATH)
    except FileNotFoundError:
        print(f"ADVARSEL: Fant ikke {TRAFFIC_MODEL_PATH} eller {FRUIT_MODEL_PATH}.")
        print("Bruker standard yolov8n.pt som fallback.")
        model_traffic = YOLO("yolov8n.pt")
        model_fruit = YOLO("yolov8n.pt")

    cap = cv2.VideoCapture(0)
    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*'MJPG'))
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1920)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 1080)

    system_state["mode"] = current_mode
    system_state["status"] = "Normal Drift"
    system_state["action_advice"] = "Søker..."
    speak("Systemet er klart", force=True)

    try:
        while True:
            ret, frame = cap.read()
            if not ret: break
            frame_width = frame.shape[1]
            display_frame = frame.copy()

            # --- GEMINI BILDEANALYSE ---
            if trigger_image_analysis:
                update_motors([0] * 7)
                system_state["status"] = "Kjører bildeanalyse..."
                system_state["action_advice"] = "⏳ Analyserer omgivelsene..."
                
                rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                pil_img = Image.fromarray(rgb_frame)
                prompt = (
                    "Du er en assistent for en svaksynt bruker. Beskriv hindringer, "
                    "tekst eller viktige objekter rett foran kameraet i én kortfattet setning på norsk."
                )
                try:
                    response = gemini_model.generate_content([prompt, pil_img])
                    speak(response.text, force=True)
                    system_state["gemini_response"] = response.text
                except Exception as e:
                    speak("Beklager, noe gikk galt med analysen.", force=True)
                
                trigger_image_analysis = False
                system_state["status"] = "Normal Drift"
                continue

            # --- LYTTEMODUS ---
            if current_mode == "ASK":
                cv2.putText(display_frame, "LYTTER...", (50, 50), cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 0, 255), 3)
            
            # --- NORMAL DRIFT (STREET eller FRUIT) ---
            else:
                target_motors = [0] * 7
                
                if current_mode == "STREET":
                    # Kjører kun trafikkmodellen
                    results = model_traffic(frame, imgsz=640, conf=0.25, verbose=False)
                    display_frame = results[0].plot()
                    boxes = results[0].boxes
                    
                    found_light = False
                    safe_to_walk = False

                    for box in boxes:
                        class_id = int(box.cls[0])
                        # Sjekker mot navnet i ordboken vi lagde
                        if CUSTOM_TRAFFIC_CLASSES.get(class_id) == "trafikklys":
                            found_light = True
                            if is_light_green(frame, box.xyxy[0].cpu().numpy()):
                                safe_to_walk = True
                                target_motors = [4095] * 7
                                speak("Trafikklys er grønt, det er klart.")
                    
                    if found_light:
                        if safe_to_walk:
                            system_state["last_detection"] = "Trafikklys (Grønt)"
                            system_state["action_advice"] = "🟢 TRYGT Å GÅ"
                        else:
                            system_state["last_detection"] = "Trafikklys (Rødt/Gult)"
                            system_state["action_advice"] = "🔴 IKKE GÅ - Vent"
                    else:
                        system_state["last_detection"] = "Ingen lys i sikte"
                        system_state["action_advice"] = "⚠️ SØKER ETTER TRAFIKKLYS..."

                elif current_mode == "FRUIT":
                    # Kjører kun fruktmodellen
                    results = model_fruit(frame, imgsz=640, conf=0.25, verbose=False)
                    display_frame = results[0].plot()
                    boxes = results[0].boxes
                    
                    found_fruit = False
                    system_state["action_advice"] = "Søker etter frukt..."
                    
                    for box in boxes:
                        class_id = int(box.cls[0])
                        if class_id in CUSTOM_FRUIT_CLASSES:
                            found_fruit = True
                            frukt_navn = CUSTOM_FRUIT_CLASSES[class_id]
                            center_x = (box.xyxy[0][0] + box.xyxy[0][2]) / 2
                            screen_segment = min(int(center_x / (frame_width / 7)), 6)
                            target_motors[6 - screen_segment] = 4095
                            
                            if center_x < (frame_width / 3): retning = "til venstre"
                            elif center_x < (2 * frame_width / 3): retning = "i midten"
                            else: retning = "til høyre"
                                
                            speak(f"{frukt_navn} {retning}")
                            
                            system_state["last_detection"] = frukt_navn.capitalize()
                            system_state["action_advice"] = f"🍎 Fant {frukt_navn} {retning}!"
                    
                    if not found_fruit:
                        system_state["last_detection"] = "Ingen frukt"

                update_motors(target_motors)

            # Oppdater Dashboard stream
            with lock:
                output_frame = cv2.resize(display_frame, (640, 360))

    except KeyboardInterrupt:
        print("Avslutter...")
    finally:
        update_motors([0] * 7)
        cap.release()
        cv2.destroyAllWindows()