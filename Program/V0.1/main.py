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
from data_Handler import data_Handler
from json_handler import load_config

async def main():

    # Restore saved settings before starting the display and button tasks.
    load_config()

    # Display boot logo for 2 seconds
    display_boot_logo()
    await asyncio.sleep_ms(2000)

    # Start display handler
    print(f"Starting display")
    asyncio.create_task(display_handler())

    print(f"Starting buttons")
    asyncio.create_task(button_handler())

    print(f"Starting data handler")
    asyncio.create_task(data_Handler())
    
    # Keep the main function running indefinitely
    while True:
        await asyncio.sleep(10)

try:
    asyncio.run(main())
finally:
    asyncio.new_event_loop()
