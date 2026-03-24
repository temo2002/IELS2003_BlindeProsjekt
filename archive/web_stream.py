from picamera2 import Picamera2
from ultralytics import YOLO
from flask import Flask, Response
import cv2
import time

app = Flask(__name__)

picam2 = Picamera2()
picam2.configure(picam2.create_video_configuration(main={"size": (1280, 720), "format": "RGB888"}))
picam2.start()

model = YOLO("yolov8n.pt")  # eller din .pt

def gen_frames():
    while True:
        frame = picam2.capture_array()          # RGB
        results = model(frame, verbose=False)
        annotated = results[0].plot()           # BGR

        # Encode til JPEG (for MJPEG stream)
        ok, buffer = cv2.imencode(".jpg", annotated, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
        if not ok:
            continue

        yield (b"--frame\r\n"
               b"Content-Type: image/jpeg\r\n\r\n" + buffer.tobytes() + b"\r\n")

        time.sleep(0.01)

@app.route("/")
def index():
    return '<h3>YOLO Stream</h3><img src="/video">'

@app.route("/video")
def video():
    return Response(gen_frames(), mimetype="multipart/x-mixed-replace; boundary=frame")

if __name__ == "__main__":
    # host=0.0.0.0 gjør den tilgjengelig på nettverket ditt
    app.run(host="0.0.0.0", port=5000, threaded=True)