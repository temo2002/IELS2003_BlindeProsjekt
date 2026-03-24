# vibration_controller_pwm.py
# Styrer vibrasjonsmotorer via PCA9685 PWM-expander over I2C.
# PCA9685 gir 16 uavhengige PWM-kanaler med 12-bit oppløsning (0–4095).

import board
import busio
import adafruit_pca9685

RESET = 0       # Duty cycle for av (motor stopper)
MAX_DUTY = 4095 # Duty cycle for fullt på (12-bit maks)

# Kanal-mapping: sonenavn -> PCA9685-kanal
CHANNELS = {"venstre": 0, "midt": 1, "hoyre": 2}


def setup_pca9685(address=0x40):
    """Setter opp I2C-forbindelse og initialiserer PCA9685. Returnerer pca-objektet."""
    i2c = busio.I2C(board.SCL, board.SDA)
    pca = adafruit_pca9685.PCA9685(i2c, address=address)
    pca.frequency = 1000  # 1000 Hz passer for vibrasjonsmotorer
    return pca


def set_channel(pca, channel, duty):
    """Setter PWM duty cycle på én kanal (0 = av, 4095 = fullt på)."""
    pca.channels[channel].duty_cycle = duty


def reset_vibration(pca, channels):
    """Nullstiller alle vibrasjonskanaler (slår av alle motorer)."""
    for channels in CHANNELS.values():
        set_channel(pca, channels, RESET)


def trigger_vibration(pca, channels, sone):
    """Nullstiller alle kanaler, deretter slår på motoren for gitt sone.

    sone: "venstre", "midt" eller "hoyre"
    """
    reset_vibration(pca, channels)
    set_channel(pca, CHANNELS[sone], MAX_DUTY)
