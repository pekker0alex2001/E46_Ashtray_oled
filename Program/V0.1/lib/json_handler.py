import ujson
from global_variables import state

config_file = "config.json"
default_configuration = {
    "navigation": {
        "current_mainmenu_number": 1,
        "current_submenu_number": 0,
    },

    "system": {
        "brightness_level": 1,
        "kline_enabled": False,
        "wifi_enabled": False,
    },
}

def save_config(config=None):

    with open(config_file, "w") as f:
        ujson.dump(
            config or state.config,
            f,
        )

def load_config():

    try:
        with open(config_file, "r") as f:
            config = ujson.load(f)

    except Exception:
        config = default_configuration.copy()

    for section, values in default_configuration.items():

        config.setdefault(
            section,
            {},
        )

        # Add missing configuration parameters
        # without overwriting existing settings.
        for key, default_value in values.items():

            config[section].setdefault(
                key,
                default_value,
            )

    return config