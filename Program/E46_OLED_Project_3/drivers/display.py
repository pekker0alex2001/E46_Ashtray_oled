from machine import Pin, I2C
import uasyncio as asyncio
import framebuf
import sys

from global_vars import state
from menu import MAIN_MENU, LIVE_DATA_MENU, SETTINGS_MENU, BRIGHTNESS_LEVELS
from sh1106 import SH1106_I2C

# Make the project image folder importable.
if "/images" not in sys.path:
    sys.path.append("/images")

from e46_Silhouette import IMAGE, WIDTH as IMAGE_WIDTH, HEIGHT as IMAGE_HEIGHT


# ============================================================
# OLED CONFIGURATION
# ============================================================

OLED_WIDTH = 128
OLED_HEIGHT = 64

# Project wiring
OLED_SDA_PIN = 2
OLED_SCL_PIN = 3
OLED_ADDRESS = 0x3C

i2c = I2C(
    1,
    sda=Pin(OLED_SDA_PIN),
    scl=Pin(OLED_SCL_PIN),
    freq=400000,
)

oled = SH1106_I2C(
    OLED_WIDTH,
    OLED_HEIGHT,
    i2c,
    addr=OLED_ADDRESS,
)


# ============================================================
# BRIGHTNESS
# ============================================================

BRIGHTNESS_VALUES = [
    40,     # Low
    128,    # Medium
    255,    # High
]


def set_brightness(index):
    index = max(0, min(index, len(BRIGHTNESS_VALUES) - 1))

    oled.write_cmd(0x81)
    oled.write_cmd(BRIGHTNESS_VALUES[index])


# ============================================================
# TEXT DRAWING
# ============================================================

def draw_centered_text(text, y):
    """Draw standard MicroPython 8x8 text centered horizontally."""
    text_width = len(text) * 8
    x = max(0, (OLED_WIDTH - text_width) // 2)

    oled.text(text, x, y, 1)


def draw_scaled_text(text, y, scale=2):
    """
    Draw enlarged text.

    This is intentionally only used for LIVE DATA VALUES.
    All other text in the UI uses the standard 8x8 font.
    """
    text_width = len(text) * 8 * scale
    x_start = (OLED_WIDTH - text_width) // 2

    # If a value is exceptionally long, use a smaller scale,
    # but never change the font size of menu text.
    if text_width > OLED_WIDTH:
        scale = 1
        text_width = len(text) * 8
        x_start = max(0, (OLED_WIDTH - text_width) // 2)

    for char_index, char in enumerate(text):
        buffer = bytearray(8)

        fb = framebuf.FrameBuffer(
            buffer,
            8,
            8,
            framebuf.MONO_VLSB,
        )

        fb.fill(0)
        fb.text(char, 0, 0, 1)

        char_x = x_start + char_index * 8 * scale

        for py in range(8):
            for px in range(8):
                if fb.pixel(px, py):
                    oled.fill_rect(
                        char_x + px * scale,
                        y + py * scale,
                        scale,
                        scale,
                        1,
                    )


# ============================================================
# MENU INDICATORS
# ============================================================

def draw_menu_indicators(selected_index, menu_count):
    """
    Draw horizontal menu bars across the full display width.

    All bars fill the available width.
    The currently selected item is thicker.
    """
    margin = 2
    spacing = 2
    y = 2

    available_width = (
        OLED_WIDTH
        - (margin * 2)
        - (spacing * (menu_count - 1))
    )

    normal_width = available_width // menu_count
    remainder = available_width - (normal_width * menu_count)

    x = margin

    for index in range(menu_count):
        width = normal_width

        if index == menu_count - 1:
            width += remainder

        height = 4 if index == selected_index else 2

        oled.fill_rect(
            x,
            y,
            width,
            height,
            1,
        )

        x += width + spacing


# ============================================================
# MAIN MENU
# ============================================================

def draw_main_menu():
    draw_menu_indicators(
        state.menu_index,
        len(MAIN_MENU),
    )

    menu_name = MAIN_MENU[state.menu_index]

    # Main menu text is always standard 8x8.
    draw_centered_text(
        menu_name,
        30,
    )


# ============================================================
# LIVE DATA
# ============================================================

def get_live_value(parameter):
    if parameter == "Oil pressure":
        return "{:.2f} bar".format(
            state.oil_pressure
        )

    if parameter == "Oil temperature":
        return "{:.1f} C".format(
            state.oil_temperature
        )

    if parameter == "AFR":
        return "{:.1f}".format(
            state.afr
        )

    if parameter == "RPM":
        return "{} rpm".format(
            int(state.rpm)
        )

    if parameter == "Battery voltage":
        return "{:.2f} V".format(
            state.battery_voltage
        )

    return "--"


def draw_live_data():
    draw_menu_indicators(
        state.live_data_index,
        len(LIVE_DATA_MENU),
    )

    parameter = LIVE_DATA_MENU[state.live_data_index]
    value = get_live_value(parameter)

    # Parameter name: standard 8x8 font.
    draw_centered_text(
        parameter,
        17,
    )

    # Live data value: enlarged.
    draw_scaled_text(
        value,
        35,
        2,
    )


# ============================================================
# SETTINGS
# ============================================================

def draw_settings_menu():
    draw_menu_indicators(
        state.settings_index,
        len(SETTINGS_MENU),
    )

    selected = SETTINGS_MENU[state.settings_index]

    # All settings text is standard 8x8.
    if selected == "Turn Off":
        draw_centered_text(
            "Turn Off",
            30,
        )

    elif selected == "K-Line":
        draw_centered_text(
            "K-Line",
            21,
        )

        status = (
            "ON"
            if state.kline_enabled
            else "OFF"
        )

        draw_centered_text(
            status,
            39,
        )

    elif selected == "Brightness":
        draw_centered_text(
            "Brightness",
            21,
        )

        level = BRIGHTNESS_LEVELS[
            state.brightness_index
        ]

        draw_centered_text(
            level,
            39,
        )


# ============================================================
# BOOT SCREEN
# ============================================================

# Create a framebuffer from the exact E46 silhouette image.
boot_framebuffer = framebuf.FrameBuffer(
    IMAGE,
    IMAGE_WIDTH,
    IMAGE_HEIGHT,
    framebuf.MONO_VLSB,
)


def draw_boot_screen():
    """Display the E46 silhouette boot image for three seconds."""
    oled.fill(0)

    oled.blit(
        boot_framebuffer,
        0,
        0,
    )

    oled.show()


# ============================================================
# DISPLAY TASK
# ============================================================

async def display_task():
    set_brightness(
        state.brightness_index
    )

    while True:

        # Display-off mode.
        if state.display_off:
            oled.fill(0)
            oled.show()

            await asyncio.sleep_ms(100)
            continue

        # Boot screen.
        if state.boot_screen:
            draw_boot_screen()

            await asyncio.sleep(3)

            state.boot_screen = False
            state.input_locked = True

            continue

        oled.fill(0)

        if state.current_menu == "MAIN":
            draw_main_menu()

        elif state.current_menu == "LIVE_DATA":
            draw_live_data()

        elif state.current_menu == "SETTINGS":
            draw_settings_menu()

        oled.show()

        await asyncio.sleep_ms(50)
