from machine import Pin, I2C
import uasyncio as asyncio
import framebuf
import sys

# Make the image module available.
if "/images" not in sys.path:
    sys.path.append("/images")

import sh1106

from global_vars import state
from menu import MAIN_MENU, LIVE_DATA_MENU, SETTINGS_MENU
from e46_Silhouette import WIDTH, HEIGHT, IMAGE


# =================================================
# OLED CONFIGURATION
# =================================================

# Raspberry Pi Pico I2C1:
# SDA = GP2
# SCL = GP3
i2c = I2C(
    1,
    sda=Pin(2),
    scl=Pin(3),
    freq=100000
)

oled = sh1106.SH1106_I2C(
    128,
    64,
    i2c,
    addr=0x3C
)


# =================================================
# MENU INDICATORS
# =================================================

def draw_menu_indicators(selected, count):

    gap = 2

    # Selected item is wider.
    extra_width = 8

    normal_total = 128 - gap * (count - 1) - extra_width
    normal_width = normal_total // count

    x = 0

    for i in range(count):

        width = normal_width

        if i == selected:
            width += extra_width
            height = 5
            y = 2
        else:
            height = 2
            y = 3

        oled.fill_rect(
            x,
            y,
            width,
            height,
            1
        )

        x += width + gap


# =================================================
# TEXT HELPERS
# =================================================

def draw_centered_text(text, y):

    width = len(text) * 8
    x = (128 - width) // 2

    oled.text(text, x, y)


def draw_scaled_text(text, x, y, scale=2):

    char_width = 8
    char_height = 8

    width = len(text) * char_width
    height = char_height

    buffer = bytearray(
        ((width + 7) // 8) * height
    )

    fb = framebuf.FrameBuffer(
        buffer,
        width,
        height,
        framebuf.MONO_HLSB
    )

    fb.fill(0)
    fb.text(text, 0, 0, 1)

    for py in range(height):
        for px in range(width):

            if fb.pixel(px, py):
                oled.fill_rect(
                    x + px * scale,
                    y + py * scale,
                    scale,
                    scale,
                    1
                )


def draw_centered_scaled_text(
    text,
    y,
    scale=2
):

    width = len(text) * 8 * scale

    # If the value is too wide, automatically
    # fall back to normal-sized text.
    if width > 128:
        draw_centered_text(text, y)
        return

    x = (128 - width) // 2

    draw_scaled_text(
        text,
        x,
        y,
        scale
    )


# =================================================
# MAIN MENU
# =================================================

def draw_main_menu():

    draw_menu_indicators(
        state.menu_index,
        len(MAIN_MENU)
    )

    draw_centered_text(
        MAIN_MENU[state.menu_index],
        30
    )


# =================================================
# LIVE DATA
# =================================================

def draw_live_data():

    draw_menu_indicators(
        state.live_data_index,
        len(LIVE_DATA_MENU)
    )

    draw_centered_text(
        LIVE_DATA_MENU[state.live_data_index],
        16
    )

    if state.live_data_index == 0:
        value_text = "{:.2f} bar".format(
            state.oil_pressure
        )

    elif state.live_data_index == 1:
        value_text = "{:.1f} C".format(
            state.oil_temperature
        )

    elif state.live_data_index == 2:
        value_text = "{:.1f}".format(
            state.afr
        )

    elif state.live_data_index == 3:
        value_text = "{} RPM".format(
            state.rpm
        )

    else:
        value_text = "ERROR"

    draw_centered_scaled_text(
        value_text,
        36,
        scale=2
    )


# =================================================
# SETTINGS
# =================================================

def draw_settings_menu():

    draw_menu_indicators(
        state.settings_index,
        len(SETTINGS_MENU)
    )

    draw_centered_text(
        SETTINGS_MENU[state.settings_index],
        30
    )


# =================================================
# E46 SILHOUETTE BOOT ANIMATION
# =================================================

# Source image framebuffer.
image_fb = framebuf.FrameBuffer(
    IMAGE,
    WIDTH,
    HEIGHT,
    framebuf.MONO_VLSB
)

# Temporary framebuffer used for the reveal effect.
animation_buffer = bytearray(
    WIDTH * HEIGHT // 8
)

animation_fb = framebuf.FrameBuffer(
    animation_buffer,
    WIDTH,
    HEIGHT,
    framebuf.MONO_VLSB
)


def draw_silhouette(reveal_width):

    # Clear the temporary frame.
    animation_fb.fill(0)

    # Copy complete vertical columns from the source
    # framebuffer into the animation framebuffer.
    for x in range(reveal_width):
        for page in range(HEIGHT // 8):
            offset = x + page * WIDTH
            animation_buffer[offset] = IMAGE[offset]

    # Draw the partially revealed image.
    oled.blit(
        animation_fb,
        0,
        0
    )


async def play_boot_animation():

    # Total animation duration: approximately 3 seconds.
    reveal_frames = 24
    reveal_duration = 1500
    hold_duration = 1500

    frame_delay = reveal_duration // reveal_frames

    # Left-to-right reveal.
    for frame in range(reveal_frames):

        oled.fill(0)

        reveal_width = (
            (frame + 1) * WIDTH
        ) // reveal_frames

        draw_silhouette(
            reveal_width
        )

        oled.show()

        await asyncio.sleep_ms(
            frame_delay
        )


    # Hold complete silhouette.
    oled.fill(0)

    draw_silhouette(WIDTH)

    oled.show()

    await asyncio.sleep_ms(
        hold_duration
    )

    state.boot_animation = False

    # Require released buttons before navigation resumes.
    state.input_locked = True


# =================================================
# DISPLAY TASK
# =================================================

async def display_task():

    while True:

        # Boot / wake animation.
        if state.boot_animation:
            await play_boot_animation()
            continue


        oled.fill(0)


        if state.current_menu == "DISPLAY_OFF":

            # Keep the OLED blank.
            pass


        elif state.current_menu == "MAIN":

            draw_main_menu()


        elif state.current_menu == "LIVE_DATA":

            draw_live_data()


        elif state.current_menu == "SETTINGS":

            draw_settings_menu()


        oled.show()

        await asyncio.sleep_ms(50)
