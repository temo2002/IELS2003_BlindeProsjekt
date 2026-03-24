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
from gpiozero import AngularServo


# --------------------------------------------------
# User callback class
# --------------------------------------------------
class user_app_callback_class(app_callback_class):
    def __init__(self):
        super().__init__()

        # Debounce counters
        self.detection_counter = 0
        self.no_detection_counter = 0

        # State
        self.is_it_active = False

        # Servo
        self.servo = AngularServo(
            18,
            min_pulse_width=0.0006,
            max_pulse_width=0.0023
        )


# --------------------------------------------------
# Callback function
# --------------------------------------------------
def app_callback(pad, info, user_data):
    buffer = info.get_buffer()

    if buffer is None:
        return Gst.PadProbeReturn.OK

    # Frame counter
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

    object_detected = False
    detection_string = ""

    # Parse detections
    for detection in detections:
        label = detection.get_label()
        confidence = detection.get_confidence()

        if confidence > 0.4:
            if label == "person":
                object_detected = True
                detection_string += f"Detection: {label} {confidence:.2f}\n"

    # ----------------------------
    # Debouncing logic
    # ----------------------------
    if object_detected:
        user_data.detection_counter += 1
        user_data.no_detection_counter = 0

        if user_data.detection_counter >= 4 and not user_data.is_it_active:
            user_data.servo.angle = 90
            user_data.is_it_active = True
            print("OBJECT DETECTED!")

    else:
        user_data.no_detection_counter += 1
        user_data.detection_counter = 0

        if user_data.no_detection_counter >= 5 and user_data.is_it_active:
            user_data.servo.angle = 0
            user_data.is_it_active = False
            print("Object Gone.")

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