from menu_layout import MAIN_MENU,LIVE_DATA_MENU,SETTINGS_MENU


class SystemState:

    def __init__(self):
        self.config = {}

        # Actual menu parameters
        self.current_mainmenu_number = 0
        if self.current_mainmenu_number >= 0:
            self.current_mainmenu_name = MAIN_MENU[self.current_mainmenu_number]
        else:
            self.current_mainmenu_name = ""
        
        self.current_submenu_number = 0
        if self.current_submenu_number >= 0:
            if self.current_mainmenu_name == "Live Data":
                self.current_submenu_name = LIVE_DATA_MENU[self.current_submenu_number]
            elif self.current_mainmenu_name == "Settings":
                self.current_submenu_name = SETTINGS_MENU[self.current_submenu_number]
            else:
                self.current_submenu_name = ""
        
        # Live data variables
        self.oil_pressure = 0.0
        self.oil_temperature = 90.0
        self.afr = 14.7
        self.rpm = 0
        self.battery_voltage = 0.0

        # Setting variables
        self.brightness_level = 1
        self.kline_enabled = False
        self.wifi_enabled = False
        
state = SystemState()