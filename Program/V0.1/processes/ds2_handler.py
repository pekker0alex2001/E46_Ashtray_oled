# BMW Siemens MS42 live-data logger for Raspberry Pi Pico W / MicroPython.
# Copy this file and ds2.py to the Pico W filesystem.
#
# Hardware interface: 3.3 V UART <-> automotive K-Line transceiver
# UART1 GP4=TX, GP5=RX (verify pin routing for your board/firmware).
# The Pico must NOT be connected directly to 12 V K-Line.

from machine import UART, Pin
import time
from ds2 import DS2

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

def to_percent(raw):
    return raw * (100.0 / 256.0)


def to_temp_c(raw):
    return raw * 0.75 - 48.0


def get_ecu_id():
    for _ in range(3):
        if dme.obtainValues(ECU_ID_COMMAND, reply):
            return dme.getString(reply, 0, 7)
        time.sleep_ms(200)
    return ""

