# E46 Ashtray OLED

An in-dash display and data logger project for a BMW E46. The primary target is a Raspberry Pi Pico W running MicroPython, a 128 × 64 SH1106 OLED, two illuminated controls, analog engine sensors, and an optional DS2 K-Line interface. The repository also contains PCB and enclosure design files, a Flipper Zero DS2 emulator, and an independent Pico/CC1101 example.

> **Vehicle electronics:** This is a hobby and development project. Validate the wiring and signal conditioning for your specific car and board before connecting it to a vehicle. The Pico GPIO pins are 3.3 V only. Never connect automotive K-Line or an unconditioned 5 V sensor output directly to a Pico pin.

## As-is notice

Everything in this repository, including firmware, hardware designs, documentation, models, and example projects, is provided **“as is”**, without warranties or guarantees of any kind. You are responsible for checking that it is suitable for your use and for validating it before use.

## Project contents

| Path                                         | Contents                                                                                            |
| -------------------------------------------- | --------------------------------------------------------------------------------------------------- |
| [`Program/V0.1`](Program/V0.1)               | Main MicroPython firmware, UI, DS2/K-Line client, ADC sampling, Wi-Fi web interface, and MLG logger |
| [`Schematic`](Schematic)                     | Main board and DS2 sub-board schematics (PDF and EAGLE project)                                     |
| [`Docs/BOMs`](Docs/BOMs)                     | Main board and DS2 sub-board bills of materials                                                     |
| [`3DFiles`](3DFiles)                         | Inventor source models, assemblies, STL covers/backplanes, and PCB/CC1101 STEP models               |
| [`Docs`](Docs)                               | Development notes, a DS2 serial capture, and Pico W pinout image                                    |
| [`DS2_emulator`](DS2_emulator)               | Native Flipper Zero app that emulates the DS2 DME responses used by the Pico firmware               |
| [`Pico_CC1101_example`](Pico_CC1101_example) | Standalone MicroPython Marantec 868.35 MHz CC1101 transmitter example                               |

The main firmware is the central project. The two example directories are separate projects and are not dependencies of `Program/V0.1`.

## Main hardware

The board design is based on a Pico W. The source pin assignments in `Program/V0.1` are:

| Function                  | Pico GPIO / interface | Notes                                                                                                |
| ------------------------- | --------------------- | ---------------------------------------------------------------------------------------------------- |
| OLED SCL                  | GP13 / I2C0 SCL       | SH1106, 128 × 64, address `0x3C`                                                                     |
| OLED SDA                  | GP12 / I2C0 SDA       | I2C configured for 400 kHz                                                                           |
| Next button               | GP7                   | Input with internal pull-down                                                                        |
| Select button             | GP8                   | Input with internal pull-down                                                                        |
| Next button light         | GP2                   | Output                                                                                               |
| Select button light       | GP3                   | Output                                                                                               |
| Ignition sense            | GP6                   | Input with internal pull-down; condition the vehicle signal for 3.3 V logic                          |
| K-Line UART TX            | GP4 / UART1 TX        | 9600 baud, 8 data bits, even parity, 1 stop bit (8E1)                                                |
| K-Line UART RX            | GP5 / UART1 RX        | Connect through an automotive K-Line transceiver, such as the MC33290 circuit in the design          |
| K-Line transceiver enable | GP22                  | Drives the transceiver chip enable                                                                   |
| Oil pressure input        | GP27 / ADC1           | Firmware maps a nominal 0.5–4.5 V sensor output to pressure; provide suitable ADC scaling/protection |
| AFR input                 | GP26 / ADC0           | Firmware maps a nominal 0–5 V wideband output to AFR; provide suitable ADC scaling/protection        |

Use the schematics and BOMs as the source of truth for the complete board connections and components. Pin assignments and sensor conversions are implemented in [`ui.py`](Program/V0.1/processes/ui.py), [`ds2_handler.py`](Program/V0.1/processes/ds2_handler.py), and [`adc_handler.py`](Program/V0.1/processes/adc_handler.py).

## Main firmware features

- Menu-driven live display for oil pressure, AFR/lambda, DS2 engine data, ignition state, and settings.
- DS2 polling at 9600 8E1 through an automotive K-Line transceiver. Data is only polled while DS2 is enabled and ignition sense is active.
- Oil pressure and AFR sampling with simple averaging and conversion to engineering units.
- Optional Pico W hotspot with a small live-data/debug web interface and endpoints for toggling DS2 and managing recordings.
- MLG binary logging to `/logs` at 100 ms intervals, with files capped at 512 KiB each.
- Configurable OLED brightness, Wi-Fi, DS2, and automatic light-sleep timeout.
- Optional CC1101 garage-key action exposed in the UI when the matching radio hardware and key configuration are installed.

The DS2 decoding profile is based on a Siemens MS42 capture. ECU battery-voltage payload offsets vary by ECU ID; the code includes a small offset table and fallback. Verify payload definitions and scaling against the exact DME before relying on readings from another ECU family.

## Install the main firmware

### Requirements

- Raspberry Pi Pico W (the Wi-Fi service requires the W model).
- A MicroPython firmware build for Pico W with `uasyncio`, `network`, and standard hardware modules.
- The project hardware or equivalent OLED, buttons, appropriately conditioned sensor inputs, and optional K-Line transceiver.
- A USB connection and a MicroPython file transfer tool such as Thonny or `mpremote`.

### Copy files

1. Install MicroPython on the Pico W and connect to its filesystem over USB.
2. Copy the **contents** of `Program/V0.1` to the Pico filesystem root. Keep the directory layout, including `lib/`, `processes/`, `images/`, and `webserver/`.
3. Ensure `main.py`, `boot.py`, `config.json`, and the root-level `debug_log.py` and `mlg_logger.py` are present at the Pico root. The firmware expects the relative absolute directories `/lib`, `/processes`, `/images`, `/logs`, and `/webserver`.
4. Reset the Pico. `main.py` loads `config.json`, shows the boot logo, and starts the UI, ADC, Wi-Fi, and DS2 tasks.

The tracked `config.json` currently has `screen_enabled: true`, brightness level 2, Wi-Fi disabled, DS2 enabled, and `sleep_time: 0` (never sleep automatically). On first boot without a config file, the firmware instead creates defaults with Wi-Fi enabled, DS2 disabled, and a 30-second sleep timer. The menu saves settings back to `config.json`.

### Wi-Fi configuration

`Program/V0.1/webserver/wifi_config.json` configures the access point SSID, password, channel, and local hostname. Set your own SSID and password before enabling the hotspot, and keep personal credentials out of shared commits. The bundled config currently uses the SSID `Screen`; the hotspot is otherwise disabled by the checked-in `config.json`.

When enabled, the firmware serves the page at `http://e46.local/` where mDNS works, or at the Pico access point IP (typically `192.168.4.1`). The web interface exposes live data, debug logs, DS2 enable/disable, and MLG recording controls. API routes implemented by the firmware include `/api/live`, `/api/debug`, `/api/info`, `/api/ds2/enable`, `/api/ds2/disable`, and `/api/logger/start`, `/api/logger/stop`, `/api/logger/status`.

## Controls and operation

The OLED presents three top-level menus:

- **Live Data** — analog measurements, DS2 values, and ignition state.
- **Settings** — manual shutdown, K-Line polling, brightness, Wi-Fi hotspot, and sleep timeout.
- **Sub Ghz** — garage-key transmission through the optional CC1101 module.

Use the Next control to move through menu entries and Select to enter or activate an item. The display turns off on a requested or timed sleep; ignition, Next, or Select wakes the Pico. A zero sleep timeout disables automatic sleep. K-Line values show a status such as disabled, ignition locked, or not initialized until communication is active.

## Logging and web diagnostics

Start a recording from the web interface. The logger writes `.mlg` files into `/logs`, naming them `e46_log_0001.mlg`, etc. Files can be listed, downloaded, and deleted through the web interface; the active file must be stopped before download or deletion. Each file contains time, RPM, speed, oil pressure, AFR/lambda, throttle, temperatures, ignition, injection time, battery voltage, fuel trims, load, and ignition state.

`debug_log.py` keeps the most recent 100 runtime messages in memory and prints them to the serial console. The `.mlg` and `.sub` patterns are ignored by Git; recordings created on the Pico stay on its filesystem.

## Hardware design files

- Open the PDFs in [`Schematic`](Schematic) for readable main-board and DS2 sub-board schematics. `E46_Screen_V2.eprj2` is the EAGLE project file.
- Use the spreadsheets and Hestore text lists in [`Docs/BOMs`](Docs/BOMs) to source components.
- `3DFiles` contains editable Autodesk Inventor files (`.ipt`, `.iam`, `.ipj`) and export meshes (`.stl`). PCB and CC1101 3D references are under `3DFiles/PCBs`.
- Multiple versioned STL exports are present; check the intended assembly and revision before printing or fabricating.

## Other projects

### Flipper Zero DS2 ECU emulator

[`DS2_emulator/README.md`](DS2_emulator/README.md) documents the native Flipper app and its build/install flow. It emulates a limited DME profile for Pico DS2 development. The emulator README covers its UART settings, response frames, and limitations; it is not a full ECU replacement.

### Pico W and CC1101 example

[`Pico_CC1101_example/README.md`](Pico_CC1101_example/README.md) documents the standalone Marantec transmitter, wiring, and use. Its `main.py` is not part of the E46 firmware. The example uses an 868.35 MHz static key, so only use it with equipment you own or are authorized to test and where local radio rules permit.

## Troubleshooting

- **OLED stays blank:** Check I2C wiring, 3.3 V power, ground, SH1106 compatibility, and address `0x3C`.
- **DS2 remains uninitialized:** Confirm ignition sense is high, K-Line is enabled in the menu/config, the transceiver is powered and enabled, grounds are shared as designed, and UART TX/RX are routed correctly. Check the debug endpoint for ECU ID errors.
- **Sensor readings are wrong:** Confirm the external scaling/protection circuitry and adjust the calibration constants in `adc_handler.py` for the actual sensor and analog front end.
- **Hotspot or page is missing:** Confirm this is a Pico W, Wi-Fi is enabled in the menu/config, and `webserver/wifi_config.json` is valid and present at the corresponding Pico path.
- **No garage transmission:** The separate CC1101 module and compatible key/configuration are required; see the CC1101 driver and hardware documentation for that module.

## Development notes

The primary firmware is MicroPython and runs directly on the Pico W; it does not have a desktop build step. Edit the source under `Program/V0.1`, copy the changed files to the board, and inspect debug output over the web interface or serial connection. Keep the filesystem paths and module directories intact when deploying.
