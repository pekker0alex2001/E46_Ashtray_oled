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
from ui import ui_handler, display_boot_logo
from adc_handler import adc_handler
from ds2_handler import ds2_handler
from json_handler import load_config
from wifi_handler import wifi_task
from debug_log import add_log

async def main():

    # Restore saved settings before starting the UI task.
    load_config()

    # Display boot logo for 2 seconds
    display_boot_logo()
    await asyncio.sleep_ms(2000)

    # Start the combined display and button UI handler
    add_log("Starting UI handler", "system")
    asyncio.create_task(ui_handler())

    add_log("Starting ADC handler", "system")
    asyncio.create_task(adc_handler())

    add_log("Starting wifi handler", "system")
    asyncio.create_task(wifi_task())
    
    add_log("Starting DS2 handler", "system")
    asyncio.create_task(ds2_handler())
    
    # Keep the main function running indefinitely
    # Keep the main function running indefinitely, and check for ignition power losing.
    while True:
        
        await asyncio.sleep(10)

try:
    asyncio.run(main())
finally:
    asyncio.new_event_loop()
