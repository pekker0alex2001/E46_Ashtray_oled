import sys
import uasyncio as asyncio

# Add drivers folder
sys.path.append("/drivers")

# Import async tasks
from display import display_task
from buttons import button_task


# ==========================================
# MAIN PROGRAM
# ==========================================

async def main():

    print("Starting system...")

    # Start display task
    asyncio.create_task(
        display_task()
    )


    # Start button task
    asyncio.create_task(
        button_task()
    )


    # Keep main program alive
    while True:

        await asyncio.sleep(1)


# ==========================================
# START ASYNCIO
# ==========================================

asyncio.run(main())