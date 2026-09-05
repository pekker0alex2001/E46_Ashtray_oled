from machine import Pin
import uasyncio as asyncio
import utime

from global_vars import state
from settings import save_config

from menu import (
    MAIN_MENU,
    LIVE_DATA_MENU,
    SETTINGS_MENU
)

# ==========================================
# BUTTON CONFIGURATION
# ==========================================

button_next = Pin(
    14,
    Pin.IN,
    Pin.PULL_UP
)

button_select = Pin(
    15,
    Pin.IN,
    Pin.PULL_UP
)


# ==========================================
# LONG PRESS SETTINGS
# ==========================================

LONG_PRESS_MS = 800


# ==========================================
# SAVE NAVIGATION STATE
# ==========================================

def save_navigation_state():

    state.config["navigation"] = {

        "current_menu": state.current_menu,

        "menu_index": state.menu_index,

        "live_data_index": state.live_data_index,

        "settings_index": state.settings_index,

        "previous_menu": state.previous_menu
    }

    save_config(state.config)


# ==========================================
# GO BACK TO MAIN MENU
# ==========================================

def go_back():

    if state.current_menu in [
        "LIVE_DATA",
        "SETTINGS"
    ]:

        state.current_menu = "MAIN"

        print("Returned to Main Menu")

        save_navigation_state()


# ==========================================
# BUTTON TASK
# ==========================================

async def button_task():

    last_next = 1
    last_select = 1

    select_press_start = None
    long_press_handled = False


    while True:

        next_state = button_next.value()
        select_state = button_select.value()


        # =====================================
        # EDGE DETECTION
        # =====================================

        next_pressed = (
            last_next == 1
            and next_state == 0
        )

        select_pressed = (
            last_select == 1
            and select_state == 0
        )

        select_released = (
            last_select == 0
            and select_state == 1
        )


        # =====================================
        # START SELECT TIMER
        # =====================================

        if select_pressed:

            select_press_start = utime.ticks_ms()

            long_press_handled = False


        # =====================================
        # LONG SELECT PRESS
        # =====================================

        if (
            select_state == 0
            and select_press_start is not None
            and not long_press_handled
        ):

            elapsed = utime.ticks_diff(
                utime.ticks_ms(),
                select_press_start
            )

            if elapsed >= LONG_PRESS_MS:

                long_press_handled = True


                if state.current_menu == "DISPLAY_OFF":

                    # Wake display
                    state.current_menu = state.previous_menu

                    # Request boot animation
                    state.boot_animation = True

                    print("Display waking up")

                    save_navigation_state()


                else:

                    go_back()


        # =====================================
        # DISPLAY OFF
        # ANY BUTTON WAKES DISPLAY
        # =====================================

        if state.current_menu == "DISPLAY_OFF":

            if next_pressed or select_pressed:

                # Restore previous screen
                state.current_menu = state.previous_menu

                # Request boot animation
                state.boot_animation = True

                print("Display waking up")

                save_navigation_state()


        # =====================================
        # NEXT BUTTON
        # =====================================

        elif next_pressed:


            # ---------------------------------
            # MAIN MENU
            # ---------------------------------

            if state.current_menu == "MAIN":

                state.menu_index += 1

                if state.menu_index >= len(MAIN_MENU):
                    state.menu_index = 0

                print(
                    "Main menu:",
                    MAIN_MENU[state.menu_index]
                )

                save_navigation_state()


            # ---------------------------------
            # LIVE DATA
            # ---------------------------------

            elif state.current_menu == "LIVE_DATA":

                state.live_data_index += 1

                if state.live_data_index >= len(LIVE_DATA_MENU):
                    state.live_data_index = 0

                print(
                    "Live Data:",
                    LIVE_DATA_MENU[
                        state.live_data_index
                    ]
                )

                save_navigation_state()


            # ---------------------------------
            # SETTINGS
            # ---------------------------------

            elif state.current_menu == "SETTINGS":

                state.settings_index += 1

                if state.settings_index >= len(SETTINGS_MENU):
                    state.settings_index = 0

                print(
                    "Settings:",
                    SETTINGS_MENU[
                        state.settings_index
                    ]
                )

                save_navigation_state()


        # =====================================
        # SHORT SELECT RELEASE
        # =====================================

        elif select_released and not long_press_handled:


            # ---------------------------------
            # MAIN MENU
            # ---------------------------------

            if state.current_menu == "MAIN":

                selected_menu = MAIN_MENU[
                    state.menu_index
                ]


                if selected_menu == "Live Data":

                    state.current_menu = "LIVE_DATA"

                    print("Entered Live Data")

                    save_navigation_state()


                elif selected_menu == "DTC":

                    print("DTC not implemented")


                elif selected_menu == "Settings":

                    state.current_menu = "SETTINGS"

                    print("Entered Settings")

                    save_navigation_state()


            # ---------------------------------
            # SETTINGS MENU
            # ---------------------------------

            elif state.current_menu == "SETTINGS":

                selected_setting = SETTINGS_MENU[
                    state.settings_index
                ]


                if selected_setting == "Turn Off":

                    # Remember previous screen
                    state.previous_menu = state.current_menu

                    # Turn display off
                    state.current_menu = "DISPLAY_OFF"

                    print("Display turned OFF")

                    save_navigation_state()


        # =====================================
        # STORE PREVIOUS STATES
        # =====================================

        last_next = next_state
        last_select = select_state

        await asyncio.sleep_ms(20)