E46 OLED PROJECT

OLED
----
Controller: SH1106
Resolution: 128x64
I2C address: 0x3C
SDA: GP2
SCL: GP3
I2C bus: I2C(1)

BOOT SCREEN
-----------
The exact E46 silhouette framebuffer is included:
images/e46_Silhouette.py

It is displayed unchanged for 3 seconds during startup.
If the display was saved in the OFF state, the boot image is shown
for 3 seconds after waking the display.

TEXT SIZES
----------
All normal UI text uses the standard MicroPython 8x8 font:
- Main menu names
- Live Data parameter names
- Settings names
- Settings values
- ON/OFF text
- Brightness level text

Only LIVE DATA VALUES are enlarged.

ADC
---
ADC0: Oil pressure
ADC1: Battery voltage

K-LINE
------
GP6: MC33290 enable

BUTTON CONTROLS
---------------
NEXT short press: next item
NEXT long press: previous item
SELECT short press: enter / activate
SELECT long press: back one menu level

SETTINGS
--------
Turn Off:
    Turns the screen off. Any button wakes it.

K-Line:
    SELECT toggles GP6 ON/OFF.

Brightness:
    SELECT cycles:
    Low -> Medium -> High -> Low

IMPORTANT
---------
Oil pressure and battery voltage calibration constants are located in:
drivers/adc.py
