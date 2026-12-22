"""Write MegaLogViewer MLVLG version 2 binary log files."""

import os
import struct
import time
from global_variables import state
from debug_log import add_log

LOG_DIR = "/logs"
SAMPLE_INTERVAL_MS = 100
MAX_LOG_SIZE = 512 * 1024

# MLVLG v2 scalar field types: type 7 is a big-endian IEEE-754 float.
FIELDS = (
    ("Time", "s", 2, "Time"),
    ("RPM", "rpm", 0, "Engine"),
    ("Speed", "km/h", 1, "Vehicle"),
    ("Oil Pressure", "bar", 1, "Engine"),
    ("AFR", "AFR", 1, "Engine"),
    ("Lambda", "lambda", 3, "Engine"),
    ("TPS", "%", 1, "Engine"),
    ("MAF", "g/s", 1, "Engine"),
    ("IAT", "deg C", 1, "Engine"),
    ("CLT", "deg C", 1, "Engine"),
    ("Oil Temp", "deg C", 1, "Engine"),
    ("Ignition Advance", "deg", 1, "Engine"),
    ("Injection Time", "ms", 2, "Engine"),
    ("Battery Voltage", "V", 2, "Electrical"),
    ("Short Fuel Trim 1", "%", 1, "Engine"),
    ("Short Fuel Trim 2", "%", 1, "Engine"),
    ("Engine Load", "%", 1, "Engine"),
    ("Ignition", "state", 0, "Engine"),
)

_file = None
_active = False
_filename = ""
_counter = 0
_start_ms = 0
_start_us = 0
_written_bytes = 0

def _fixed_ascii(value, size):
    raw = str(value).encode()[:size - 1]
    return raw + bytes(size - len(raw))

def _field_definition(name, units, digits, category):
    return (bytes((7,)) + _fixed_ascii(name, 34) + _fixed_ascii(units, 10) +
            bytes((0,)) + struct.pack(">ffb", 1.0, 0.0, digits) +
            _fixed_ascii(category, 34))

def _make_header():
    info = b"E46 Ashtray OLED Pico logger; MLVLG version 2\x00"
    field_data = b"".join(_field_definition(*field) for field in FIELDS)
    info_start = 24 + len(field_data)
    data_start = info_start + len(info)
    record_length = len(FIELDS) * 4
    header = (b"MLVLG\x00\x00\x02" + struct.pack(">IIIHH", 0, info_start,
              data_start, record_length, len(FIELDS)))
    return header + field_data + info

def _new_filename():
    try:
        existing = os.listdir(LOG_DIR)
    except OSError:
        existing = []
    number = 1
    while True:
        name = "e46_log_{:04d}.mlg".format(number)
        if name not in existing:
            return name
        number += 1

def _ensure_log_dir():
    try:
        os.listdir(LOG_DIR)
    except OSError:
        os.mkdir(LOG_DIR)

def start_logging():
    global _file, _active, _filename, _counter, _start_ms, _start_us, _written_bytes
    if _active:
        return _filename
    _ensure_log_dir()
    _filename = _new_filename()
    _file = open(LOG_DIR + "/" + _filename, "wb")
    header = _make_header()
    _file.write(header)
    _file.flush()
    _written_bytes = len(header)
    _counter = 0
    _start_ms = time.ticks_ms()
    _start_us = time.ticks_us()
    _active = True
    add_log("Started MLG recording: " + _filename, "logger")
    return _filename

def stop_logging():
    global _file, _active
    if _file is not None:
        try:
            _file.flush()
            _file.close()
        except Exception:
            pass
    _file = None
    was_active = _active
    _active = False
    if was_active:
        add_log("Stopped MLG recording: " + _filename, "logger")
    return _filename

def is_logging():
    return _active

def current_filename():
    return _filename if _active else ""

def list_logs():
    try:
        return sorted(name for name in os.listdir(LOG_DIR)
                      if name.endswith(".mlg") and name != current_filename())
    except OSError:
        return []

def _values(elapsed_seconds):
    return (
        elapsed_seconds,
        state.rpm,
        state.speed,
        state.oil_pressure,
        state.afr,
        state.lambda_value,
        state.tps,
        state.maf,
        state.iat_temperature,
        state.coolant_temperature,
        state.oil_temperature,
        state.igition_deg,
        state.injection_time,
        state.battery_voltage,
        state.short_fuel_trim_1,
        state.short_fuel_trim_2,
        state.engine_load,
        1 if state.ignition_on else 0,
    )

def write_sample():
    global _counter, _written_bytes
    if not _active or _file is None:
        return
    if _written_bytes + (5 + len(FIELDS) * 4) > MAX_LOG_SIZE:
        add_log("MLG file reached the 512 KiB safety limit", "logger")
        stop_logging()
        return
    elapsed_ms = time.ticks_diff(time.ticks_ms(), _start_ms)
    elapsed_seconds = elapsed_ms / 1000.0
    timestamp = (time.ticks_diff(time.ticks_us(), _start_us) // 10) & 0xFFFF
    raw_values = b"".join(struct.pack(">f", float(value)) for value in _values(elapsed_seconds))
    record = bytes((0, _counter & 0xFF, (timestamp >> 8) & 0xFF, timestamp & 0xFF)) + raw_values
    record += bytes((sum(raw_values) & 0xFF,))
    _file.write(record)
    _file.flush()
    _written_bytes += len(record)
    _counter = (_counter + 1) & 0xFF

async def logger_task():
    import uasyncio as asyncio
    while not state.sleep_requested:
        if _active:
            try:
                write_sample()
            except Exception as error:
                add_log("MLG write failed: " + str(error), "logger")
                stop_logging()
        await asyncio.sleep_ms(SAMPLE_INTERVAL_MS)
