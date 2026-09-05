from machine import Pin, I2C
import uasyncio as asyncio
import sh1106
import framebuf
import sys

# Add image folder to Python module search path
if "/images" not in sys.path:
    sys.path.append("/images")

from global_vars import state

from menu import (
    MAIN_MENU,
    LIVE_DATA_MENU,
    SETTINGS_MENU
)

from e46_Silhouette import (
    WIDTH,
    HEIGHT,
    IMAGE
)


# ==========================================
# OLED INITIALIZATION
# ==========================================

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


# ==========================================
# MENU INDICATORS
# ==========================================

def draw_menu_indicators(selected, count):

    gap = 2

    available_width = 128 - gap * (count - 1)
    bar_width = available_width // count

    x = 0

    for i in range(count):

        if i == selected:
            height = 5
            y = 2
        else:
            height = 2
            y = 3

        oled.fill_rect(
            x,
            y,
            bar_width,
            height,
            1
        )

        x += bar_width + gap


# ==========================================
# NORMAL CENTERED TEXT
# ==========================================

def draw_centered_text(text, y):

    text_width = len(text) * 8

    x = (128 - text_width) // 2

    oled.text(
        text,
        x,
        y
    )


# ==========================================
# SCALED TEXT
# ==========================================

def draw_scaled_text(text, x, y, scale=2):

    char_width = 8
    char_height = 8

    width = len(text) * char_width
    height = char_height

    buffer = bytearray(
        width * height // 8
    )

    fb = framebuf.FrameBuffer(
        buffer,
        width,
        height,
        framebuf.MONO_HLSB
    )

    fb.fill(0)

    fb.text(
        text,
        0,
        0,
        1
    )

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


# ==========================================
# CENTERED SCALED TEXT
# ==========================================

def draw_centered_scaled_text(
    text,
    y,
    scale=2
):

    text_width = len(text) * 8 * scale

    x = (128 - text_width) // 2

    draw_scaled_text(
        text,
        x,
        y,
        scale
    )


# ==========================================
# DRAW MAIN MENU
# ==========================================

def draw_main_menu():

    draw_menu_indicators(
        state.menu_index,
        len(MAIN_MENU)
    )

    menu_name = MAIN_MENU[
        state.menu_index
    ]

    draw_centered_text(
        menu_name,
        30
    )


# ==========================================
# DRAW LIVE DATA
# ==========================================

def draw_live_data():

    draw_menu_indicators(
        state.live_data_index,
        len(LIVE_DATA_MENU)
    )

    submenu_name = LIVE_DATA_MENU[
        state.live_data_index
    ]

    draw_centered_text(
        submenu_name,
        16
    )


    # --------------------------------------
    # GET CORRESPONDING VALUE
    # --------------------------------------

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


    # --------------------------------------
    # DRAW LARGE VALUE
    # --------------------------------------

    draw_centered_scaled_text(
        value_text,
        34,
        scale=2
    )


# ==========================================
# DRAW SETTINGS MENU
# ==========================================

def draw_settings_menu():

    draw_menu_indicators(
        state.settings_index,
        len(SETTINGS_MENU)
    )

    menu_name = SETTINGS_MENU[
        state.settings_index
    ]

    draw_centered_text(
        menu_name,
        30
    )


# ==========================================
# DRAW SILHOUETTE
# ==========================================

def draw_silhouette(reveal_width=128):

    # Create framebuffer from image data
    image_fb = framebuf.FrameBuffer(
        IMAGE,
        WIDTH,
        HEIGHT,
        framebuf.MONO_VLSB
    )


    # Draw only part of the image.
    #
    # This creates the left-to-right reveal
    # animation.

    for x in range(reveal_width):

        for y in range(HEIGHT):

            if image_fb.pixel(x, y):

                oled.pixel(
                    x,
                    y,
                    1
                )


# ==========================================
# BOOT ANIMATION
# ==========================================

async def play_boot_animation():

    # --------------------------------------
    # PHASE 1
    # REVEAL SILHOUETTE
    # --------------------------------------

    reveal_frames = 32

    reveal_time = 1000

    frame_delay = reveal_time // reveal_frames


    for frame in range(reveal_frames):

        oled.fill(0)


        reveal_width = int(
            (frame + 1)
            * WIDTH
            / reveal_frames
        )


        draw_silhouette(
            reveal_width
        )


        oled.show()

        await asyncio.sleep_ms(
            frame_delay
        )


    # --------------------------------------
    # PHASE 2
    # HOLD COMPLETE IMAGE
    # --------------------------------------

    oled.fill(0)

    draw_silhouette(
        WIDTH
    )

    oled.show()

    await asyncio.sleep_ms(2000)


    # --------------------------------------
    # ANIMATION FINISHED
    # --------------------------------------

    state.boot_animation = False


# ==========================================
# DISPLAY TASK
# ==========================================

async def display_task():

    while True:


        # =====================================
        # BOOT / WAKE ANIMATION
        # =====================================

        if state.boot_animation:

            await play_boot_animation()

            continue


        # =====================================
        # NORMAL DISPLAY
        # =====================================

        oled.fill(0)


        # -------------------------------------
        # DISPLAY OFF
        # -------------------------------------

        if state.current_menu == "DISPLAY_OFF":

            pass


        # -------------------------------------
        # MAIN MENU
        # -------------------------------------

        elif state.current_menu == "MAIN":

            draw_main_menu()


        # -------------------------------------
        # LIVE DATA
        # -------------------------------------

        elif state.current_menu == "LIVE_DATA":

            draw_live_data()


        # -------------------------------------
        # SETTINGS
        # -------------------------------------

        elif state.current_menu == "SETTINGS":

            draw_settings_menu()


        # =====================================
        # UPDATE OLED
        # =====================================

        oled.show()

        await asyncio.sleep_ms(50)