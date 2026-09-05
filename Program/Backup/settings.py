import ujson

CONFIG_FILE = "config.json"

# ==========================================
# DEFAULT CONFIGURATION
# ==========================================

DEFAULT_CONFIG = {
    "navigation": {
        "current_menu": "MAIN",
        "menu_index": 0,
        "live_data_index": 0,
        "settings_index": 0,
        "previous_menu": "MAIN"
    },

    "display": {
        "brightness": 100
    },

    "oil_pressure": {
        "calibration_offset": 0.0,
        "calibration_scale": 1.0
    }
}

# ==========================================
# LOAD CONFIGURATION
# ==========================================

def load_config():

    try:
        with open(CONFIG_FILE, "r") as file:
            config = ujson.load(file)

        print("Configuration loaded")
        return config

    except Exception as e:

        print("Config load failed:", e)
        print("Creating default configuration")

        save_config(DEFAULT_CONFIG)

        return DEFAULT_CONFIG


# ==========================================
# SAVE CONFIGURATION
# ==========================================

def save_config(config):

    try:

        with open(CONFIG_FILE, "w") as file:
            ujson.dump(config, file)

        print("Configuration saved")

    except Exception as e:

        print("Configuration save error:", e)