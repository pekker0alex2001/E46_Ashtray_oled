import ujson
from global_variables import state
from menu_layout import MENU


CONFIG_FILE = "config.json"
DEFAULT_CONFIG = {
    "mainmenu_number": 0,
    "submenu_number": 0,
    "screen_enabled": True,
    "brightness_level": 1,
    "kline_enabled": False,
    "wifi_enabled": False,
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
        "kline_enabled": state.kline_enabled,
        "wifi_enabled": state.wifi_enabled,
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

    kline_enabled = config.get("kline_enabled", DEFAULT_CONFIG["kline_enabled"])
    if not isinstance(kline_enabled, bool):
        kline_enabled = DEFAULT_CONFIG["kline_enabled"]

    wifi_enabled = config.get("wifi_enabled", DEFAULT_CONFIG["wifi_enabled"])
    if not isinstance(wifi_enabled, bool):
        wifi_enabled = DEFAULT_CONFIG["wifi_enabled"]

    state.mainmenu_number = mainmenu_number
    state.submenu_number = submenu_number
    state.screen_enabled = screen_enabled
    state.brightness_level = brightness_level
    state.kline_enabled = kline_enabled
    state.wifi_enabled = wifi_enabled

    # Create config.json on first boot so defaults are persisted immediately.
    if config_missing:
        save_config()
