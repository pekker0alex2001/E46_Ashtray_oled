"""One-shot CC1101 868 MHz test transmitter for Raspberry Pi Pico (MicroPython)."""

from machine import Pin, SPI
from time import sleep_ms


# Pico / Pico W SPI0 defaults used by this example.
PIN_SCK = 18
PIN_MOSI = 19
PIN_MISO = 16
PIN_CS = 17

# CC1101 SPI commands and registers.
SRES = 0x30
SIDLE = 0x36
SFTX = 0x3B
STX = 0x35
PATABLE = 0x3E
TXFIFO = 0x3F


class CC1101:
    def __init__(self):
        self.cs = Pin(PIN_CS, Pin.OUT, value=1)
        self.spi = SPI(
            0,
            baudrate=1_000_000,
            polarity=0,
            phase=0,
            sck=Pin(PIN_SCK),
            mosi=Pin(PIN_MOSI),
            miso=Pin(PIN_MISO),
        )
        self.reset()
        self.configure()

    def strobe(self, command):
        self.cs.value(0)
        self.spi.write(bytes((command,)))
        self.cs.value(1)
        sleep_ms(1)

    def write_register(self, address, value):
        self.cs.value(0)
        self.spi.write(bytes((address, value)))
        self.cs.value(1)

    def write_burst(self, address, data):
        self.cs.value(0)
        self.spi.write(bytes((address | 0x40,)) + data)
        self.cs.value(1)

    def reset(self):
        self.cs.value(1)
        sleep_ms(5)
        self.cs.value(0)
        sleep_ms(1)
        self.cs.value(1)
        sleep_ms(1)
        self.cs.value(0)
        self.spi.write(bytes((SRES,)))
        sleep_ms(1)
        self.cs.value(1)
        sleep_ms(5)

    def configure(self):
        # 868.35 MHz for the common 26 MHz crystal: FREQ = 0x2165E8.
        self.write_register(0x0D, 0x21)  # FREQ2
        self.write_register(0x0E, 0x65)  # FREQ1
        self.write_register(0x0F, 0xE8)  # FREQ0

        # Variable-length packet mode with hardware CRC. Other modem settings
        # remain at CC1101 reset defaults (2-FSK, 1.2 kBaud, 26 MHz crystal).
        self.write_register(0x06, 0x3D)  # PKTLEN
        self.write_register(0x07, 0x04)  # PKTCTRL1
        self.write_register(0x08, 0x05)  # PKTCTRL0

        # Low-power PA table entry; actual output depends on the RF module.
        self.write_burst(PATABLE, bytes((0x50,)))

    def transmit(self, payload):
        if not payload or len(payload) > 61:
            raise ValueError("Payload must contain 1 to 61 bytes")

        self.strobe(SIDLE)
        self.strobe(SFTX)
        self.write_burst(TXFIFO, bytes((len(payload),)) + payload)
        self.strobe(STX)

        # Reset-default rate is 1.2 kBaud. Give the short packet time to finish.
        sleep_ms(300)
        self.strobe(SIDLE)
        self.strobe(SFTX)


def main():
    print("Pico + CC1101 one-shot test transmitter")
    print("Frequency: 868.35 MHz; modulation: 2-FSK; rate: 1.2 kBaud")
    print("Type T and press Enter to send one test packet.")
    radio = CC1101()

    while True:
        command = input("> ").strip().lower()
        if command == "t":
            radio.transmit(b"Pico CC1101 test")
            print("One test packet sent.")
        elif command in ("q", "quit", "exit"):
            print("Stopped. Press Ctrl-D to return to the REPL.")
            break
        else:
            print("Enter T to send once, or Q to stop.")


main()
