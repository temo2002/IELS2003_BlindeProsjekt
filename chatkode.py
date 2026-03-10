import time
import cv2
from picamera2 import Picamera2
from ultralytics import YOLO

# =========================
# CONFIG (tune here)
# =========================
MODEL_PATH = "yolo26n.pt"

# COCO class IDs from your model.names:
FRUIT_CLASSES = [46, 47, 49]  # banana, apple, orange

# Inference tuning
CONF_THRES = 0.50
IOU_THRES  = 0.55
IMGSZ      = 640           # 640 is a good default for RPi
MAX_DET    = 50

# Camera tuning (lower = faster)
CAM_W, CAM_H = 1280, 720   # you can try 640x480 for more FPS

# Stable counting (seconds to keep a track alive)
KEEP_ALIVE_SEC = 0.6       # increase if flicker, decrease if "ghost counts"

# =========================
# INIT CAMERA
# =========================
picam2 = Picamera2()
picam2.preview_configuration.main.size = (CAM_W, CAM_H)
picam2.preview_configuration.main.format = "RGB888"
picam2.preview_configuration.align()
picam2.configure("preview")
picam2.start()

# =========================
# INIT YOLO
# =========================
model = YOLO(MODEL_PATH)

# (Optional) small warmup to reduce first-frame lag
warm = picam2.capture_array()
_ = model(warm, imgsz=IMGSZ, conf=CONF_THRES, iou=IOU_THRES, classes=FRUIT_CLASSES)

# =========================
# TRACK STATE FOR STABLE COUNT
# =========================
# Key: (track_id, class_name) -> last_seen_time
last_seen = {}

# FPS tracking
prev_t = time.time()
fps = 0.0

cv2.namedWindow("Fruit Detector", cv2.WINDOW_NORMAL)

try:
    while True:
        frame_rgb = picam2.capture_array()

        # YOLO tracking for stable IDs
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

        # Plot boxes/labels (Ultralytics returns an annotated image)
        annotated = r.plot()

        # Stable counting using track IDs (if present)
        now = time.time()

        # Update last_seen with current detections
        if r.boxes is not None and len(r.boxes) > 0:
            cls_list = r.boxes.cls.int().tolist()
            # track IDs may be None if tracker doesn't output them for some reason
            id_tensor = getattr(r.boxes, "id", None)

            if id_tensor is not None:
                ids_list = id_tensor.int().tolist()
                for c, tid in zip(cls_list, ids_list):
                    name = model.names[int(c)]
                    # Only keep fruit names (safety)
                    if name in ("banana", "apple", "orange"):
                        last_seen[(tid, name)] = now

        # Prune old tracks
        cutoff = now - KEEP_ALIVE_SEC
        last_seen = {k: t for k, t in last_seen.items() if t >= cutoff}

        # Count unique track IDs per fruit within keep-alive window
        counts = {"banana": 0, "apple": 0, "orange": 0}
        for (tid, name) in last_seen.keys():
            counts[name] += 1

        # FPS calc
        dt = now - prev_t
        prev_t = now
        if dt > 0:
            fps = 0.9 * fps + 0.1 * (1.0 / dt)  # smooth FPS

        # Overlay (OpenCV expects BGR; r.plot() is already OK for cv2.imshow typically,
        # but we keep it as-is because Ultralytics plot output is display-ready.)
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
        if key == ord("q") or key == 27:  # q or ESC
            break

finally:
    cv2.destroyAllWindows()
    picam2.stop()