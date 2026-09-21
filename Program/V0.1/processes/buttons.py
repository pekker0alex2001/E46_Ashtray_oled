from machine import Pin
import uasyncio as asyncio
import utime
from global_variables import state
from json_handler import save_config
from menu_layout import (MAIN_MENU,LIVE_DATA_MENU,SETTINGS_MENU)
from debug import debugger

# Next menu button next to the screen
NEXT_BUTTON = Pin(14,Pin.IN,Pin.PULL_UP)

# Enter/Select button next to the screen
SELECT_BUTTON = Pin(15,Pin.IN,Pin.PULL_UP)

# Light ring controll on the buttons 
BUTTON_LIGHTS = Pin(16,Pin.OUT)

debounce_time = 50 # ms
longpress_duration = 800 # ms

# State saving function
def save_state():
    # Save the current state to global variables,
    # and save to configuration json file.

    state.config["navigation"] = {
        "current_mainmenu_number": state.current_mainmenu_number,
        "current_submenu_number": state.current_submenu_number,
    }

    state.config["system"] = {
        "brightness_level": state.brightness_level,
        "kline_enabled": state.kline_enabled,
        "wifi_enabled": state.wifi_enabled,
    }

    save_config()

# Button light ring handling
def button_lights():
    # If the screen has data displayed on it turn on the button lights
    # otherwise turn them off.
    if not (state.current_mainmenu_number == 0 or state.current_submenu_number == -1):
        BUTTON_LIGHTS.value(1)
    else:
        BUTTON_LIGHTS.value(0)

# Modify the menu variables according to the button presses
def handle_button_presses(l_next_short_press=False, l_next_long_press=False, l_select_short_press=False, l_select_long_press=False):

    # Handle button press if system is in sleep mode
    if state.current_mainmenu_number == -2:
        if l_next_short_press or l_next_long_press or l_select_short_press or l_select_long_press:
            state.current_mainmenu_number = -1

    # Handle long select press (skip back to main menu)
    if l_select_long_press:
        state.current_submenu_number = -1

    # Handle button presses if system is in the main menu screen
    elif state.current_submenu_number == -1:
        if l_next_short_press:
            if state.current_mainmenu_number < len(MAIN_MENU) - 1:
                state.current_mainmenu_number += 1
            else:
                state.current_mainmenu_number = 0
        elif l_next_long_press:
            if state.current_mainmenu_number > 0:
                state.current_mainmenu_number -= 1
            else:
                state.current_mainmenu_number = len(MAIN_MENU) - 1
    
    # Handle button presses in live data submenu
    if state.current_mainmenu_name == "Live Data" and state.current_submenu_number != -1:
        if l_next_short_press:
            if state.current_submenu_number < len(LIVE_DATA_MENU) - 1:
                state.current_submenu_number += 1
            else:
                state.current_submenu_number = 0
        elif l_next_long_press:
            if state.current_submenu_number > 0:
                state.current_submenu_number -= 1
            else:
                state.current_submenu_number = len(LIVE_DATA_MENU) - 1

    # Handle button presses in settings submenu
    if state.current_mainmenu_name == "Settings" and state.current_submenu_number != -1:
        if l_next_short_press:
            if state.current_submenu_number < len(SETTINGS_MENU) - 1:
                state.current_submenu_number += 1
            else:
                state.current_submenu_number = 0
        elif l_next_long_press:
            if state.current_submenu_number > 0:
                state.current_submenu_number -= 1
            else:
                state.current_submenu_number = len(SETTINGS_MENU) - 1
        elif l_select_short_press:
            # Sleep mode
            if state.current_submenu_name == "Turn Off":
                state.current_mainmenu_number = -2
            # K-line switch
            elif state.current_submenu_name == "K-Line":
                state.kline_enabled = not state.kline_enabled
            # Brightness level
            elif state.current_submenu_name == "Brightness":
                if state.brightness_level < 3:
                    state.brightness_level += 1
                else:
                    state.brightness_level = 1
            # WiFi Hotspot
            elif state.current_submenu_name == "WiFi Hotspot":
                state.wifi_enabled = not state.wifi_enabled

    if l_next_short_press or l_next_long_press or l_select_short_press or l_select_long_press:
        save_state() # Save the new parameters
        debugger() # Print debug data to console
        
async def button_press_handler():
    # Handle short and long pressed fo both next and select buttons

    # Reset tracking variables
    next_button_State = 0
    last_next_button_state = 0
    last_next_debounce_time = 0
    next_press_start_time = 0

    select_button_State = 0
    last_select_button_state = 0
    last_select_debounce_time = 0
    select_press_start_time = 0

    while True:

        current_time = utime.ticks_ms()

        # Reset output flags
        next_short_press = False
        next_long_press = False
    
        select_short_press = False
        select_long_press = False

        next_button_reading = NEXT_BUTTON.value()
        select_button_reading = SELECT_BUTTON.value()

        # Check if the boot screen is currently displaying the boot logo.
        # If so do not handle any button presses.
        if state.current_mainmenu_number != 0:

            # Next button handling
            if next_button_reading != last_next_button_state:
                last_next_debounce_time = current_time
                last_next_button_state = next_button_reading

            if utime.ticks_diff(current_time, last_next_debounce_time) > debounce_time:
                if next_button_reading == 1 and next_button_State == 0:
                    next_button_State = 1
                    next_press_start_time = current_time

                elif next_button_reading == 0 and next_button_State == 1:
                    next_button_State = 0
                    next_press_duration = utime.ticks_diff(current_time, next_press_start_time)

                    if next_press_duration < longpress_duration:
                        next_short_press = True
                    else:
                        next_long_press = True

            # Select button handling
            if select_button_reading != last_select_button_state:
                last_select_debounce_time = current_time
                last_select_button_state = select_button_reading
            
            if utime.ticks_diff(current_time, last_select_debounce_time) > debounce_time:
                if select_button_reading == 1 and select_button_State == 0:
                    select_button_State = 1
                    select_press_start_time = current_time
            
                elif select_button_reading == 0 and select_button_State == 1:
                    select_button_State = 0
                    select_press_duration = utime.ticks_diff(current_time, select_press_start_time)
            
                    if select_press_duration < longpress_duration:
                        select_short_press = True
                    else:
                        select_long_press = True

        handle_button_presses(next_short_press, next_long_press, select_short_press, select_long_press)
        button_lights()

    await asyncio.sleep_ms(20)                  