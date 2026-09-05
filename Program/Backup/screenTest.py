import sys
sys.path.append("/images")

from machine import Pin, I2C
import framebuf
import sh1106
from e46_Silhouette import IMAGE, WIDTH, HEIGHT

# I2C configuration
# SDA = GP2
# SCL = GP3
i2c = I2C(
    1,
    sda=Pin(2),
    scl=Pin(3),
    freq=100000
)

print("I2C:", [hex(x) for x in i2c.scan()])

# Initialize OLED
oled = sh1106.SH1106_I2C(
    128,
    64,
    i2c,
    addr=0x3C
)

# Convert image data into a framebuffer
image_fb = framebuf.FrameBuffer(
    IMAGE,
    WIDTH,
    HEIGHT,
    framebuf.MONO_VLSB
)

# Display image
oled.fill(0)
oled.blit(image_fb, 0, 0)
oled.show()