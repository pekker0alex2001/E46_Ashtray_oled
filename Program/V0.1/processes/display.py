from machine import I2C, Pin
import uasyncio as asyncio

from sh1106 import SH1106_I2C

DISPLAY_WIDTH = 128
DISPLAY_HEIGHT = 64
DISPLAY_ADDRESS = 0x3C


i2c = I2C(1, scl=Pin(3), sda=Pin(2), freq=400000)
display = SH1106_I2C(
    DISPLAY_WIDTH,
    DISPLAY_HEIGHT,
    i2c,
    addr=DISPLAY_ADDRESS,
)

def draw_centered_text(l_text, l_textHeight):
    l_x = max(0, (DISPLAY_WIDTH - (len(l_text) * 8)) // 2)

    display.text(l_text, l_x, l_textHeight, 1)

async def display_handler():
    display.fill(0)

    draw_centered_text("0", 10)

    display.show()

    while True:
        await asyncio.sleep(1)
