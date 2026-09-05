from settings import load_config

from menu import (
    MAIN_MENU,
    LIVE_DATA_MENU,
    SETTINGS_MENU
)

class SystemState:

    def __init__(self):

        # ==========================================
        # LOAD CONFIGURATION
        # ==========================================
        self.config = load_config()

        navigation = self.config.get(
            "navigation",
            {}
        )

        # ==========================================
        # NAVIGATION STATE
        # ==========================================
        self.current_menu = navigation.get(
            "current_menu",
            "MAIN"
        )

        self.menu_index = navigation.get(
            "menu_index",
            0
        )

        self.live_data_index = navigation.get(
            "live_data_index",
            0
        )

        self.settings_index = navigation.get(
            "settings_index",
            0
        )

        self.previous_menu = navigation.get(
            "previous_menu",
            "MAIN"
        )


        # ==========================================
        # VALIDATE MENU INDEXES
        # ==========================================

        if (self.menu_index < 0 or self.menu_index >= len(MAIN_MENU))
            self.menu_index = 0

        if (self.live_data_index < 0 or self.live_data_index >= len(LIVE_DATA_MENU))
            self.live_data_index = 0

        if (self.settings_index < 0 or self.settings_index >= len(SETTINGS_MENU))
            self.settings_index = 0

        # ==========================================
        # VALIDATE CURRENT MENU
        # ==========================================

        valid_menus = [
            "MAIN",
            "LIVE_DATA",
            "SETTINGS",
            "DISPLAY_OFF"
        ]

        if self.current_menu not in valid_menus:
            self.current_menu = "MAIN"

        # ==========================================
        # BOOT ANIMATION STATE
        # ==========================================

        # Normal startup:
        # Show boot animation.
        #
        # If display was turned off before reboot:
        # Keep screen blank until a button wakes it.

        if self.current_menu == "DISPLAY_OFF":
            self.boot_animation = False
        else:
            self.boot_animation = True


        # ==========================================
        # TEMPORARY TEST ENGINE DATA
        # ==========================================

        self.oil_pressure = 2.45
        self.oil_temperature = 95.0
        self.afr = 14.7
        self.rpm = 850


# ==========================================
# GLOBAL STATE INSTANCE
# ==========================================

state = SystemState()