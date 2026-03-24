import gi
gi.require_version('Gst', '1.0')
from gi.repository import Gst, GLib

import os
import numpy as np
import cv2
import hailo

from hailo_apps_infra.hailo_rpi_common import (
    get_caps_from_pad,
    get_numpy_from_buffer,
    app_callback_class,
)

from hailo_apps_infra.detection_pipeline import GStreamerDetectionApp
from gpiozero import LED


# --------------------------------------------------
# User callback class
# --------------------------------------------------
class user_app_callback_class(app_callback_class):
    def __init__(self):
        super().__init__()

        # Configuration
        self.target_object = "person"

        # Target zone (normalized coordinates 0–1)
        self.zone_x_min = 0.4
        self.zone_x_max = 0.6
        self.zone_y_min = 0.3
        self.zone_y_max = 0.7

        # Debouncing
        self.in_zone_frames = 0
        self.out_zone_frames = 0

        # State
        self.is_it_active = False

        # LEDs
        self.green_led = LED(18)
        self.red_led = LED(14)

        self.red_led.off()
        self.green_led.on()


# --------------------------------------------------
# Callback function
# --------------------------------------------------
def app_callback(pad, info, user_data):
    buffer = info.get_buffer()

    if buffer is None:
        return Gst.PadProbeReturn.OK

    user_data.increment()

    # Get frame info
    format, width, height = get_caps_from_pad(pad)

    frame = None
    if (
        user_data.use_frame and
        format is not None and
        width is not None and
        height is not None
    ):
        frame = get_numpy_from_buffer(buffer, format, width, height)

    # Get detections
    roi = hailo.get_roi_from_buffer(buffer)
    detections = roi.get_objects_typed(hailo.HAILO_DETECTION)

    object_in_zone = False
    detection_string = ""

    # ----------------------------
    # Parse detections
    # ----------------------------
    for detection in detections:
        label = detection.get_label()
        confidence = detection.get_confidence()

        if confidence > 0.4 and label == user_data.target_object:
            bbox = detection.get_bbox()

            x_min = bbox.xmin()
            y_min = bbox.ymin()
            box_width = bbox.width()
            box_height = bbox.height()

            x_max = x_min + box_width
            y_max = y_min + box_height

            # Center (normalized)
            center_x = x_min + (box_width / 2)
            center_y = (y_min + (box_height / 2) - 0.22) * 1.83

            detection_string += (
                f"{label.capitalize()} detected!\n"
                f"Position: center=({center_x:.2f}, {center_y:.2f})\n"
                f"Bounds: xmin={x_min:.2f}, ymin={y_min:.2f}, "
                f"xmax={x_max:.2f}, ymax={y_max:.2f}\n"
                f"Confidence: {confidence:.2f}\n"
            )

            # Check if inside zone
            if (
                user_data.zone_x_min <= center_x <= user_data.zone_x_max and
                (user_data.zone_y_min - 0.22) * 1.83 <= center_y <= (user_data.zone_y_max - 0.22) * 1.83
            ):
                object_in_zone = True
                detection_string += "Object is in target zone!\n"

    # ----------------------------
    # Debouncing logic
    # ----------------------------
    if object_in_zone:
        user_data.in_zone_frames += 1
        user_data.out_zone_frames = 0

        if user_data.in_zone_frames >= 4 and not user_data.is_it_active:
            user_data.red_led.on()
            user_data.green_led.off()

            user_data.is_it_active = True
            print(f"{user_data.target_object.capitalize()} detected in target zone - Activated!")

    else:
        user_data.out_zone_frames += 1
        user_data.in_zone_frames = 0

        if user_data.out_zone_frames >= 5 and user_data.is_it_active:
            user_data.red_led.off()
            user_data.green_led.on()

            user_data.is_it_active = False
            print(f"No {user_data.target_object} in target zone - Deactivated!")

    # Print detections
    if detection_string:
        print(detection_string, end="")

    return Gst.PadProbeReturn.OK


# --------------------------------------------------
# Main
# --------------------------------------------------
if __name__ == "__main__":
    user_data = user_app_callback_class()
    app = GStreamerDetectionApp(app_callback, user_data)
    app.run()