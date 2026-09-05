E46 OLED PROJECT
================

Project structure:

/
|-- main.py
|-- global_vars.py
|-- menu.py
|-- settings.py
|-- config.json
|
|-- drivers/
|   |-- display.py
|   `-- buttons.py
|
|-- images/
|   `-- e46_Silhouette.py
|
`-- lib/
    `-- sh1106.py   <-- place your existing working SH1106 driver here


Hardware configuration
----------------------

OLED:
    Controller: SH1106
    Resolution: 128x64
    I2C address: 0x3C
    SDA: GP2
    SCL: GP3
    I2C peripheral: I2C1

Buttons:
    NEXT:   GP14
    SELECT: GP15
    Both use internal pull-up resistors.


Controls
--------

NEXT short press:
    Move to next menu/submenu item.

SELECT short press:
    Enter selected menu.
    Activate "Turn Off".

SELECT long press (~800 ms):
    Return from Live Data or Settings to Main Menu.

When display is OFF:
    Press either button to wake it.
    The E46 silhouette boot animation is shown before returning
    to the previously active screen.


Boot animation
--------------

Normal startup:
    E46 silhouette reveals from left to right (~1.5 s)
    then remains visible (~1.5 s)
    then the previously saved exact menu is restored.

If the saved state is DISPLAY_OFF:
    The OLED remains blank after reboot.
    The boot animation is shown only after a button wakes it.


Important
---------

Copy your existing sh1106.py driver into:

    /lib/sh1106.py

The application code expects the following import:

    import sh1106
