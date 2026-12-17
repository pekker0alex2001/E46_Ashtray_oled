# Pico CC1101 standalone test

This is a separate MicroPython program for a Raspberry Pi Pico or Pico W. It sends one ordinary test data packet when you enter `T` in the REPL. It does not use or modify the OLED/Pico application. The packet contents are the fixed text `Pico CC1101 test`.

The linked HESTORE board is specified as a 433 MHz CC1101 module. Its listed supply range is 1.8-3.6 V, so power it from the Pico's **3V3(OUT)** pin. Never connect its VCC or signal pins to 5 V. The code can set the CC1101 chip to 868.35 MHz, but this 433 MHz module's RF matching and antenna are not specified for 868 MHz; use a module and antenna designed for 868 MHz for a reliable test.

## Wiring

| CC1101 | Pico / Pico W |
| --- | --- |
| VCC | 3V3(OUT) |
| GND | GND |
| SCK / SCLK | GP18 (SPI0 SCK) |
| SI / MOSI | GP19 (SPI0 TX) |
| SO / MISO | GP16 (SPI0 RX) |
| CSN / CS | GP17 |
| GDO0 | Not connected |

Module pin order varies between breakouts. Confirm the printed labels before powering it. Keep the antenna attached for transmission.

## Run

1. Install MicroPython on the Pico if it is not already installed.
2. Open `main.py` in Thonny, select the Pico interpreter, and choose **Run current script**.
3. In the MicroPython shell, type `T` and press Enter to transmit exactly one packet. Type `Q` to stop the loop.

The radio is configured for 868.35 MHz with the common 26 MHz CC1101 crystal and reset-default 2-FSK settings (1.2 kBaud). A matching CC1101 receiver must use the same frequency, modulation, packet format, sync word, and data rate to decode the message. This minimal example is intended for a nearby bench receiver; it does not implement a receiver.

Use only on a frequency and at a power/duty cycle permitted where you operate. The code only sends its fixed test packet; it does not capture, replay, or emulate garage remote-control signals.
