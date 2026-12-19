import ujson
from global_variables import state
from menu_layout import MENU


CONFIG_FILE = "config.json"
DEFAULT_CONFIG = {
    "submenu_number": 1,
    "brightness_level": 2,
    "ds2_enabled": False,
    "mainmenu_number": 0,
    "screen_enabled": True,
    "wifi_enabled": True,
<<<<<<< HEAD
    "sleep_time": 30
=======
    "Sleep_time": 30
>>>>>>> 3c8eb2d3bec870d680ab64148780ac73dcad9a69
}


def _is_integer(value):
    # bool is a subclass of int in Python, so exclude it explicitly.
    return isinstance(value, int) and not isinstance(value, bool)


def _valid_menu_index(value, upper_limit):
    return _is_integer(value) and 0 <= value < upper_limit


def save_config():
    """Save the menu position and settings to the Pico filesystem."""
    config = {
        "mainmenu_number": state.mainmenu_number,
        "submenu_number": state.submenu_number,
        "screen_enabled": state.screen_enabled,
        "brightness_level": state.brightness_level,
        "ds2_enabled": state.ds2_enabled,
        "wifi_enabled": state.wifi_enabled,
<<<<<<< HEAD
        "sleep_time": state.sleep_time,
=======
        "Sleep_time": state.sleep_time
>>>>>>> 3c8eb2d3bec870d680ab64148780ac73dcad9a69
    }
    with open(CONFIG_FILE, "w") as config_file:
        ujson.dump(config, config_file)


def load_config():
    """Load config.json and replace missing or invalid values with defaults."""
    config_missing = False
    try:
        with open(CONFIG_FILE, "r") as config_file:
            config = ujson.load(config_file)
    except (OSError, ValueError):
        config = {}
        config_missing = True

    if not isinstance(config, dict):
        config = {}

    mainmenu_number = config.get("mainmenu_number", DEFAULT_CONFIG["mainmenu_number"])
    if not _valid_menu_index(mainmenu_number, len(MENU)):
        mainmenu_number = DEFAULT_CONFIG["mainmenu_number"]

    submenu_number = config.get("submenu_number", DEFAULT_CONFIG["submenu_number"])
    if not _valid_menu_index(submenu_number, len(MENU[mainmenu_number])):
        submenu_number = DEFAULT_CONFIG["submenu_number"]

    screen_enabled = config.get("screen_enabled", DEFAULT_CONFIG["screen_enabled"])
    if not isinstance(screen_enabled, bool):
        screen_enabled = DEFAULT_CONFIG["screen_enabled"]
    
    brightness_level = config.get("brightness_level", DEFAULT_CONFIG["brightness_level"])
    if not _is_integer(brightness_level) or not 1 <= brightness_level <= 3:
        brightness_level = DEFAULT_CONFIG["brightness_level"]

    ds2_enabled = config.get("ds2_enabled", DEFAULT_CONFIG["ds2_enabled"])
    if not isinstance(ds2_enabled, bool):
        ds2_enabled = DEFAULT_CONFIG["ds2_enabled"]

    wifi_enabled = config.get("wifi_enabled", DEFAULT_CONFIG["wifi_enabled"])
    if not isinstance(wifi_enabled, bool):
        wifi_enabled = DEFAULT_CONFIG["wifi_enabled"]

    sleep_time = config.get("sleep_time", DEFAULT_CONFIG["sleep_time"])
    if not isinstance(sleep_time, bool):
<<<<<<< HEAD
        sleep_time = DEFAULT_CONFIG["sleep_time"]
=======
            sleep_time = DEFAULT_CONFIG["sleep_time"]
>>>>>>> 3c8eb2d3bec870d680ab64148780ac73dcad9a69

    state.mainmenu_number = mainmenu_number
    state.submenu_number = submenu_number
    state.screen_enabled = screen_enabled
    state.brightness_level = brightness_level
    state.ds2_enabled = ds2_enabled
    state.wifi_enabled = wifi_enabled
    state.sleep_time = sleep_time

    # Create config.json on first boot so defaults are persisted immediately.
    if config_missing:
        save_config()
