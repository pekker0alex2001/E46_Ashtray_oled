import sys
import uasyncio as asyncio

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
from display import display_handler, display_boot_logo
from buttons import button_handler
from adc_handler import adc_handler
from ds2_handler import ds2_handler
from json_handler import load_config
from wifi_handler import wifi_task
from debug_log import add_log

async def main():

    # Restore saved settings before starting the display and button tasks.
    load_config()

    # Display boot logo for 2 seconds
    display_boot_logo()
    await asyncio.sleep_ms(2000)

    # Start display handler
    add_log("Starting display handler", "system")
    asyncio.create_task(display_handler())

    add_log("Starting button handler", "system")
    asyncio.create_task(button_handler())

    add_log("Starting ADC handler", "system")
    asyncio.create_task(adc_handler())

    add_log("Starting wifi handler", "system")
    asyncio.create_task(wifi_task())
    
    add_log("Starting DS2 handler", "system")
    asyncio.create_task(ds2_handler())
    
    # Keep the main function running indefinitely, and check for ignition power losing.
    while True:
        
        await asyncio.sleep(10)

try:
    asyncio.run(main())
finally:
    asyncio.new_event_loop()
