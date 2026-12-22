import sys
import time
import uasyncio as asyncio
from machine import Pin, lightsleep

# Import project paths to ensure modules can be found
if "/processes" not in sys.path:
    sys.path.append("/processes")

if "/lib" not in sys.path:
    sys.path.append("/lib")

if "/images" not in sys.path:
    sys.path.append("/images")

if "/logs" not in sys.path:
    sys.path.append("/logs")

# Import project modules
from ui import (
    ui_handler,
    display_boot_logo,
    display_sleep,
    display_wake,
    NEXT_BUTTON,
    SELECT_BUTTON,
)
from adc_handler import adc_handler
from ds2_handler import ds2_handler, IGNITION_PIN, CHIP_ENABLE_SIGNAL
from json_handler import load_config
from wifi_handler import wifi_task, shutdown_for_sleep
from debug_log import add_log
from global_variables import state

LIGHTSLEEP_POLL_MS = 1000
IGNITION_OFF_CHECK_MS = 100
_wake_triggered = False

def _wake_handler(pin):
    global _wake_triggered
    _wake_triggered = True

def _start_services():
    add_log("Starting UI handler", "system")
    asyncio.create_task(ui_handler())
    add_log("Starting ADC handler", "system")
    asyncio.create_task(adc_handler())
    add_log("Starting wifi handler", "system")
    asyncio.create_task(wifi_task())
    add_log("Starting DS2 handler", "system")
    return asyncio.create_task(ds2_handler())

def _sleep_until_input():
    global _wake_triggered
    wake_pins = (IGNITION_PIN, NEXT_BUTTON, SELECT_BUTTON)
    _wake_triggered = False
    for pin in wake_pins:
        pin.irq(trigger=Pin.IRQ_RISING, handler=_wake_handler)

    try:
        while not _wake_triggered:
            if any(pin.value() for pin in wake_pins):
                break
            # RP2 firmware may need a timeout and a configured pin handler
            # for GPIO interrupts to wake lightsleep.
            lightsleep(LIGHTSLEEP_POLL_MS)
    finally:
        for pin in wake_pins:
            pin.irq(handler=None)

async def main():
    load_config()
    display_boot_logo()
    await asyncio.sleep_ms(2000)
    ds2_task = _start_services()

    ignition_off_since = None
    while True:
        state_ignition_on = bool(IGNITION_PIN.value())
        state.ignition_on = state_ignition_on
        manual_sleep = state.sleep_requested
        sleep_due = manual_sleep

        if sleep_due:
            ignition_off_since = None
        elif state.sleep_time == 0 or state_ignition_on:
            ignition_off_since = None
        elif ignition_off_since is None:
            ignition_off_since = time.ticks_ms()
        elif time.ticks_diff(time.ticks_ms(), ignition_off_since) >= state.sleep_time * 1000:
            sleep_due = True

        if sleep_due:
            if manual_sleep:
                add_log("Manual shutdown requested; entering light sleep", "system")
            else:
                add_log("Ignition-off timer expired; entering light sleep", "system")
            state.sleep_requested = True
            CHIP_ENABLE_SIGNAL.value(0)
            await shutdown_for_sleep()
            # Let the DS2 worker finish any in-flight request before suspending
            # the scheduler. A fresh worker is started after wake and sends the
            # ECU ID initialization request again.
            await ds2_task
            display_sleep()

            _sleep_until_input()

            state.sleep_requested = False
            state.ignition_on = bool(IGNITION_PIN.value())
            state.DS2_inited = False
            display_wake()
            display_boot_logo()
            add_log("Woke from light sleep", "system")
            await asyncio.sleep_ms(2000)
            ds2_task = _start_services()
            ignition_off_since = None

        await asyncio.sleep_ms(IGNITION_OFF_CHECK_MS)

try:
    asyncio.run(main())
finally:
    asyncio.new_event_loop()
