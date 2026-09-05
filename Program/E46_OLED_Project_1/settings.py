try:
    import ujson as json
except ImportError:
    import json

CONFIG_FILE = "config.json"


DEFAULT_CONFIG = {
    "navigation": {
        "current_menu": "MAIN",
        "menu_index": 0,
        "live_data_index": 0,
        "settings_index": 0,
        "previous_menu": "MAIN"
    }
}


def load_config():
    try:
        with open(CONFIG_FILE, "r") as f:
            config = json.load(f)

        print("Configuration loaded")
        return config

    except Exception:
        print("Using default configuration")
        return {
            "navigation": {
                "current_menu": "MAIN",
                "menu_index": 0,
                "live_data_index": 0,
                "settings_index": 0,
                "previous_menu": "MAIN"
            }
        }


def save_config(config):
    with open(CONFIG_FILE, "w") as f:
        json.dump(config, f)
