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

def set_motor(motor_index: int, duty_cycle: int) -> None:
    message = f"{motor_index},{duty_cycle}"
    sock.sendto(message.encode(), (ESP32_IP, UDP_PORT))

# --- YOLO ---
model = YOLO('yolov8n.pt')
FRUIT_CLASSES = {46: "banan", 47: "eple", 49: "appelsin"}

# --- Kamera ---
cap = cv2.VideoCapture(0)
CAM_WIDTH = 1280
cap.set(cv2.CAP_PROP_FRAME_WIDTH, CAM_WIDTH)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

NUM_MOTORS = 7
SEGMENT_WIDTH = CAM_WIDTH / NUM_MOTORS

def motor_til_sone(motor_index: int) -> str:
    if motor_index <= 2:
        return "venstre"
    elif motor_index == 3:
        return "midt"
    else:
        return "hoyre"

# --- Flask Dashboard ---
flask_app = Flask(__name__)
output_frame = None
frame_lock = threading.Lock()

system_state = {
    "status": "Starter opp...",
    "last_detection": "Ingen",
    "action_advice": "Venter...",
    "claude_response": "Ingen spørsmål stilt ennå.",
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
        .advice { padding: 14px; border-radius: 8px; text-align: center; font-size: 1.4em; font-weight: bold; background: #181825; border: 2px solid #45475a; margin-top: 14px; }
        .claude-box { border-left: 4px solid #f9e2af; padding-left: 14px; font-style: italic; color: #bac2de; line-height: 1.6; }
        img { width: 100%; border-radius: 8px; border: 2px solid #45475a; }
    </style>
</head>
<body>
<div class="container">
    <h1>Blindeprosjekt &mdash; Live Dashboard</h1>

    <div class="card">
        <div class="grid">
            <div>
                <div class="label">Systemstatus</div>
                <div class="val" id="ui-status">Laster...</div>
            </div>
            <div>
                <div class="label">Siste deteksjon</div>
                <div class="val" id="ui-detection">Ingen</div>
            </div>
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
        fetch('/api/status')
            .then(r => r.json())
            .then(d => {
                document.getElementById('ui-status').innerText    = d.status;
                document.getElementById('ui-detection').innerText = d.last_detection;
                document.getElementById('ui-claude').innerText    = d.claude_response;
                const adv = document.getElementById('ui-advice');
                adv.innerText = d.action_advice;
                adv.style.color = d.action_advice.includes('Fant')
                    ? '#a6e3a1' : '#f9e2af';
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
    global output_frame
    while True:
        with frame_lock:
            if output_frame is None:
                continue
            ok, buf = cv2.imencode('.jpg', output_frame)
            if not ok:
                continue
            data = buf.tobytes()
        yield b'--frame\r\nContent-Type: image/jpeg\r\n\r\n' + data + b'\r\n'

@flask_app.route('/video_feed')
def video_feed():
    return Response(generate_frames(), mimetype='multipart/x-mixed-replace; boundary=frame')

def start_flask():
    flask_app.run(host='0.0.0.0', port=5000, debug=False, use_reloader=False)

# --- Start ---
print("Starter Flask dashboard på port 5000...")
threading.Thread(target=start_flask, daemon=True).start()

tts_controller.init_piper()
stt_controller.init_stt()

system_state["status"] = "Normal drift"
system_state["action_advice"] = "Søker etter frukt..."
print("Systemet er aktivt. Trykk Ctrl+C for å stoppe.")

try:
    while True:
        success, frame = cap.read()
        if not success:
            print("Feil: Klarte ikke å lese fra kamera.")
            break

        results = model(frame, verbose=False)
        annotated = results[0].plot()

        active_motors: set[int] = set()
        active_tts_keys: set[tuple] = set()
        current_detections: list[tuple[str, str]] = []

        for box in results[0].boxes:
            cls_id = int(box.cls[0])
            if cls_id in FRUIT_CLASSES:
                x1, y1, x2, y2 = box.xyxy[0].tolist()
                x_center = (x1 + x2) / 2.0
                motor_index = int(x_center // SEGMENT_WIDTH)
                motor_index = max(0, min(6, motor_index))
                active_motors.add(motor_index)

                frukt = FRUIT_CLASSES[cls_id]
                sone = motor_til_sone(motor_index)
                active_tts_keys.add((frukt, sone))
                current_detections.append((frukt, sone))

                tts_controller.trigger_tts(frukt, sone)

                system_state["last_detection"] = frukt.capitalize()
                system_state["action_advice"] = f"Fant {frukt} {sone}"

        if not current_detections:
            system_state["last_detection"] = "Ingen"
            system_state["action_advice"] = "Søker etter frukt..."

        tts_controller.reset_debounce(active_tts_keys)

        for i in range(NUM_MOTORS):
            set_motor(i, 2048 if i in active_motors else 0)

        kommando = stt_controller.get_command()
        if kommando:
            print(f"[STT] '{kommando}'")
            system_state["status"] = "Claude svarer..."
            command_handler.tolk(kommando, current_detections)
            system_state["status"] = "Normal drift"

        with frame_lock:
            output_frame = cv2.resize(annotated, (640, 360))

except KeyboardInterrupt:
    print("\nAvslutter...")

finally:
    print("Nullstiller motorer...")
    for i in range(NUM_MOTORS):
        set_motor(i, 0)
    cap.release()
