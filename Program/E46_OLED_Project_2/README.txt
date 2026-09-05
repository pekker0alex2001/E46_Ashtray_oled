E46 OLED PROJECT

OLED: SH1106 128x64, address 0x3C
SDA: GP2
SCL: GP3
I2C bus: 1

ADC0: Oil pressure
ADC1: Battery voltage
GP6: MC33290 K-Line enable

Default button assignments:
GP14: NEXT
GP15: SELECT
GP16: both button light rings

NEXT short = next item
NEXT long = previous item
SELECT short = enter/activate
SELECT long = back one level

Brightness cycles directly in Settings:
Low -> Medium -> High -> Low

Calibration constants for the ADC sensors are in drivers/adc.py.
