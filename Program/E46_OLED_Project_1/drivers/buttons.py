from machine import Pin
import uasyncio as asyncio
import utime

from global_vars import state
from settings import save_config
from menu import MAIN_MENU, LIVE_DATA_MENU, SETTINGS_MENU


# Button pins
BUTTON_NEXT_PIN = 14
BUTTON_SELECT_PIN = 15

button_next = Pin(
    BUTTON_NEXT_PIN,
    Pin.IN,
    Pin.PULL_UP
)

button_select = Pin(
    BUTTON_SELECT_PIN,
    Pin.IN,
    Pin.PULL_UP
)


def save_navigation_state():
    state.config["navigation"] = {
        "current_menu": state.current_menu,
        "menu_index": state.menu_index,
        "live_data_index": state.live_data_index,
        "settings_index": state.settings_index,
        "previous_menu": state.previous_menu
    }

    save_config(state.config)


def go_back():
    if state.current_menu in ("LIVE_DATA", "SETTINGS"):
        state.current_menu = "MAIN"
        save_navigation_state()


def wake_display():
    # Restore the exact previously active screen.
    state.current_menu = state.previous_menu
    state.boot_animation = True
    state.input_locked = True

    save_navigation_state()
    print("Display waking up")


async def button_task():

    last_next = button_next.value()
    last_select = button_select.value()

    select_press_start = None
    long_press_handled = False

    while True:

        next_state = button_next.value()
        select_state = button_select.value()

        next_pressed = (
            last_next == 1 and next_state == 0
        )

        select_pressed = (
            last_select == 1 and select_state == 0
        )

        select_released = (
            last_select == 0 and select_state == 1
        )


        # Wake from DISPLAY_OFF using either button.
        if state.current_menu == "DISPLAY_OFF":

            if next_pressed or select_pressed:
                wake_display()

            last_next = next_state
            last_select = select_state
            await asyncio.sleep_ms(20)
            continue


        # Ignore button actions during the boot animation.
        if state.input_locked:

            # Unlock only after both buttons have been released.
            if next_state == 1 and select_state == 1:
                state.input_locked = False

            last_next = next_state
            last_select = select_state
            await asyncio.sleep_ms(20)
            continue


        # Start long-press timer.
        if select_pressed:
            select_press_start = utime.ticks_ms()
            long_press_handled = False


        # Long press = return to main menu from a submenu.
        if (
            select_state == 0
            and select_press_start is not None
            and not long_press_handled
        ):

            elapsed = utime.ticks_diff(
                utime.ticks_ms(),
                select_press_start
            )

            if elapsed >= 800:
                long_press_handled = True
                go_back()


        # NEXT BUTTON
        if next_pressed:

            if state.current_menu == "MAIN":
                state.menu_index = (
                    state.menu_index + 1
                ) % len(MAIN_MENU)

                save_navigation_state()


            elif state.current_menu == "LIVE_DATA":
                state.live_data_index = (
                    state.live_data_index + 1
                ) % len(LIVE_DATA_MENU)

                save_navigation_state()


            elif state.current_menu == "SETTINGS":
                state.settings_index = (
                    state.settings_index + 1
                ) % len(SETTINGS_MENU)

                save_navigation_state()


        # SHORT SELECT BUTTON
        elif select_released and not long_press_handled:

            if state.current_menu == "MAIN":

                selected = MAIN_MENU[
                    state.menu_index
                ]

                if selected == "Live Data":
                    state.current_menu = "LIVE_DATA"
                    save_navigation_state()

                elif selected == "DTC":
                    # Placeholder for future implementation.
                    print("DTC not implemented")

                elif selected == "Settings":
                    state.current_menu = "SETTINGS"
                    save_navigation_state()


            elif state.current_menu == "SETTINGS":

                selected = SETTINGS_MENU[
                    state.settings_index
                ]

                if selected == "Turn Off":

                    # Save the exact screen to return to later.
                    state.previous_menu = "SETTINGS"
                    state.current_menu = "DISPLAY_OFF"

                    save_navigation_state()
                    print("Display turned OFF")


        last_next = next_state
        last_select = select_state

        await asyncio.sleep_ms(20)
