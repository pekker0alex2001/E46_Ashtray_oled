# BMW DS2 ECU Emulator

This project now includes a native Flipper Zero application package in `flipper_app/`. The earlier JavaScript prototype remains at the project root for reference; install and use the native app.

## Build

Install the Flipper Zero uFBT toolchain, then run `ufbt` from the `flipper_app` directory. The build produces `dist/bmw_ds2_ecu.fap`. Copy that FAP to the Flipper microSD card under `/ext/apps/Tools/` and launch **BMW DS2 ECU** from the Apps menu.

## Controls

The app uses a compact scrollable parameter list with small icons on each row. Up and down select a row; right increases and left decreases the selected parameter. Holding left or right repeats the change, then increases the step size during a longer hold. The editable values appear in this order: engine speed, vehicle speed, TPS, MAF load, IAT temperature, coolant temperature, oil temperature, ignition advance, injection time, battery voltage, fuel trim 1, fuel trim 2, and engine load. RPM changes by 50, speed by 2 km/h, MAF by 2 g/s, and the remaining values by 1 unit per step. Injection time and battery voltage are displayed in 0.1 ms and 0.1 V units. Select the DS2 row and press OK to toggle emulation. Back exits.

The row symbols are drawn with the Flipper Canvas API. Directional and OK button icons are official Flipper firmware Common assets bundled into the FAP using the documented `fap_icon_assets` mechanism. The app launcher uses a new monochrome ECU icon.

## UART and K-line hardware

The app uses the Flipper USART at 9600 baud, 8 data bits, even parity, and one stop bit (8E1). The Flipper GPIO UART is 3.3 V logic. BMW DS2 uses the automotive single-wire K-line, so connect through a suitable 12 V K-line transceiver and share ground. Never connect vehicle K-line directly to Flipper GPIO. Use a current-limited bench supply and an isolated test harness during bring-up.

## Emulation profile

The app responds at DME address `0x12` to the Pico handler's ECU ID request (`12 04 00 16`) with ACK `A0` and ECU ID `1430844`, then answers the analog request `12 05 0B 03 1F` with an XOR-checksummed response containing the editable values at the same payload offsets and with inverse scaling for `processes/ds2_handler.py`. It validates total frame lengths and XOR checksums, and sends `FF` for valid unsupported commands. The ECU ID matches the value recorded in `Docs/Serial_from_ecu_read.txt` and the Pico handler's battery-offset profile. The analog payload has placeholder zero bytes for unsupported signals and is not a full or vehicle-specific DME replacement. Response layouts differ by DME family and software version; match the payload offsets and scaling to the exact diagnostic definition before using another diagnostic client. This app does not emulate engine control outputs, immobilizer functions, or safety systems.
