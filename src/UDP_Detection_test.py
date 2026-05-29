import cv2
import socket
from ultralytics import YOLO

# --- UDP & ESP32 Configuration ---
ESP32_IP = "192.168.1.234"
UDP_PORT = 9966
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

def set_motor(motor_index, duty_cycle):
    """Sends the formatted string to the ESP32."""
    message = f"{motor_index},{duty_cycle}"
    sock.sendto(message.encode(), (ESP32_IP, UDP_PORT))

# --- YOLO Configuration ---
# Load the Nano model
model = YOLO('yolov8n.pt') 

# COCO dataset class IDs for common fruits: 46=banana, 47=apple, 49=orange
FRUIT_CLASSES = {46, 47, 49}

# --- Camera & Spatial Configuration ---
cap = cv2.VideoCapture(0)
CAM_WIDTH = 640
cap.set(cv2.CAP_PROP_FRAME_WIDTH, CAM_WIDTH)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

NUM_MOTORS = 7
SEGMENT_WIDTH = CAM_WIDTH / NUM_MOTORS

print("Starting Headless Fruit Detection. Press Ctrl+C to stop.")

try:
    while True:
        success, frame = cap.read()
        if not success:
            print("Failed to read from USB camera.")
            break
            
        # Run inference. verbose=False stops YOLO from spamming your terminal 
        # with generic processing times so you can easily read your fruit logs.
        results = model(frame, verbose=False)
        
        # Track which motors should vibrate in this specific frame
        active_motors = set()
        
        for box in results[0].boxes:
            cls_id = int(box.cls[0])
            
            if cls_id in FRUIT_CLASSES:
                # Extract the bounding box coordinates [x1, y1, x2, y2]
                x1, y1, x2, y2 = box.xyxy[0].tolist()
                
                # Calculate the center X coordinate of the fruit
                x_center = (x1 + x2) / 2.0
                
                # Map the X coordinate to a specific motor index (0 through 6)
                motor_index = int(x_center // SEGMENT_WIDTH)
                
                # Safety clamp to ensure the index never exceeds 6 due to rounding
                motor_index = max(0, min(6, motor_index))
                
                active_motors.add(motor_index)
                
                # Print the position to the terminal
                fruit_name = model.names[cls_id]
                print(f"[{fruit_name.upper()}] Center X: {x_center:.1f}px -> Triggering Motor {motor_index}")

        # Update the ESP32: Turn ON active segments, turn OFF inactive ones
        for i in range(NUM_MOTORS):
            if i in active_motors:
                set_motor(i, 2048)
            else:
                set_motor(i, 0)

except KeyboardInterrupt:
    print("\nShutting down gracefully...")

finally:
    # Ensure all motors are turned off if the script crashes or is stopped
    print("Zeroing all motors...")
    for i in range(NUM_MOTORS):
        set_motor(i, 0)
    cap.release()