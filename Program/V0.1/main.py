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
from global_variables import state
from json_handler import load_config
from buttons import button_press_handler
from display import display_handler

async def main():
    # Load configuration from JSON file
    load_config()

    # Start display handler
    print(f"Starting display")
    asyncio.create_task(display_handler())

    # Start the button press handler
    print(f"Satrting button handling")
    asyncio.create_task(button_press_handler())

    # Keep the main function running indefinitely
    while True:
        await asyncio.sleep(1)

try:
    asyncio.run(main())
finally:
    asyncio.new_event_loop()