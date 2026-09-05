import sys
import uasyncio as asyncio
sys.path.append("/drivers") if "/drivers" not in sys.path else None
sys.path.append("/lib") if "/lib" not in sys.path else None
sys.path.append("/images") if "/images" not in sys.path else None
from global_vars import state
from settings import load_config
from kline import set_kline
from display import display_task
from buttons import button_task
from adc import adc_task

def load_state():
    state.config=load_config(); n=state.config["navigation"]; s=state.config["system"]
    state.current_menu=n["current_menu"]; state.menu_index=n["menu_index"]
    state.live_data_index=n["live_data_index"]; state.settings_index=n["settings_index"]
    state.previous_menu=n["previous_menu"]; state.display_off=s["display_off"]
    state.brightness_index=s["brightness_index"]; state.kline_enabled=s["kline_enabled"]
    state.boot_screen=not state.display_off
    set_kline(state.kline_enabled)

async def main():
    load_state()
    asyncio.create_task(display_task()); asyncio.create_task(button_task()); asyncio.create_task(adc_task())
    while True: await asyncio.sleep(1)
try: asyncio.run(main())
finally: asyncio.new_event_loop()
