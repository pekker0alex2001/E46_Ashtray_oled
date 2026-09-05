from settings import load_config
from menu import MAIN_MENU, LIVE_DATA_MENU, SETTINGS_MENU


class SystemState:

    def __init__(self):
        self.config = load_config()

        navigation = self.config.get("navigation", {})

        # Navigation state
        self.current_menu = navigation.get("current_menu", "MAIN")
        self.menu_index = navigation.get("menu_index", 0)
        self.live_data_index = navigation.get("live_data_index", 0)
        self.settings_index = navigation.get("settings_index", 0)
        self.previous_menu = navigation.get("previous_menu", "MAIN")

        # Validate indexes
        if not 0 <= self.menu_index < len(MAIN_MENU):
            self.menu_index = 0

        if not 0 <= self.live_data_index < len(LIVE_DATA_MENU):
            self.live_data_index = 0

        if not 0 <= self.settings_index < len(SETTINGS_MENU):
            self.settings_index = 0

        valid_menus = (
            "MAIN",
            "LIVE_DATA",
            "SETTINGS",
            "DISPLAY_OFF"
        )

        if self.current_menu not in valid_menus:
            self.current_menu = "MAIN"

        if self.previous_menu not in (
            "MAIN",
            "LIVE_DATA",
            "SETTINGS"
        ):
            self.previous_menu = "MAIN"

        # Boot animation is skipped when the display was saved as OFF.
        self.boot_animation = (
            self.current_menu != "DISPLAY_OFF"
        )

        # Prevent button actions while the boot animation is running.
        self.input_locked = self.boot_animation

        # Temporary test values
        self.oil_pressure = 2.45
        self.oil_temperature = 95.0
        self.afr = 14.7
        self.rpm = 850


state = SystemState()
