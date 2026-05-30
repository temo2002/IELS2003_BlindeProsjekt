import cv2
from flask import Flask, Response
from ultralytics import YOLO

app = Flask(__name__)

# 1. Load the YOLO model (yolov8n.pt is the fastest for a Pi 5 CPU)
model = YOLO('yolov8n.pt') 

# --- THE CAMERA SWAP HAPPENS HERE ---
# Initialize the USB webcam (device ID 0). 
# If it doesn't open, change this to 1!
cap = cv2.VideoCapture(0)

# Lowering the resolution slightly drastically improves YOLO FPS on a Pi
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

def generate_frames():
    while True:
        # Grab the frame from the USB camera
        success, frame = cap.read()
        
        if not success:
            print("Failed to read from USB camera. Reconnecting...")
            break
            
        # 2. Run YOLO inference on the frame
        results = model(frame)
        
        # ---> THIS IS WHERE YOU ADD HAPTIC FEEDBACK LOGIC <---
        # Example: 
        # for box in results[0].boxes:
        #     if box.cls == 0: # If it sees a person/obstacle
        #         trigger_vibration_motor()
        
        # 3. Draw the bounding boxes directly onto the frame
        annotated_frame = results[0].plot()
        
        # 4. Encode the frame as a JPEG to send to the browser
        ret, buffer = cv2.imencode('.jpg', annotated_frame)
        frame_bytes = buffer.tobytes()
        
        # 5. Yield the frame to the Flask web server stream
        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')

@app.route('/')
def index():
    # A simple HTML webpage that displays the stream
    return '''
    <html>
      <head><title>Blindtur USB Stream</title></head>
      <body style="background-color: #222; color: white; text-align: center; font-family: sans-serif;">
        <h2>USB Camera Object Detection</h2>
        <img src="/video_feed" style="border: 3px solid #555; border-radius: 10px;">
      </body>
    </html>
    '''

@app.route('/video_feed')
def video_feed():
    # This route constantly streams the frames from generate_frames()
    return Response(generate_frames(), mimetype='multipart/x-mixed-replace; boundary=frame')

if __name__ == '__main__':
    # Run the server on port 5000, accessible from anywhere on your Wi-Fi
    app.run(host='0.0.0.0', port=5000, debug=False)