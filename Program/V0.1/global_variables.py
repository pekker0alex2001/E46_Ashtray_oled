SLEEP_TIME_OPTIONS = (10, 30, 60, 120, 0)


class SystemState:

    def __init__(self):
        self.config = {}

        # Actual menu parameters
        self.mainmenu_number = 0
        self.submenu_number = 4
        
        # Live data variables
        # ADC varaibles
        self.oil_pressure = 2.3
        self.afr = 14.7
        self.lambda_value = 1
        self.ignition_on = False

        # DS2 variables
        self.DS2_inited = False
        self.rpm = 5478
        self.speed = 0
        self.tps = 0
        self.maf = 0
        self.iat_temperature = 0
        self.coolant_temperature = 40.5
        self.oil_temperature = 90.0
        self.igition_deg = 0
        self.injection_time = 0
        self.battery_voltage = 13.58
        self.short_fuel_trim_1 = 0
        self.short_fuel_trim_2 = 0
        self.engine_load = 0

        # Setting variables
        self.screen_enabled = True
        self.brightness_level = 1
        self.ds2_enabled = False
        self.wifi_enabled = False
        self.sleep_time = 30
        self.sleep_requested = False

        # Process variables
        self.subGhzStatus = 0
        
state = SystemState()
