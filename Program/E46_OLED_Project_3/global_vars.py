class SystemState:
    def __init__(self):
        self.config={}
        self.current_menu="MAIN"; self.previous_menu="MAIN"
        self.menu_index=0; self.live_data_index=0; self.settings_index=0
        self.display_off=False; self.boot_screen=True; self.input_locked=False
        self.brightness_index=1; self.kline_enabled=False
        self.oil_pressure=0.0; self.oil_temperature=90.0
        self.afr=14.7; self.rpm=0; self.battery_voltage=0.0
state=SystemState()
