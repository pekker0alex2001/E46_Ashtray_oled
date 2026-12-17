# Raspberry Pi Pico + CC1101 Marantec transmitter

This folder is a standalone MicroPython example. It reads the Flipper-format
`Key.txt` file in this folder and sends its 49-bit Marantec key through a
CC1101 module when the button is pressed. It does not import code from the
rest of the repository.

## Wiring

Use a CC1101 module rated for the key file's 868.35 MHz frequency. Connect:

| Raspberry Pi Pico | CC1101 |
| --- | --- |
| 3V3(OUT) | VCC |
| GND | GND |
| GP18 / SPI0 SCK | SCK |
| GP19 / SPI0 TX | SI / MOSI |
| GP16 / SPI0 RX | SO / MISO |
| GP17 | CSN |
| GP20 | GDO0 |

Connect a normally-open pushbutton between GP15 and GND. The program enables
GP15's internal pull-up, so no external resistor is needed. Use 3.3 V logic;
do not connect a 5 V signal to a Pico pin.

## Install and run

1. Install a current MicroPython firmware for the Pico or Pico W.
2. Copy `main.py` and `Key.txt` from this folder to the Pico's root directory.
3. Reset the Pico. The program initializes the CC1101 and waits for GP15.
4. Press the button once to transmit three frames.

The loader accepts either `key.txt` or `Key.txt`; the repository's existing
file is named `Key.txt`. Edit that file on the Pico to use a different Flipper
key. The current example expects exactly 49 bits.

## Notes

- The code uses the Marantec 49-bit MSB-first Manchester format, OOK at the
  frequency declared in the file, with 1 ms half-bits and a 10 ms low header.
- For OOK, it configures the CC1101's asynchronous TX data input and PA table
  explicitly, using the 0 dBm PA table setting for 868 MHz.
- To isolate RF hardware from frame decoding, temporarily set
  `RF_CARRIER_TEST_MS = 150` near the top of `main.py`, copy it to the Pico,
  and check for a carrier at 868.35 MHz with the Flipper's Frequency Analyzer.
  The carrier check runs after the key frames. Set it back to `0` when done.
- The key in this folder is a static code. A receiver may reject repeated
  frames if its stored configuration or supported Marantec variant differs.
- Connect an antenna tuned for 868 MHz only where local radio rules allow it.
- This example is for authorized testing of equipment you own or administer.
