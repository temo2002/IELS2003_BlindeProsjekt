import time
import cv2
import sys
from picamera2 import Picamera2
from ultralytics import YOLO
from vibration_controller_pwm import setup_pca9685, trigger_vibration, CHANNELS

# =========================
# CONFIG Temo legend
# =========================
MODEL_PATH = "yolo26n.pt"
FRUIT_CLASSES = [46, 47, 49]  # banana, apple, orange

<<<<<<< HEAD
CAM_W, CAM_H = 1280, 720       # BIG speed-up vs 1280x720 Må fikse kontraster
IMGSZ = 640                    # try 416, 480, 512
CONF_THRES = 0.40
=======
CAM_W, CAM_H = 1280, 720       # BIG speed-up vs 1280x720 test
IMGSZ = 640                    # try 416, 480, 512
CONF_THRES = 0.50
>>>>>>> a4d4cbe0e47eb9445223fd475660e0f5512ea108
IOU_THRES  = 0.55
MAX_DET    = 20

RUN_DETECT_EVERY_N = 2         # 1 = every frame, 2 = every other frame

def zoneCompute(x1, x2):
    cx = (x1 + x2) / 2
    if cx <= (CAM_W / 3):
        return "venstre", cx
    elif cx < (2*CAM_W / 3):
        return "midt", cx
    else:
        return "hoyre", cx

# =========================
# INIT CAMERA
# =========================
picam2 = None
try:
    picam2 = Picamera2()
    picam2.preview_configuration.main.size = (CAM_W, CAM_H)
    picam2.preview_configuration.main.format = "RGB888"
    picam2.preview_configuration.align()
    picam2.configure("preview")
    picam2.start()

except Exception as e:
    print(f"Feil ved oppstart grunnet: {e}")
    if picam2 is not None:
        picam2.stop()
    sys.exit(1)


# =========================
# INIT PCA9685
# =========================
pwmBoard = None
try:
    pwmBoard = setup_pca9685()
except Exception as e:
    print(f"Feil ved PCA9685-oppstart: {e}")


# =========================
# INIT MODEL
# =========================
model = YOLO(MODEL_PATH)

# Warmup
frame0 = picam2.capture_array()
_ = model(frame0, imgsz=IMGSZ, conf=CONF_THRES, iou=IOU_THRES, classes=FRUIT_CLASSES, verbose=False)

# =========================
# STATE
# =========================
prev_t = time.time()
fps = 0.0
frame_i = 0

cached_boxes = []  # list of (x1,y1,x2,y2, conf, cls_id)
last_detection = set()
this_frame = set()


try:
    cv2.namedWindow("Fruit Detector", cv2.WINDOW_NORMAL)
    while True:
        frame_rgb = picam2.capture_array()

        do_detect = (frame_i % RUN_DETECT_EVERY_N == 0)

        if do_detect:
            results = model(
                frame_rgb,
                imgsz=IMGSZ,
                conf=CONF_THRES,
                iou=IOU_THRES,
                classes=FRUIT_CLASSES,
                max_det=MAX_DET,
                verbose=False
            )
            r = results[0]
            cached_boxes = []

            if r.boxes is not None and len(r.boxes) > 0:
                xyxy = r.boxes.xyxy.cpu().numpy()
                conf = r.boxes.conf.cpu().numpy()
                cls  = r.boxes.cls.cpu().numpy().astype(int)

                for (x1, y1, x2, y2), p, c in zip(xyxy, conf, cls):
                    cached_boxes.append((int(x1), int(y1), int(x2), int(y2), float(p), int(c)))

        # Convert RGB->BGR for OpenCV display/drawing
        frame_bgr = cv2.cvtColor(frame_rgb, cv2.COLOR_RGB2BGR)

        # Count + draw boxes
        counts = {"banana": 0, "apple": 0, "orange": 0}
        this_frame = set()

        for x1, y1, x2, y2, p, c in cached_boxes:
            sone, cx = zoneCompute(x1, x2)
            if pwmBoard is not None:
                trigger_vibration(pwmBoard, CHANNELS, sone)
            name = model.names[c]
            if name in counts:
                counts[name] += 1

            this_frame.add((name, sone))

            # draw bbox
            cv2.rectangle(frame_bgr, (x1, y1), (x2, y2), (0, 255, 0), 2)
            cv2.putText(frame_bgr, f"{name} {p:.2f}", (x1, max(20, y1 - 8)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
            cv2.putText(frame_bgr, sone, (x1, y2 + 20),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)

        if this_frame != last_detection:
            for name, sone in this_frame:
                print(f"{name}: {sone}")
            last_detection = this_frame

        # FPS
        now = time.time()
        dt = now - prev_t
        prev_t = now
        if dt > 0:
            fps = 0.9 * fps + 0.1 * (1.0 / dt)

        # Overlay counters
        y = 30
        cv2.putText(frame_bgr, f"FPS: {fps:.1f}", (10, y),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
        y += 30
        cv2.putText(frame_bgr, f"banana: {counts['banana']}", (10, y),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
        y += 30
        cv2.putText(frame_bgr, f"apple:  {counts['apple']}", (10, y),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
        y += 30
        cv2.putText(frame_bgr, f"orange: {counts['orange']}", (10, y),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)

        cv2.imshow("Fruit Detector", frame_bgr)

        key = cv2.waitKey(1) & 0xFF
        if key == ord("q") or key == 27:
            break

        frame_i += 1

finally:
    cv2.destroyAllWindows()
    if picam2 is not None:
        picam2.stop()


