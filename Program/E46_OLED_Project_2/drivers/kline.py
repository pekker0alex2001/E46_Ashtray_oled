from machine import Pin
from global_vars import state
pin=Pin(6,Pin.OUT)
def set_kline(enabled):
    state.kline_enabled=bool(enabled); pin.value(1 if enabled else 0)
def toggle_kline(): set_kline(not state.kline_enabled)
