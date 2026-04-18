import time
import cv2
import sys
from picamera2 import Picamera2
from ultralytics import YOLO
from vibration_controller_pwm import setup_pca9685, trigger_vibration, CHANNELS

# =========================
# CONFIG
# =========================
MODEL_PATH = "yolo26n.pt"
FRUIT_CLASSES = [46, 47, 49]  # banana, apple, orange

CONF_THRES = 0.40
IOU_THRES  = 0.55
IMGSZ      = 640
MAX_DET    = 20

CAM_W, CAM_H = 1280, 720

KEEP_ALIVE_SEC = 0.6

# =========================
# SONEBEREGNING
# =========================
def zoneCompute(x1, x2):
    cx = (x1 + x2) / 2
    if cx <= (CAM_W / 3):
        return "venstre", cx
    elif cx < (2 * CAM_W / 3):
        return "midt", cx
    else:
        return "hoyre", cx

# =========================
# INIT KAMERA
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
    print(f"Feil ved kameraoppstart: {e}")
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
# INIT MODELL
# =========================
model = YOLO(MODEL_PATH)

frame0 = picam2.capture_array()
_ = model(frame0, imgsz=IMGSZ, conf=CONF_THRES, iou=IOU_THRES, classes=FRUIT_CLASSES, verbose=False)

# =========================
# STATE
# =========================
last_seen = {}
last_detection = set()

prev_t = time.time()
fps = 0.0

cv2.namedWindow("Fruit Detector", cv2.WINDOW_NORMAL)

try:
    while True:
        frame_rgb = picam2.capture_array()

        results = model.track(
            frame_rgb,
            persist=True,
            imgsz=IMGSZ,
            conf=CONF_THRES,
            iou=IOU_THRES,
            classes=FRUIT_CLASSES,
            max_det=MAX_DET,
            verbose=False
        )

        r = results[0]
        annotated = r.plot()

        now = time.time()
        this_frame = set()

        if r.boxes is not None and len(r.boxes) > 0:
            xyxy      = r.boxes.xyxy.cpu().numpy()
            cls_list  = r.boxes.cls.int().tolist()
            id_tensor = getattr(r.boxes, "id", None)

            for i, (c, (x1, y1, x2, y2)) in enumerate(zip(cls_list, xyxy)):
                name = model.names[int(c)]
                sone, cx = zoneCompute(int(x1), int(x2))

                this_frame.add((name, sone))

                if pwmBoard is not None:
                    trigger_vibration(pwmBoard, CHANNELS, sone)

                cv2.putText(annotated, sone, (int(x1), int(y2) + 20),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)

            if id_tensor is not None:
                ids_list = id_tensor.int().tolist()
                for c, tid in zip(cls_list, ids_list):
                    name = model.names[int(c)]
                    if name in ("banana", "apple", "orange"):
                        last_seen[(tid, name)] = now

        # Terminal-utskrift ved endring
        if this_frame != last_detection:
            for name, sone in this_frame:
                print(f"{name}: {sone}")
            last_detection = this_frame

        # Rydd opp gamle tracks
        cutoff = now - KEEP_ALIVE_SEC
        last_seen = {k: t for k, t in last_seen.items() if t >= cutoff}

        counts = {"banana": 0, "apple": 0, "orange": 0}
        for (tid, name) in last_seen.keys():
            counts[name] += 1

        # FPS
        dt = now - prev_t
        prev_t = now
        if dt > 0:
            fps = 0.9 * fps + 0.1 * (1.0 / dt)

        y = 30
        cv2.putText(annotated, f"FPS: {fps:.1f}", (10, y),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
        y += 30
        cv2.putText(annotated, f"banana: {counts['banana']}", (10, y),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
        y += 30
        cv2.putText(annotated, f"apple:  {counts['apple']}", (10, y),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
        y += 30
        cv2.putText(annotated, f"orange: {counts['orange']}", (10, y),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)

        cv2.imshow("Fruit Detector", annotated)

        key = cv2.waitKey(1) & 0xFF
        if key == ord("q") or key == 27:
            break

finally:
    cv2.destroyAllWindows()
    if picam2 is not None:
        picam2.stop()
#Sjekk at git fungerer - Tilbake i trondheim etter Italia og LG42