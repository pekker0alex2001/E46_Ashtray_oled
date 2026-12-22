from machine import I2C, Pin
import sys
import uasyncio as asyncio
import framebuf
import time

from sh1106 import SH1106_I2C

from boot_logo import IMAGE, WIDTH, HEIGHT
from global_variables import SLEEP_TIME_OPTIONS, state
from menu_layout import (MENU)
from debug_log import add_log
from json_handler import save_config

if "/lib/CC1101" in sys.path:
    sys.path.remove("/lib/CC1101")
sys.path.insert(0, "/lib/CC1101")
from CC1101 import send_key

DISPLAY_WIDTH = 128
DISPLAY_HEIGHT = 64
DISPLAY_ADDRESS = 0x3C
GARAGE_FEEDBACK_MS = 1500
garage_feedback_until = None
BRIGHTNESS_CONTRAST = {1: 32, 2: 96, 3: 255}

i2c = I2C(0, scl=Pin(13), sda=Pin(12), freq=400000)
display = SH1106_I2C(
    DISPLAY_WIDTH,
    DISPLAY_HEIGHT,
    i2c,
    addr=DISPLAY_ADDRESS,
)

def set_display_brightness(level):
    display.contrast(BRIGHTNESS_CONTRAST.get(level, BRIGHTNESS_CONTRAST[2]))

def display_boot_logo():
    set_display_brightness(state.brightness_level)
    logo = framebuf.FrameBuffer(
        IMAGE,
        WIDTH,
        HEIGHT,
        framebuf.MONO_VLSB,
    )
    display.fill(0)
    display.blit(logo, 0, 0)
    display.show()

def display_sleep():
    NEXT_LIGHT.value(0)
    SELECT_LIGHT.value(0)
    display.poweron()
    display.fill(0)
    display.show()
    time.sleep_ms(50)
    display.poweroff()

def display_wake():
    display.poweron()

def draw_menu_value(l_text, l_textHeight, l_scale=1):
    if l_textHeight == 40 and l_scale == 1:
        l_scale = 1.5

    l_scale = min(l_scale, DISPLAY_WIDTH / max(1, len(l_text) * 8))
    l_width = int(len(l_text) * 8 * l_scale)
    l_x = max(0, (DISPLAY_WIDTH - l_width) // 2)

    if l_scale == 1:
        display.text(l_text, l_x, l_textHeight, 1)
        return

    l_buffer = bytearray(len(l_text) * 8)
    l_text_frame = framebuf.FrameBuffer(
        l_buffer,
        len(l_text) * 8,
        8,
        framebuf.MONO_VLSB,
    )
    l_text_frame.text(l_text, 0, 0, 1)

    for l_source_y in range(8):
        for l_source_x in range(len(l_text) * 8):
            if l_text_frame.pixel(l_source_x, l_source_y):
                left = int(l_source_x * l_scale)
                top = int(l_source_y * l_scale)
                right = int((l_source_x + 1) * l_scale)
                bottom = int((l_source_y + 1) * l_scale)
                display.fill_rect(l_x + left, l_textHeight + top,
                                  max(1, right - left), max(1, bottom - top), 1)

def draw_menu_bar(l_currentItem, l_MaxItem):
    l_margin = 2
    l_spacing = 2
    l_y = 2
    l_x = 2

    l_width_available = DISPLAY_WIDTH - (l_margin*2) - (l_spacing * (l_MaxItem - 1))

    l_normal_width = l_width_available // l_MaxItem
    l_remainder = l_width_available - (l_normal_width * l_MaxItem)

    for index in range(l_MaxItem):
        l_width = l_normal_width + (1 if index < l_remainder else 0)

        if index==l_currentItem:
            l_height = 7
        else:
            l_height = 4

        display.fill_rect(l_x,l_y,l_width,l_height,1)

        l_x += l_width + l_spacing
 
def _draw_current_screen():
    display.fill(0)

    feedback_active = state.subGhzStatus == 1
    if (not feedback_active and garage_feedback_until is not None and
            time.ticks_diff(garage_feedback_until, time.ticks_ms()) > 0):
        feedback_active = True

    if feedback_active:
        display.rect(8, 12, DISPLAY_WIDTH - 16, DISPLAY_HEIGHT - 24, 1)
        draw_menu_value("Sending garage key", 24)
        draw_menu_value("Please wait...", 40)
        display.show()
        return

    if not state.screen_enabled:
        display.show()
        return

    if state.submenu_number == 0:
        draw_menu_bar(state.mainmenu_number, len(MENU))
        draw_menu_value(MENU[state.mainmenu_number][0], 30)
    else:
        draw_menu_bar(state.submenu_number - 1, len(MENU[state.mainmenu_number]) - 1)
        item = MENU[state.mainmenu_number][state.submenu_number]
        draw_menu_value(item, 15)
        draw_menu_value(_menu_value(item), 40)

    display.show()

def _menu_value(item):
    values = {
        # Live data
        "Oil pressure": "{:.2f} bar".format(state.oil_pressure),
        "AFR": "{:.3f}".format(state.afr),
        "lambda": "{:.3f}".format(state.lambda_value),
        "engine speed": str(state.rpm),
        "vehicle speed": "{:.1f} km/h".format(state.speed),
        "tps": "{:.1f} %".format(state.tps),
        "MAF load": "{:.2f} kg/h".format(state.maf),
        "IAT temp": "{:.1f} c".format(state.iat_temperature),
        "coolant temp": "{:.1f} c".format(state.coolant_temperature),
        "Oil temp": "{:.1f} C".format(state.oil_temperature),
        "igintion advance": "{:.1f} deg".format(state.igition_deg),
        "injection time": "{:.1f} ms".format(state.injection_time),
        "Battery voltage": "{:.2f} V".format(state.battery_voltage),
        "Fuel trim 1": "{:.1f} %".format(state.short_fuel_trim_1),
        "Fuel trim 2": "{:.1f} %".format(state.short_fuel_trim_2),
        "engine load": "{:.2f} mg/s".format(state.engine_load),
        "Ignition": "On" if state.ignition_on else "Off",
        # Settings
        "Turn Off": "Shut down",
        "K-Line": "Enabled" if state.ds2_enabled else "Disabled",
        "Brightness": {
            1: "Low",
            2: "Medium",
            3: "High",
        }.get(state.brightness_level, "Medium"),
        "WiFi Hotspot": "Enabled" if state.wifi_enabled else "Disabled",
        "sleep time": ("Never" if state.sleep_time == 0
                       else "{} s".format(state.sleep_time)),
        # Sub GHZ
        "Garage": {
            1: "Sending...",
            2: "Sent",
            -1: "Send failed",
        }.get(state.subGhzStatus, "Open Garage")
    }

    if item in ("engine speed", "vehicle speed", "tps", "MAF load", "IAT temp",
                "coolant temp", "Oil temp", "igintion advance", "injection time",
                "Battery voltage", "Fuel trim 1", "Fuel trim 2", "engine load"):
        if not state.ds2_enabled:
            return "DS2 disabled"
        if not state.ignition_on:
            return "Locked: no ignition"
        if not state.DS2_inited:
            return "DS2 not inited"
    return values.get(item, "INVALID")

async def _send_garage_key():
    global garage_feedback_until
    garage_feedback_until = time.ticks_add(time.ticks_ms(), GARAGE_FEEDBACK_MS)
    state.subGhzStatus = 1
    add_log("Starting garage key transmission", "cc1101")
    try:
        await send_key()
        state.subGhzStatus = 2
        add_log("Garage key transmission complete", "cc1101")
    except Exception as exc:
        state.subGhzStatus = -1
        add_log("Garage key transmission failed: " + str(exc), "cc1101")

def _start_garage_key():
    if state.subGhzStatus != 1:
        asyncio.create_task(_send_garage_key())

# Next and select buttons, plus their shared illumination ring.
NEXT_BUTTON = Pin(7, Pin.IN, Pin.PULL_DOWN)
SELECT_BUTTON = Pin(8, Pin.IN, Pin.PULL_DOWN)
NEXT_LIGHT = Pin(2, Pin.OUT)
SELECT_LIGHT = Pin(3, Pin.OUT)
LONG_PRESS_MS = 500

def _button_light():
    NEXT_LIGHT.value(0 if state.mainmenu_number == -1 else 1)
    SELECT_LIGHT.value(0 if state.mainmenu_number == -1 else 1)

def _change_menu(next_action=0, select_action=0):
    if not state.screen_enabled:
        state.mainmenu_number = 0
        state.submenu_number = 0
        state.screen_enabled = True
        return

    if next_action == 1:
        if state.submenu_number == 0:
            state.mainmenu_number = (state.mainmenu_number + 1) % len(MENU)
        else:
            state.submenu_number += 1
            if state.submenu_number >= len(MENU[state.mainmenu_number]):
                state.submenu_number = 1
    elif next_action == 2:
        if state.submenu_number == 0:
            state.mainmenu_number = (state.mainmenu_number - 1) % len(MENU)
        else:
            state.submenu_number -= 1
            if state.submenu_number < 1:
                state.submenu_number = len(MENU[state.mainmenu_number]) - 1
    elif select_action == 1:
        if state.submenu_number == 0:
            state.submenu_number = 1
        else:
            item = MENU[state.mainmenu_number][state.submenu_number]
            if item == "Turn Off":
                state.sleep_requested = True
            elif item == "K-Line":
                state.ds2_enabled = not state.ds2_enabled
            elif item == "Brightness":
                state.brightness_level = state.brightness_level % 3 + 1
                set_display_brightness(state.brightness_level)
            elif item == "WiFi Hotspot":
                state.wifi_enabled = not state.wifi_enabled
            elif item == "sleep time":
                try:
                    current_index = SLEEP_TIME_OPTIONS.index(state.sleep_time)
                except ValueError:
                    current_index = -1
                state.sleep_time = SLEEP_TIME_OPTIONS[
                    (current_index + 1) % len(SLEEP_TIME_OPTIONS)
                ]
            elif item == "Garage":
                return "garage"
    elif select_action == 2 and state.submenu_number != 0:
        state.submenu_number = 0
    return None

def _poll_button(button, button_name, button_state):
    pressed = button.value() == 1
    action = 0

    if pressed and not button_state["pressed"]:
        button_state["pressed"] = True
        button_state["start"] = time.ticks_ms()
        button_state["long_handled"] = False
    elif pressed and not button_state["long_handled"]:
        elapsed = time.ticks_diff(time.ticks_ms(), button_state["start"])
        if elapsed >= LONG_PRESS_MS:
            button_state["long_handled"] = True
            action = 2
            add_log(button_name + " long press", "buttons")
    elif not pressed and button_state["pressed"]:
        if not button_state["long_handled"]:
            action = 1
            add_log(button_name + " short press", "buttons")
        button_state["pressed"] = False
        button_state["long_handled"] = False

    return action

async def ui_handler():
    buttons = {
        "next": {"pressed": False, "start": 0, "long_handled": False},
        "select": {"pressed": False, "start": 0, "long_handled": False},
    }
    last_screen_enabled = state.screen_enabled
    next_draw = time.ticks_ms()
    splash_until = None
    both_pressed_since = None
    both_press_handled = False

    while not state.sleep_requested:
        _button_light()
        next_action = _poll_button(NEXT_BUTTON, "Next", buttons["next"])
        select_action = _poll_button(SELECT_BUTTON, "Select", buttons["select"])
        both_pressed = NEXT_BUTTON.value() == 1 and SELECT_BUTTON.value() == 1
        if both_pressed:
            if both_pressed_since is None:
                both_pressed_since = time.ticks_ms()
            # Treat a simultaneous hold as one gesture, not two individual
            # long presses that would also navigate the menu.
            buttons["next"]["long_handled"] = True
            buttons["select"]["long_handled"] = True
            if (not both_press_handled and
                    time.ticks_diff(time.ticks_ms(), both_pressed_since) >= LONG_PRESS_MS):
                both_press_handled = True
                add_log("Both buttons long press", "buttons")
                _start_garage_key()
        else:
            both_pressed_since = None
            both_press_handled = False

        if (next_action or select_action) and not both_pressed:
            action = _change_menu(next_action, select_action)
            if action == "garage":
                _start_garage_key()
            save_config()

        if state.screen_enabled and not last_screen_enabled:
            display_boot_logo()
            splash_until = time.ticks_add(time.ticks_ms(), 2000)
        elif not state.screen_enabled and last_screen_enabled:
            display.fill(0)
            display.show()
            splash_until = None

        last_screen_enabled = state.screen_enabled
        now = time.ticks_ms()
        splash_active = (splash_until is not None and
                         time.ticks_diff(now, splash_until) < 0)
        if not splash_active and time.ticks_diff(now, next_draw) >= 100:
            _draw_current_screen()
            next_draw = now

        await asyncio.sleep_ms(50)
