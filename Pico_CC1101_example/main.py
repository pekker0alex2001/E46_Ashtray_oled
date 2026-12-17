"""Send the Marantec key stored in key.txt with a CC1101.

Target: Raspberry Pi Pico / Pico W running MicroPython.
The CC1101 is driven directly over SPI; no third-party modules are needed.
"""

from machine import Pin, SPI
import time


# Wiring: Pico SPI0 GP18=SCK, GP19=MOSI, GP16=MISO, GP17=CSn.
# CC1101 GDO0 (async TX data input) connects to GP20.
# A normally-open pushbutton from GP15 to GND starts a transmission.
SPI_ID = 0
PIN_SCK = 18
PIN_MOSI = 19
PIN_MISO = 16
PIN_CSN = 17
PIN_GDO0 = 20
PIN_BUTTON = 15

DEFAULT_FREQUENCY_HZ = 868350000
BIT_COUNT = 49
HALF_BIT_US = 1000
HEADER_LOW_US = 10000
REPEATS = 3
INTER_FRAME_GAP_US = 20000
# Set to 150 temporarily to test for an RF carrier with a spectrum/frequency
# analyzer. Leave at 0 for normal operation.
RF_CARRIER_TEST_MS = 0

# CC1101 register addresses and strobes.
IOCFG0 = 0x02
FIFOTHR = 0x03
PKTCTRL0 = 0x08
FSCTRL1 = 0x0B
FREQ2 = 0x0D
FREQ1 = 0x0E
FREQ0 = 0x0F
MDMCFG4 = 0x10
MDMCFG3 = 0x11
MDMCFG2 = 0x12
MDMCFG1 = 0x13
MDMCFG0 = 0x14
MCSM0 = 0x18
FOCCFG = 0x19
BSCFG = 0x1A
AGCCTRL2 = 0x1B
AGCCTRL1 = 0x1C
AGCCTRL0 = 0x1D
FREND1 = 0x21
FREND0 = 0x22
FSCAL3 = 0x23
FSCAL2 = 0x24
FSCAL1 = 0x25
FSCAL0 = 0x26
TEST2 = 0x2C
TEST1 = 0x2D
TEST0 = 0x2E
PATABLE = 0x3E

SRES = 0x30
SFSTXON = 0x31
SXOFF = 0x32
SCAL = 0x33
SRX = 0x34
STX = 0x35
SIDLE = 0x36
SFRX = 0x3A
SFTX = 0x3B
MARCSTATE = 0x35


def load_key(path="key.txt"):
    """Read Frequency, Bit and Key fields from a Flipper .sub key file."""
    try:
        file = open(path, "r")
    except OSError:
        # FAT filesystems are case-insensitive; this also handles host copies
        # that preserve the existing repository's Key.txt capitalization.
        file = open("Key.sub", "r")

    frequency = DEFAULT_FREQUENCY_HZ
    bits = None
    key = None
    try:
        for line in file:
            line = line.strip()
            if line.startswith("Frequency:"):
                frequency = int(line.split(":", 1)[1].strip())
            elif line.startswith("Bit:"):
                bits = int(line.split(":", 1)[1].strip())
            elif line.startswith("Key:"):
                key = int(line.split(":", 1)[1].replace(" ", ""), 16)
    finally:
        file.close()

    if bits != BIT_COUNT:
        raise ValueError("Expected a Marantec key with exactly 49 bits")
    if key is None or key < 0 or key >= (1 << bits):
        raise ValueError("Missing key or key does not fit the declared bit count")
    if frequency < 300000000 or frequency > 928000000:
        raise ValueError("Frequency is outside the CC1101 tuning range")
    return frequency, bits, key


class CC1101:
    """Small CC1101 SPI driver configured for OOK asynchronous transmission."""

    def __init__(self, spi, csn, miso, data_pin, frequency_hz):
        self.spi = spi
        self.csn = csn
        self.miso = miso
        self.data = data_pin
        self.frequency_hz = frequency_hz
        self.csn.value(1)
        self.data.value(0)
        self.reset()
        self.configure()

    def _wait_ready(self):
        # SO/MISO goes low when the CC1101 is ready. Read the pin directly:
        # clocking SPI here would send a byte and consume the command that
        # follows (for example STX).
        deadline = time.ticks_add(time.ticks_ms(), 100)
        while self.miso.value():
            if time.ticks_diff(deadline, time.ticks_ms()) <= 0:
                raise OSError("CC1101 did not become ready")

    def _strobe(self, command):
        self.csn.value(0)
        self._wait_ready()
        self.spi.write(bytes((command,)))
        self.csn.value(1)

    def _write_reg(self, address, value):
        self.csn.value(0)
        self._wait_ready()
        self.spi.write(bytes((address, value & 0xFF)))
        self.csn.value(1)

    def _write_burst(self, address, values):
        self.csn.value(0)
        self._wait_ready()
        self.spi.write(bytes((address | 0x40,)) + bytes(values))
        self.csn.value(1)

    def _read_status(self, address):
        self.csn.value(0)
        self._wait_ready()
        self.spi.write(bytes((address | 0xC0,)))
        value = self.spi.read(1, 0xFF)[0]
        self.csn.value(1)
        return value

    def reset(self):
        self.csn.value(1)
        time.sleep_us(5)
        self.csn.value(0)
        time.sleep_us(10)
        self.csn.value(1)
        time.sleep_us(40)
        self.csn.value(0)
        self._wait_ready()
        self.spi.write(bytes((SRES,)))
        self.csn.value(1)
        time.sleep_ms(5)

    def configure(self):
        # CC1101 frequency word: fRF = fXOSC * FREQ / 2^16 (26 MHz crystal).
        freq_word = (self.frequency_hz * 65536 + 13000000) // 26000000
        regs = (
            (IOCFG0, 0x2D),       # Async TX data input on GDO0
            (FIFOTHR, 0x07),
            (PKTCTRL0, 0x32),     # asynchronous serial mode
            (FSCTRL1, 0x06),
            (FREQ2, (freq_word >> 16) & 0xFF),
            (FREQ1, (freq_word >> 8) & 0xFF),
            (FREQ0, freq_word & 0xFF),
            (MDMCFG4, 0xF5),
            (MDMCFG3, 0x83),
            (MDMCFG2, 0x30),      # ASK/OOK, no hardware Manchester coding
            (MDMCFG1, 0x22),
            (MDMCFG0, 0xF8),
            (MCSM0, 0x18),
            (FOCCFG, 0x16),
            (BSCFG, 0x6C),
            (AGCCTRL2, 0x43),
            (AGCCTRL1, 0x40),
            (AGCCTRL0, 0x91),
            (FREND1, 0x56),
            (FREND0, 0x11),
            (FSCAL3, 0xE9),
            (FSCAL2, 0x2A),
            (FSCAL1, 0x00),
            (FSCAL0, 0x1F),
            (TEST2, 0x81),
            (TEST1, 0x35),
            (TEST0, 0x09),
        )
        self._strobe(SIDLE)
        for address, value in regs:
            self._write_reg(address, value)
        # OOK uses PATABLE[0] for logic 0 and PATABLE[1] for logic 1.
        # Set logic 0 to no carrier and logic 1 to 0 dBm at 868 MHz.
        self._write_burst(PATABLE, (0x00, 0x50))
        self._strobe(SCAL)
        time.sleep_ms(2)

    def start_tx(self):
        self.data.value(0)
        self._strobe(SIDLE)
        self._strobe(SFTX)
        self._strobe(STX)
        # With FS_AUTOCAL enabled, STX can first enter calibration. Wait for
        # the state machine to report TX before sending the timed data.
        deadline = time.ticks_add(time.ticks_ms(), 100)
        while True:
            state = self._read_status(MARCSTATE) & 0x1F
            if state == 0x13:
                print("CC1101 MARCSTATE: 0x13 (TX)")
                return
            if time.ticks_diff(deadline, time.ticks_ms()) <= 0:
                raise OSError("CC1101 did not enter TX; MARCSTATE=0x{:02X}".format(state))
            time.sleep_ms(1)

    def stop_tx(self):
        self.data.value(0)
        self._strobe(SIDLE)


def send_marantec(radio, key, bits):
    """Transmit the 49-bit MSB-first Manchester waveform used by Marantec."""
    for _ in range(REPEATS):
        # Flipper's Marantec encoder uses a 10 ms low header in place of the
        # first Manchester half-bit. A 0 is high/low; a 1 is low/high.
        radio.data.value(0)
        time.sleep_us(HEADER_LOW_US)
        for bit_index in range(bits - 1, -1, -1):
            bit = (key >> bit_index) & 1
            first_level = 0 if bit else 1
            second_level = 1 - first_level

            # The first half of the first bit is replaced by the long header.
            if bit_index != bits - 1:
                radio.data.value(first_level)
                time.sleep_us(HALF_BIT_US)
            radio.data.value(second_level)
            time.sleep_us(HALF_BIT_US)

    # Keep repeat headers separate: an inter-frame low gap here would merge
    # with the next 10 ms low header and make it too long for Marantec decode.
    radio.data.value(0)
    time.sleep_us(INTER_FRAME_GAP_US)


def main():
    frequency, bits, key = load_key()
    miso = Pin(PIN_MISO)
    spi = SPI(
        SPI_ID,
        baudrate=1000000,
        polarity=0,
        phase=0,
        sck=Pin(PIN_SCK),
        mosi=Pin(PIN_MOSI),
        miso=miso,
    )
    csn = Pin(PIN_CSN, Pin.OUT, value=1)
    data = Pin(PIN_GDO0, Pin.OUT, value=0)
    button = Pin(PIN_BUTTON, Pin.IN, Pin.PULL_UP)

    radio = CC1101(spi, csn, miso, data, frequency)
    print("CC1101 ready at {} MHz; press GP{} to transmit.".format(
        frequency / 1000000, PIN_BUTTON
    ))

    while True:
        if button.value() == 0:
            time.sleep_ms(30)  # debounce
            if button.value() == 0:
                print("Transmitting {}-bit key".format(bits))
                radio.start_tx()
                try:
                    # Send the real frame first so an optional diagnostic
                    # carrier cannot stretch or corrupt its 10 ms header.
                    send_marantec(radio, key, bits)
                    if RF_CARRIER_TEST_MS:
                        print("Carrier diagnostic: {} ms".format(RF_CARRIER_TEST_MS))
                        radio.data.value(1)
                        time.sleep_ms(RF_CARRIER_TEST_MS)
                        radio.data.value(0)
                        time.sleep_ms(20)
                    print("RF frames finished")
                finally:
                    radio.stop_tx()
                while button.value() == 0:
                    time.sleep_ms(10)
                time.sleep_ms(30)
        time.sleep_ms(10)


try:
    main()
except Exception as error:
    print("Stopped:", error)
    raise
