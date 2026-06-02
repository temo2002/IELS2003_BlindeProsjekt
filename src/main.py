"""
Fruktdeteksjon og haptisk navigasjon for blinde og svaksynte.

Detekterer frukt i sanntid med YOLOv8, formidler posisjon via vibrasjonsmotorer
(UDP -> ESP32 -> PCA9685) og norsk tale (Piper TTS). Brukeren kan stille
spørsmål via GPIO-knapp (Whisper STT -> Claude Haiku API).
Flask-dashboard tilgjengelig på port 5000.

Kjøring: python3 src/main.py
"""

import time
import threading
import cv2
import socket
from flask import Flask, Response, jsonify, render_template_string
from ultralytics import YOLO

import tts_controller
import stt_controller
import command_handler

# --- UDP & ESP32 ---
ESP32_IP = "192.168.1.234"
UDP_PORT = 9966
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
_motor_states = [0] * 7

def set_motor_smart(index: int, value: int) -> None:
    """@brief Send UDP-pakke til ESP32 kun hvis motortilstanden faktisk endres."""
    if _motor_states[index] != value:
        sock.sendto(f"{index},{value}".encode(), (ESP32_IP, UDP_PORT))
        _motor_states[index] = value

def set_all_motors(value: int) -> None:
    """@brief Sett alle 7 motorer til samme verdi."""
    for i in range(7):
        set_motor_smart(i, value)

# --- YOLO ---
model = YOLO('yolov8n.pt')
FRUIT_CLASSES = {46: "banan", 47: "eple", 49: "appelsin"}

# --- Kamera ---
cap = cv2.VideoCapture(0)
CAM_W, CAM_H = 1280, 720
cap.set(cv2.CAP_PROP_FRAME_WIDTH, CAM_W)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAM_H)
cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*'MJPG'))

NUM_MOTORS = 7
SEGMENT_W = CAM_W / NUM_MOTORS
PROCESS_EVERY_N = 2  # Kjør YOLO hvert andre frame

# --- Posisjonsberegning ---

def horisontal_sone(cx: float) -> tuple[str, str]:
    """@brief Returner (tts_tekst, motor_sone) basert på fruktens x-senter i bildet.

    Bildet deles i fem verbale soner og tre motorsoner (venstre/midt/hoyre).
    """
    rel = cx / CAM_W
    if rel < 0.18:
        return "langt til venstre", "venstre"
    elif rel < 0.38:
        return "til venstre", "venstre"
    elif rel < 0.62:
        return "i midten", "midt"
    elif rel < 0.82:
        return "til høyre", "hoyre"
    else:
        return "langt til høyre", "hoyre"

def avstand_fra_boks(x1: float, y1: float, x2: float, y2: float) -> str:
    """@brief Estimer avstand basert på boksens areal relativt til bildeflaten.

    Returnerer "naert", "middels" eller "langt". Krever at kameraplassering
    er konsistent – nøyaktigheten reduseres ved delvis skjulte objekter.
    """
    rel_areal = ((x2 - x1) * (y2 - y1)) / (CAM_W * CAM_H)
    if rel_areal > 0.12:
        return "naert"
    elif rel_areal > 0.03:
        return "middels"
    else:
        return "langt"

def motor_fra_cx(cx: float) -> int:
    """@brief Konverter x-pikselposisjon til motorindeks (0–6)."""
    idx = int(cx // SEGMENT_W)
    return max(0, min(6, idx))

# --- Flask Dashboard ---
flask_app = Flask(__name__)
output_frame = None
frame_lock = threading.Lock()

system_state = {
    "status":         "Starter opp...",
    "last_detection": "Ingen",
    "action_advice":  "Venter...",
    "claude_response":"Ingen spørsmål stilt ennå.",
}

HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="no">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Blindeprosjekt Dashboard</title>
    <style>
        body { font-family: 'Segoe UI', sans-serif; background: #1e1e2e; color: #cdd6f4; margin: 0; padding: 20px; }
        .container { max-width: 860px; margin: 0 auto; }
        h1 { color: #89b4fa; text-align: center; margin-bottom: 24px; }
        .card { background: #313244; padding: 20px; border-radius: 12px; margin-bottom: 20px; box-shadow: 0 4px 10px rgba(0,0,0,0.4); }
        .grid { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
        .label { font-size: 0.85em; color: #a6adc8; margin-bottom: 4px; }
        .val { font-size: 1.2em; font-weight: bold; color: #89b4fa; }
        .advice { padding: 14px; border-radius: 8px; text-align: center; font-size: 1.4em; font-weight: bold;
                  background: #181825; border: 2px solid #45475a; margin-top: 14px; }
        .claude-box { border-left: 4px solid #f9e2af; padding-left: 14px; font-style: italic; color: #bac2de; line-height: 1.6; }
        img { width: 100%; border-radius: 8px; border: 2px solid #45475a; }
    </style>
</head>
<body>
<div class="container">
    <h1>Blindeprosjekt &mdash; Live Dashboard</h1>
    <div class="card">
        <div class="grid">
            <div><div class="label">Systemstatus</div><div class="val" id="ui-status">Laster...</div></div>
            <div><div class="label">Siste deteksjon</div><div class="val" id="ui-detection">Ingen</div></div>
        </div>
        <div class="advice" id="ui-advice">Starter opp...</div>
    </div>
    <div class="card">
        <div class="label" style="margin-bottom:10px;">Siste Claude-svar</div>
        <div class="claude-box" id="ui-claude">Ingen spørsmål stilt ennå.</div>
    </div>
    <div class="card">
        <div class="label" style="margin-bottom:10px;">Live videostrøm</div>
        <img src="/video_feed" alt="Kamerastrøm">
    </div>
</div>
<script>
    setInterval(() => {
        fetch('/api/status').then(r => r.json()).then(d => {
            document.getElementById('ui-status').innerText    = d.status;
            document.getElementById('ui-detection').innerText = d.last_detection;
            document.getElementById('ui-claude').innerText    = d.claude_response;
            const adv = document.getElementById('ui-advice');
            adv.innerText = d.action_advice;
            adv.style.color = d.action_advice.includes('Fant') ? '#a6e3a1'
                : d.action_advice.includes('Lytter') ? '#f38ba8' : '#f9e2af';
        });
    }, 1000);
</script>
</body>
</html>
"""

@flask_app.route('/')
def index():
    return render_template_string(HTML_TEMPLATE)

@flask_app.route('/api/status')
def api_status():
    return jsonify(system_state)

def generate_frames():
    """@brief Generator som streamer JPEG-frames til Flask video-endepunktet."""
    while True:
        with frame_lock:
            if output_frame is None:
                continue
            ok, buf = cv2.imencode('.jpg', output_frame, [cv2.IMWRITE_JPEG_QUALITY, 70])
            if not ok:
                continue
            data = buf.tobytes()
        yield b'--frame\r\nContent-Type: image/jpeg\r\n\r\n' + data + b'\r\n'

@flask_app.route('/video_feed')
def video_feed():
    return Response(generate_frames(), mimetype='multipart/x-mixed-replace; boundary=frame')

# --- Oppstart ---
print("Starter Flask dashboard på port 5000...")
threading.Thread(target=lambda: flask_app.run(host='0.0.0.0', port=5000, debug=False, use_reloader=False), daemon=True).start()

tts_controller.init_piper()
stt_controller.init_stt()

system_state["status"] = "Normal drift"
system_state["action_advice"] = "Søker etter frukt..."
print("Systemet er aktivt. Trykk Ctrl+C for å stoppe.")

frame_count = 0
annotated = None
current_detections: list[tuple[str, str, str]] = []

try:
    while True:
        success, frame = cap.read()
        if not success:
            print("Feil: Klarte ikke å lese fra kamera.")
            break

        # STT har prioritet: stopp vibrasjon og hopp over YOLO mens brukeren snakker
        if stt_controller.is_active():
            set_all_motors(0)
            if stt_controller.is_recording():
                system_state["status"] = "Lytter..."
                system_state["action_advice"] = "Lytter — hold knappen nede"
            else:
                system_state["status"] = "Prosesserer tale..."
                system_state["action_advice"] = "Venter på Claude..."
            with frame_lock:
                output_frame = cv2.resize(frame, (640, 360))
            time.sleep(0.03)
            continue

        # Hent ferdig transkribert kommando fra STT-kø (non-blocking)
        kommando = stt_controller.get_command()
        if kommando:
            print(f"[STT] '{kommando}'")
            system_state["status"] = "Claude svarer..."
            svar = command_handler.tolk(kommando, current_detections)
            if svar:
                system_state["claude_response"] = svar
            system_state["status"] = "Normal drift"

        # Kjør YOLO hvert N-te frame for å redusere CPU-last
        frame_count += 1
        if frame_count % PROCESS_EVERY_N == 0:
            results = model(frame, imgsz=320, verbose=False)
            annotated = results[0].plot()

            target_motors = [0] * NUM_MOTORS
            current_detections = []
            active_tts_keys: set[tuple] = set()
            deteksjon_tekst = []

            for box in results[0].boxes:
                cls_id = int(box.cls[0])
                if cls_id not in FRUIT_CLASSES:
                    continue

                x1, y1, x2, y2 = box.xyxy[0].tolist()
                cx = (x1 + x2) / 2.0

                h_sone_tts, motor_sone = horisontal_sone(cx)
                avstand = avstand_fra_boks(x1, y1, x2, y2)
                motor_idx = motor_fra_cx(cx)
                target_motors[motor_idx] = 2048

                frukt = FRUIT_CLASSES[cls_id]
                current_detections.append((frukt, h_sone_tts, avstand))
                active_tts_keys.add((frukt, motor_sone))
                deteksjon_tekst.append(f"{frukt} {h_sone_tts}")

                tts_controller.trigger_tts(frukt, motor_sone)

            # Fjern debounce-teller for objekter som ikke lenger er synlige
            tts_controller.reset_debounce(active_tts_keys)

            for i in range(NUM_MOTORS):
                set_motor_smart(i, target_motors[i])

            if current_detections:
                system_state["last_detection"] = ", ".join(
                    f"{f} ({h})" for f, h, _ in current_detections
                )
                system_state["action_advice"] = "Fant: " + " | ".join(deteksjon_tekst)
            else:
                system_state["last_detection"] = "Ingen"
                system_state["action_advice"] = "Søker etter frukt..."

        if annotated is not None:
            with frame_lock:
                output_frame = cv2.resize(annotated, (640, 360))

except KeyboardInterrupt:
    print("\nAvslutter...")

finally:
    print("Nullstiller motorer...")
    set_all_motors(0)
    cap.release()
