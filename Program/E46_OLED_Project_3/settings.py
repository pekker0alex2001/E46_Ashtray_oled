import ujson
from global_vars import state
CONFIG_FILE="config.json"
DEFAULT_CONFIG={"navigation":{"current_menu":"MAIN","menu_index":0,"live_data_index":0,"settings_index":0,"previous_menu":"MAIN"},"system":{"display_off":False,"brightness_index":1,"kline_enabled":False}}

def save_config(config=None):
    with open(CONFIG_FILE,"w") as f: ujson.dump(config or state.config,f)

def load_config():
    try:
        with open(CONFIG_FILE,"r") as f: c=ujson.load(f)
    except Exception:
        c=DEFAULT_CONFIG.copy()
    for s,v in DEFAULT_CONFIG.items():
        c.setdefault(s,{})
        for k,x in v.items(): c[s].setdefault(k,x)
    return c
