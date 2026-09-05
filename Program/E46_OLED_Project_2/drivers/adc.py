from machine import ADC
import uasyncio as asyncio
from global_vars import state
oil_adc=ADC(0); battery_adc=ADC(1)
SAMPLES=20; VREF=3.3
OIL_ZERO_V=0.5; OIL_FULL_V=4.5; OIL_FULL_BAR=10.0
BATTERY_DIVIDER_RATIO=5.0

def average(adc):
    return sum(adc.read_u16() for _ in range(SAMPLES))/SAMPLES
def voltage(raw): return raw*VREF/65535
def oil_pressure():
    p=(voltage(average(oil_adc))-OIL_ZERO_V)*OIL_FULL_BAR/(OIL_FULL_V-OIL_ZERO_V)
    return max(0,p)
def battery_voltage(): return voltage(average(battery_adc))*BATTERY_DIVIDER_RATIO

async def adc_task():
    while True:
        state.oil_pressure=oil_pressure()
        state.battery_voltage=battery_voltage()
        await asyncio.sleep_ms(100)
