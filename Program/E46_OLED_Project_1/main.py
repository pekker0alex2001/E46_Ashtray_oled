import sys
import uasyncio as asyncio

# Add project folders to the MicroPython module search path.
if "/drivers" not in sys.path:
    sys.path.append("/drivers")

if "/lib" not in sys.path:
    sys.path.append("/lib")

from display import display_task
from buttons import button_task


async def main():
    print("Starting system...")

    asyncio.create_task(display_task())
    asyncio.create_task(button_task())

    while True:
        await asyncio.sleep(1)


try:
    asyncio.run(main())
finally:
    asyncio.new_event_loop()
