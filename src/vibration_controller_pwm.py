import board 
import busio
import adafruit_pca9685


def setup_pca9685(address=0x40):
    i2c = busio.I2C(board.SCL, board.SDA)
    pca = adafruit_pca9685.PCA9685(i2c)
    pca.frequency = 1000
    return pca

def set_channel(pca, channel, duty)

def reset_vibration(pca, channels)

def trigger_vibration(pca, channels, sone)
