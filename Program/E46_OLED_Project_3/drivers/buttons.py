from machine import Pin
import uasyncio as asyncio, utime
from global_vars import state
from settings import save_config
from menu import MAIN_MENU,LIVE_DATA_MENU,SETTINGS_MENU,BRIGHTNESS_LEVELS
from kline import set_kline
from display import set_brightness

NEXT=Pin(14,Pin.IN,Pin.PULL_UP)
SELECT=Pin(15,Pin.IN,Pin.PULL_UP)
LIGHT=Pin(16,Pin.OUT)
LONG=800

def lights(): LIGHT.value(0 if state.display_off else 1)
def save():
    state.config["navigation"]={"current_menu":state.current_menu,"menu_index":state.menu_index,"live_data_index":state.live_data_index,"settings_index":state.settings_index,"previous_menu":state.previous_menu}
    state.config["system"]={"display_off":state.display_off,"brightness_index":state.brightness_index,"kline_enabled":state.kline_enabled}
    save_config()

def move(direction):
    if state.current_menu=="MAIN": state.menu_index=(state.menu_index+direction)%len(MAIN_MENU)
    elif state.current_menu=="LIVE_DATA": state.live_data_index=(state.live_data_index+direction)%len(LIVE_DATA_MENU)
    elif state.current_menu=="SETTINGS": state.settings_index=(state.settings_index+direction)%len(SETTINGS_MENU)
    save()

def back():
    if state.current_menu in ("LIVE_DATA","SETTINGS"):
        state.current_menu="MAIN"; state.previous_menu="MAIN"; save()

def wake():
    state.display_off=False; state.current_menu=state.previous_menu
    state.boot_screen=True; state.input_locked=True; lights(); save()

def select_action():
    if state.current_menu=="MAIN":
        x=MAIN_MENU[state.menu_index]
        if x=="Live Data": state.current_menu="LIVE_DATA"
        elif x=="Settings": state.current_menu="SETTINGS"
        save()
    elif state.current_menu=="SETTINGS":
        x=SETTINGS_MENU[state.settings_index]
        if x=="Turn Off":
            state.previous_menu="SETTINGS"; state.display_off=True; lights(); save()
        elif x=="K-Line":
            set_kline(not state.kline_enabled); save()
        elif x=="Brightness":
            state.brightness_index=(state.brightness_index+1)%len(BRIGHTNESS_LEVELS)
            set_brightness(state.brightness_index); save()

async def button_task():
    ln=NEXT.value(); ls=SELECT.value(); tn=None; ts=None; nh=False; sh=False; lights()
    while True:
        n=NEXT.value(); s=SELECT.value(); now=utime.ticks_ms()
        if state.display_off:
            if (ln and not n) or (ls and not s): wake()
            ln=n; ls=s; await asyncio.sleep_ms(20); continue
        if state.input_locked:
            if n and s: state.input_locked=False
            ln=n; ls=s; await asyncio.sleep_ms(20); continue
        if ln and not n: tn=now; nh=False
        if ls and not s: ts=now; sh=False
        if not n and tn is not None and not nh and utime.ticks_diff(now,tn)>=LONG: move(-1); nh=True
        if not s and ts is not None and not sh and utime.ticks_diff(now,ts)>=LONG: back(); sh=True
        if not ln and n:
            if not nh: move(1)
            tn=None
        if not ls and s:
            if not sh: select_action()
            ts=None
        ln=n; ls=s; await asyncio.sleep_ms(20)
