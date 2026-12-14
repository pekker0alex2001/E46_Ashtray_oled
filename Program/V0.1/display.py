import sys
from machine import I2C, Pin
import uasyncio as asyncio
import framebuf
import time

from sh1106 import SH1106_I2C

from boot_logo import IMAGE, WIDTH, HEIGHT
from global_variables import state
from menu_layout import (MENU)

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

def display_boot_logo():
    logo = framebuf.FrameBuffer(
        IMAGE,
        WIDTH,
        HEIGHT,
        framebuf.MONO_VLSB,
    )
    display.fill(0)
    display.blit(logo, 0, 0)
    display.show()

def draw_menu_value(l_text, l_textHeight, l_scale=1):
    if l_textHeight == 40 and l_scale == 1:
        l_scale = 1.5

    # Keep enlarged values within the display, including status messages.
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
                l_left = int(l_source_x * l_scale)
                l_top = int(l_source_y * l_scale)
                l_right = int((l_source_x + 1) * l_scale)
                l_bottom = int((l_source_y + 1) * l_scale)
                display.fill_rect(
                    l_x + l_left,
                    l_textHeight + l_top,
                    max(1, l_right - l_left),
                    max(1, l_bottom - l_top),
                    1,
                )

def draw_menu_bar(l_currentItem, l_MaxItem):
    l_margin = 2
    l_spacing = 2
    l_y = 2
    l_x = 2

    l_width_available = DISPLAY_WIDTH - (l_margin*2) - (l_spacing * (l_MaxItem - 1))

    l_normal_width = l_width_available // l_MaxItem
    l_remainer = l_width_available - (l_normal_width * l_MaxItem)

    for index in range(l_MaxItem):
        # Spread leftover pixels across the bars so the final bar does not
        # become noticeably wider than the others.
        l_width = l_normal_width + (1 if index < l_remainer else 0)

        if index==l_currentItem:
            l_height = 4
        else:
            l_height = 2

        display.fill_rect(l_x,l_y,l_width,l_height,1)

        l_x += l_width + l_spacing

async def display_handler():
    last_screen_enabled = False
    while True:
        
        display.fill(0) # Reset screen buffer

        if state.screen_enabled and last_screen_enabled: # check if the screen is enabled

            # Draw menu bar at the top of the screen
            if (state.submenu_number == 0): # Main menu
                draw_menu_bar(state.mainmenu_number, len(MENU))
            else:
                draw_menu_bar(state.submenu_number-1, len(MENU[state.mainmenu_number])-1)
            

            # Draw menu name
            if (state.submenu_number == 0): # Main menu
                draw_menu_value(MENU[state.mainmenu_number][0], 30, l_scale=1)
            else:
                draw_menu_value(MENU[state.mainmenu_number][state.submenu_number], 15, l_scale=1)
            

            # Draw menu value
            if (state.submenu_number != 0):
                # Live data
                if MENU[state.mainmenu_number][state.submenu_number] == f"Oil pressure":
                    draw_menu_value("{:.1f} bar".format(state.oil_pressure), 40, l_scale=1)
                
                elif MENU[state.mainmenu_number][state.submenu_number] == f"AFR":
                    draw_menu_value("{:.1f}".format(state.afr), 40, l_scale=1)

                elif MENU[state.mainmenu_number][state.submenu_number] == f"lambda":
                    draw_menu_value("{:.1f}".format(state.lambda_value), 40, l_scale=1)
                
                elif MENU[state.mainmenu_number][state.submenu_number] == f"engine speed":
                    if state.ds2_enabled:
                        if state.DS2_inited:
                            draw_menu_value(str(state.rpm), 40, l_scale=1)
                        else:
                            draw_menu_value("DS2 not inited", 40, l_scale=1)
                    else:
                        draw_menu_value("DS2 disabled", 40, l_scale=1)
                
                elif MENU[state.mainmenu_number][state.submenu_number] == f"vehicle speed":
                    if state.ds2_enabled:
                        if state.DS2_inited:
                            draw_menu_value("{:.1f} km/h".format(state.speed), 40, l_scale=1)
                        else:
                            draw_menu_value("DS2 not inited", 40, l_scale=1)
                    else:
                        draw_menu_value("DS2 disabled", 40, l_scale=1)
                
                elif MENU[state.mainmenu_number][state.submenu_number] == f"tps":
                    if state.ds2_enabled:
                        if state.DS2_inited:
                            draw_menu_value("{:.1f} %".format(state.tps), 40, l_scale=1)
                        else:
                            draw_menu_value("DS2 not inited", 40, l_scale=1)
                    else:
                        draw_menu_value("DS2 disabled", 40, l_scale=1)
                
                elif MENU[state.mainmenu_number][state.submenu_number] == f"MAF load":
                    if state.ds2_enabled:
                        if state.DS2_inited:
                            draw_menu_value("{:.1f} kg/h".format(state.maf), 40, l_scale=1)
                        else:
                            draw_menu_value("DS2 not inited", 40, l_scale=1)
                    else:
                        draw_menu_value("DS2 disabled", 40, l_scale=1)
                
                elif MENU[state.mainmenu_number][state.submenu_number] == f"IAT temp":
                    if state.ds2_enabled:
                        if state.DS2_inited:
                            draw_menu_value("{:.1f} c".format(state.iat_temperature), 40, l_scale=1)
                        else:
                            draw_menu_value("DS2 not inited", 40, l_scale=1)
                    else:
                        draw_menu_value("DS2 disabled", 40, l_scale=1)
                
                elif MENU[state.mainmenu_number][state.submenu_number] == f"coolant temp":
                    if state.ds2_enabled:
                        if state.DS2_inited:
                            draw_menu_value("{:.1f} c".format(state.coolant_temperature), 40, l_scale=1)
                        else:
                            draw_menu_value("DS2 not inited", 40, l_scale=1)
                    else:
                        draw_menu_value("DS2 disabled", 40, l_scale=1)
                
                elif MENU[state.mainmenu_number][state.submenu_number] == f"Oil temp":
                    if state.ds2_enabled:
                        if state.DS2_inited:
                            draw_menu_value("{:.1f} C".format(state.oil_temperature), 40, l_scale=1)
                        else:
                            draw_menu_value("DS2 not inited", 40, l_scale=1)
                    else:
                        draw_menu_value("DS2 disabled", 40, l_scale=1)
                
                elif MENU[state.mainmenu_number][state.submenu_number] == f"igintion advance":
                    if state.ds2_enabled:
                        if state.DS2_inited:
                            draw_menu_value("{:.1f} deg".format(state.igition_deg), 40, l_scale=1)
                        else:
                            draw_menu_value("DS2 not inited", 40, l_scale=1)
                    else:
                        draw_menu_value("DS2 disabled", 40, l_scale=1)
                
                elif MENU[state.mainmenu_number][state.submenu_number] == f"injection time":
                    if state.ds2_enabled:
                        if state.DS2_inited:
                            draw_menu_value("{:.1f} ms".format(state.injection_time), 40, l_scale=1)
                        else:
                            draw_menu_value("DS2 not inited", 40, l_scale=1)
                    else:
                        draw_menu_value("DS2 disabled", 40, l_scale=1)
                
                elif MENU[state.mainmenu_number][state.submenu_number] == f"Battery voltage":
                    if state.ds2_enabled:
                        if state.DS2_inited:
                            draw_menu_value("{:.1f} V".format(state.battery_voltage), 40, l_scale=1)
                        else:
                            draw_menu_value("DS2 not inited", 40, l_scale=1)
                    else:
                        draw_menu_value("DS2 disabled", 40, l_scale=1)
                
                elif MENU[state.mainmenu_number][state.submenu_number] == f"Fuel trim 1":
                    if state.ds2_enabled:
                        if state.DS2_inited:
                            draw_menu_value("{:.1f} %".format(state.short_fuel_trim_1), 40, l_scale=1)
                        else:
                            draw_menu_value("DS2 not inited", 40, l_scale=1)
                    else:
                        draw_menu_value("DS2 disabled", 40, l_scale=1)
                
                elif MENU[state.mainmenu_number][state.submenu_number] == f"Fuel trim 2":
                    if state.ds2_enabled:
                        if state.DS2_inited:
                            draw_menu_value("{:.1f} %".format(state.short_fuel_trim_2), 40, l_scale=1)
                        else:
                            draw_menu_value("DS2 not inited", 40, l_scale=1)
                    else:
                        draw_menu_value("DS2 disabled", 40, l_scale=1)
                
                elif MENU[state.mainmenu_number][state.submenu_number] == f"engine load":
                    if state.ds2_enabled:
                        if state.DS2_inited:
                            draw_menu_value("{:.1f} mg/s".format(state.engine_load), 40, l_scale=1)
                        else:
                            draw_menu_value("DS2 not inited", 40, l_scale=1)
                    else:
                        draw_menu_value("DS2 disabled", 40, l_scale=1)
                
                # Settings
                elif MENU[state.mainmenu_number][state.submenu_number] == f"Turn Off":
                    draw_menu_value(f"Shut down", 40, l_scale=1)
                elif MENU[state.mainmenu_number][state.submenu_number] == f"K-Line":
                    if state.ds2_enabled:
                        draw_menu_value(f"Enabled", 40, l_scale=1)
                    else:
                        draw_menu_value(f"Disabled", 40, l_scale=1)
                elif MENU[state.mainmenu_number][state.submenu_number] == f"Brightness":
                    draw_menu_value(str(state.brightness_level), 40, l_scale=1)
                elif MENU[state.mainmenu_number][state.submenu_number] == f"WiFi Hotspot":
                    if state.wifi_enabled:
                        draw_menu_value(f"Enabled", 40, l_scale=1)
                    else:
                        draw_menu_value(f"Disabled", 40, l_scale=1)

                else:
                    # Invalid state ERROR
                    draw_menu_value(f"INVALID", 40, l_scale=1)

        elif state.screen_enabled and not last_screen_enabled: # Screen has just been enabled
            display_boot_logo()
            await asyncio.sleep_ms(2000)

            last_screen_enabled = state.screen_enabled

        elif not state.screen_enabled and last_screen_enabled: # screen has just been diasbled
            last_screen_enabled = state.screen_enabled

        display.show()

        await asyncio.sleep_ms(100)
