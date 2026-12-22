# BMW Siemens MS42 live-data logger for Raspberry Pi Pico W / MicroPython.
# Copy this file and ds2.py to the Pico W filesystem.
#
# Hardware interface: 3.3 V UART <-> automotive K-Line transceiver (MC33290)
# UART1 GP8=TX, GP9=RX (verify pin routing for your board/firmware).
# The Pico must NOT be connected directly to 12 V K-Line.

from machine import UART, Pin
from global_variables import state
import uasyncio as asyncio
import time
from ds2 import DS2
from debug_log import add_log

# Waiting period beetween ecu data transaction
DS2_INIT_WAITING_TIME = 3000
DS2_WAITING_TIME = 50

# Chip nable signal handling
CHIP_ENABLE_SIGNAL = Pin(22, Pin.OUT, value=0)
IGNITION_PIN = Pin(6, Pin.IN, Pin.PULL_DOWN)

# RP2040 MicroPython: parity=0 means EVEN parity, as required for DS2 8E1.
# timeout=0 and timeout_char=0 let DS2.py handle protocol timeouts itself.
uart = UART(
    1,
    baudrate=9600,
    bits=8,
    parity=0,
    stop=1,
    tx=Pin(4),
    rx=Pin(5),
    timeout=0,
    timeout_char=0,
    rxbuf=512,
)

dme = DS2(uart)
dme.setTimeout(500)

ECU_ID_COMMAND = bytes((0x12, 0x04, 0x00, 0x16))
LIVE_DATA_COMMAND = bytes((0x12, 0x05, 0x0B, 0x03, 0x1F))

# MS42 profile: these ECU IDs use alternate battery-byte offsets.
BATTERY_OFFSETS = {
    "1429764": 20,
    "1430844": 20,
    "7526753": 20,
    "7500255": 20,
    "7511570": 22,
    "7519308": 22,
    "7545150": 22,
    "7551615": 22,
}

DEFAULT_BATTERY_OFFSET = 16
reply = bytearray(255)

def _read_ignition():
    state.ignition_on = bool(IGNITION_PIN.value())
    if not state.ignition_on:
        CHIP_ENABLE_SIGNAL.value(0)
    return state.ignition_on

def to_percent(raw):
    return raw * (100.0 / 256.0)

def to_temp_c(raw):
    return raw * 0.75 - 48.0

def get_ecu_id():
    for _ in range(3):
        if not state.ds2_enabled or not _read_ignition():
            return ""
        if dme.obtainValues(ECU_ID_COMMAND, reply):
            if not _read_ignition():
                return ""
            return dme.getString(reply, 0, 7)
        if not _read_ignition():
            return ""
        time.sleep_ms(200)
    return ""

async def ds2_handler():
    # Reset init bit before starting the loop
    state.DS2_inited = False

    while not state.sleep_requested:
        _read_ignition()

        if state.ds2_enabled and state.ignition_on:
            # DS2 is manually enabled and the car ignition is on.
            # Pull the MC33290 chip enable signal to HIGH in order to communicate with the ECU
            CHIP_ENABLE_SIGNAL.value(1)

            if not state.DS2_inited:
                # Init DS2 communication line
                l_ecu_id = get_ecu_id()

                if l_ecu_id:
                    # ECU ID received
                    add_log("DS2 init successful. ECU ID: " + str(l_ecu_id), "ds2")
                    # Select appropriate battery offset, or apply a default offset
                    l_battery_offset = BATTERY_OFFSETS.get(l_ecu_id, DEFAULT_BATTERY_OFFSET)
                    add_log("Selected battery offset: " + str(l_battery_offset), "ds2")
                    state.DS2_inited = True

                else:
                    # ECU ID not received. Init not succesfull.
                    add_log("Retrieving ECU ID failed", "ds2")
                    state.DS2_inited = False
                    # Check ignition during the retry delay so the transceiver
                    # is disabled promptly if the key is switched off.
                    for _ in range(DS2_INIT_WAITING_TIME // DS2_WAITING_TIME):
                        await asyncio.sleep_ms(DS2_WAITING_TIME)
                        if (state.sleep_requested or not state.ds2_enabled
                                or not _read_ignition()):
                            CHIP_ENABLE_SIGNAL.value(0)
                            break
                    continue

            else:
                # If DS2 init has been set
                # Try to read values from the ECU
                if dme.obtainValues(LIVE_DATA_COMMAND, reply):
                    if not state.ds2_enabled or not _read_ignition():
                        CHIP_ENABLE_SIGNAL.value(0)
                        state.DS2_inited = False
                        continue
                    # Try to map readed variables to the corresponding global variables
                    try:
                        state.rpm                 = int(dme.getInt(reply, 0x00))
                        state.speed               = int(dme.getByte(reply, 0x02))
                        accelerator_pct           = float(to_percent(dme.getByte(reply, 0x03)))
                        state.tps                 = float(to_percent(dme.getByte(reply, 0x04)))
                        state.maf                 = float(dme.getInt(reply, 0x05) * 0.25)
                        state.iat_temperature     = float(to_temp_c(dme.getByte(reply, 0x07)))
                        state.coolant_temperature = float(to_temp_c(dme.getByte(reply, 0x08)))
                        state.oil_temperature     = float(dme.getByte(reply, 0x09) * 0.796078431 - 48.0)
                        state.igition_deg         = float(72.0 - 0.375 * dme.getByte(reply, 0x0B))
                        state.injection_time      = float(dme.getInt(reply, 0x0C) * 0.004)
                        state.battery_voltage     = float(dme.getByte(reply, l_battery_offset) * 0.10196078)
                        state.short_fuel_trim_1   = float(dme.getInt(reply, 0x15) * 0.0015258789 - 50.0)
                        state.short_fuel_trim_2   = float(dme.getInt(reply, 0x17) * 0.0015258789 - 50.0)
                        state.engine_load         = float(dme.getInt(reply, 0x1D) * 0.021194781)
                    except IndexError as exc:
                        add_log("Invalid or short DS2 payload", "ds2")
        
        else:
            # Manual disable or no ignition: release the K-Line transceiver.
            CHIP_ENABLE_SIGNAL.value(0)

            # Reset DS2 init bool
            state.DS2_inited = False

            # reset communication variables
            state.rpm = 0
            state.speed = 0
            state.tps = 0
            state.maf = 0
            state.iat_temperature = 0
            state.coolant_temperature = 0
            state.oil_temperature = 0
            state.igition_deg = 0
            state.injection_time = 0
            state.battery_voltage = 0
            state.short_fuel_trim_1 = 0
            state.short_fuel_trim_2 = 0
            state.engine_load = 0

        await asyncio.sleep_ms(DS2_WAITING_TIME)

    CHIP_ENABLE_SIGNAL.value(0)
    state.DS2_inited = False
