import socket
import time

ESP32_IP = "192.168.1.234" # Replace with the ESP32's IP printed in the serial monitor
UDP_PORT = 9966

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

def set_motor(motor_index, duty_cycle):
    message = f"{motor_index},{duty_cycle}"
    sock.sendto(message.encode(), (ESP32_IP, UDP_PORT))
    print(f"Sent: {message}")

# Example: Vibrate motor 0 at 50% (2048)
set_motor(6, 3000)
time.sleep(10)
set_motor(6, 0)  # Stop motor 0

#motor_array = [6, 5, 4, 3, 2, 1, 0]