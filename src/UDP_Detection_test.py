import cv2
import socket
from ultralytics import YOLO

import tts_controller
import stt_controller
import command_handler

# --- UDP & ESP32 Configuration ---
ESP32_IP = "192.168.1.234"
UDP_PORT = 9966
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

def set_motor(motor_index: int, duty_cycle: int) -> None:
    message = f"{motor_index},{duty_cycle}"
    sock.sendto(message.encode(), (ESP32_IP, UDP_PORT))

# --- YOLO Configuration ---
model = YOLO('yolov8n.pt')
FRUIT_CLASSES = {46: "banan", 47: "eple", 49: "appelsin"}

# --- Camera & Spatial Configuration ---
cap = cv2.VideoCapture(0)
CAM_WIDTH = 640
cap.set(cv2.CAP_PROP_FRAME_WIDTH, CAM_WIDTH)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

NUM_MOTORS = 7
SEGMENT_WIDTH = CAM_WIDTH / NUM_MOTORS

def motor_til_sone(motor_index: int) -> str:
    if motor_index <= 2:
        return "venstre"
    elif motor_index == 3:
        return "midt"
    else:
        return "hoyre"

print("Starting Headless Fruit Detection. Press Ctrl+C to stop.")
tts_controller.init_piper()
stt_controller.init_stt()

try:
    while True:
        success, frame = cap.read()
        if not success:
            print("Failed to read from USB camera.")
            break

        results = model(frame, verbose=False)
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
                print(f"[{frukt.upper()}] Center X: {x_center:.1f}px -> Motor {motor_index} ({sone})")

        tts_controller.reset_debounce(active_tts_keys)

        kommando = stt_controller.get_command()
        if kommando:
            print(f"[STT] Hørte: '{kommando}'")
            command_handler.tolk(kommando, current_detections)

        for i in range(NUM_MOTORS):
            set_motor(i, 2048 if i in active_motors else 0)

except KeyboardInterrupt:
    print("\nShutting down gracefully...")

finally:
    print("Zeroing all motors...")
    for i in range(NUM_MOTORS):
        set_motor(i, 0)
    cap.release()

