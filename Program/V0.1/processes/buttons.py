from machine import Pin
import uasyncio as asyncio
import time
from global_variables import state
from menu_layout import (MENU)
from json_handler import save_config

# Next menu button next to the screen
NEXT_BUTTON = Pin(14,Pin.IN,Pin.PULL_UP)

# Enter/Select button next to the screen
SELECT_BUTTON = Pin(15,Pin.IN,Pin.PULL_UP)

# Light ring controll on the buttons 
BUTTON_LIGHTS = Pin(16,Pin.OUT)

longpress_time = 500 # ms

last_Next_State = False
last_Select_State = False

def button_light():
    if state.mainmenu_number == -1:
        BUTTON_LIGHTS.value(0)
    else:
        BUTTON_LIGHTS.value(1)

def change_menu(NextState, SelectState):

    if state.screen_enabled == False:
        state.mainmenu_number = 0
        state.submenu_number = 0
        state.screen_enabled = True
    
    elif NextState == 1: # Short press
        if state.submenu_number == 0: # In main menu
            if state.mainmenu_number < len(MENU)-1:
                state.mainmenu_number += 1
            else:
                state.mainmenu_number = 0
        else:
            if state.submenu_number < len(MENU[state.mainmenu_number]) - 1:
                state.submenu_number += 1
            else:
                state.submenu_number = 1

    elif NextState == 2: # Long press
        if state.submenu_number == 0: # In main menu
            if state.mainmenu_number > 0:
                state.mainmenu_number -= 1
            else:
                state.mainmenu_number = len(MENU) - 1
        else:
            if state.submenu_number > 1:
                state.submenu_number -= 1
            else:
                state.submenu_number = len(MENU[state.mainmenu_number]) - 1
    
    elif SelectState == 1: # short press
        if state.submenu_number == 0:
            state.submenu_number = 1

        elif MENU[state.mainmenu_number][state.submenu_number] == f"Turn Off":
            state.screen_enabled = False
        
        elif MENU[state.mainmenu_number][state.submenu_number] == f"K-Line":
            state.kline_enabled = not state.kline_enabled
            
        elif MENU[state.mainmenu_number][state.submenu_number] == f"Brightness":
            if state.brightness_level < 3:
                state.brightness_level += 1
            else:
                state.brightness_level = 1
        
        elif MENU[state.mainmenu_number][state.submenu_number] == f"WiFi Hotspot":
            state.wifi_enabled = not state.wifi_enabled
        
    elif SelectState == 2: # long press
        if state.submenu_number != 0:
            state.submenu_number = 0

async def button_handler():
    last_Next_State = False
    last_Select_State = False
    
    while True:
        # Update button lights
        button_light()
        
        # Load next button state
        act_Next_State = NEXT_BUTTON.value() == 0

        if act_Next_State and not last_Next_State:
            # Button just pressed
            Next_Start_Time = time.ticks_ms()
            last_Next_State = True

        elif act_Next_State and last_Next_State:
            # Button is being held
            Next_Time = time.ticks_diff(time.ticks_ms(), Next_Start_Time)
            
            if Next_Status == 2:
                Long_Next_Handled = True
                Next_Status = 0
            elif Next_Time >= longpress_time and Long_Next_Handled == False:
                print(f"Next long press")
                Next_Status = 2
            
        elif not act_Next_State and last_Next_State:
            # Button has been released
            if Next_Status != 2 and Long_Next_Handled == False:
                print(f"Next short press")
                Next_Status = 1
                
            last_Next_State = False
            
        else:
            Next_Status = 0
            Long_Next_Handled = False

        # Load select button state
        act_Select_State = SELECT_BUTTON.value() == 0

        if act_Select_State and not last_Select_State:
            # Button just pressed
            Select_Start_Time = time.ticks_ms()
            last_Select_State = True

        elif act_Select_State and last_Select_State:
            # Button is being held
            Select_Time = time.ticks_diff(time.ticks_ms(), Select_Start_Time)
            
            if Select_Status == 2:
                Long_Select_Handled = True
                Select_Status = 0
            elif Select_Time >= longpress_time and Long_Select_Handled == False:
                print(f"Select long press")
                Select_Status = 2
            
        elif not act_Select_State and last_Select_State:
            # Button has been released
            if Select_Status != 2 and Long_Select_Handled == False:
                print(f"Select short press")
                Select_Status = 1
                
            last_Select_State = False
        
        else:
            Select_Status = 0
            Long_Select_Handled = False

        # Make changes in the menu according to the pressed buttons
        if (Next_Status != 0) or (Select_Status != 0):
            print(state.mainmenu_number, state.submenu_number, Next_Status, Select_Status)
            change_menu(Next_Status, Select_Status)
            save_config()
        
        await asyncio.sleep_ms(50)
