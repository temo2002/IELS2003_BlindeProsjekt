import lgpio

#Definerer nytte variabler
CHIP = 0
HIGH = 1
LOW = 0


#Setter opp pins som output gjennom lgpio-biblioteket
def setup_gpio(pins):
    h = lgpio.gpiochip_open(CHIP)
    
    for sone, pin in pins.items():
        lgpio.gpio_claim_output(h, pin)
    return h


#Resetter GPIO-pinnene - deaktiverer dem
def reset_vibration(h, pins):
    for reset, pin in pins.items():
        lgpio.gpio_write(h, pin, LOW)

#Trigger GPIO-pinnene til riktig sone, og aktiverer dem
def trigger_vibration(h, pins, sone):
    pin = pins[sone]
    lgpio.gpio_write(h, pin, HIGH)
    reset_vibration(h, pins)
