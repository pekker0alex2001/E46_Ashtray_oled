class SystemState:

    def __init__(self):
        self.config = {}

        # Actual menu parameters
        self.mainmenu_number = 0
        self.submenu_number = 4
        
        # Live data variables
        self.oil_pressure = 2.3
        self.oil_temperature = 90.0
        self.afr = 14.7
        self.rpm = 5478
        self.Battery_voltage = 13.58

        # Setting variables
        self.screen_enabled = True
        self.brightness_level = 1
        self.kline_enabled = False
        self.wifi_enabled = False
        
state = SystemState()