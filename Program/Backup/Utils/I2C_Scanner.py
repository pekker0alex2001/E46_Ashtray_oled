from machine import Pin, I2C
import time

# Raspberry Pi Pico default I2C0 pins
# SDA = GP0
# SCL = GP1
i2c = I2C(1, sda=Pin(2), scl=Pin(3), freq=100000)

print("I2C Scanner")

while True:
    devices = i2c.scan()

    if devices:
        print("I2C devices found:")
        for device in devices:
            print("  Address: 0x{:02X} ({})".format(device, device))
    else:
        print("No I2C devices found")

    print()
    time.sleep(2)