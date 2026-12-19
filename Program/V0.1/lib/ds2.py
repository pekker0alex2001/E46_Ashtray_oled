# SPDX-License-Identifier: MIT
#
# Copyright 2020 - Made by sorek.uk (original Arduino DS2 library)
# Original project: https://github.com/handmade0octopus/ds2
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to
# deal in the Software without restriction, including without limitation the
# rights to use, copy, modify, merge, publish, distribute, sublicense, and/or
# sell copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in
# all copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
# THE SOFTWARE.
#
# This module expects a machine.UART-like object with any(), read(), and
# write(). For BMW MS42 DS2, configure it for 9600 baud, 8 data bits,
# even parity, and one stop bit (8E1).

import time 

try:
    _ticks_ms = time.ticks_ms
    _ticks_diff = time.ticks_diff
    _ticks_add = time.ticks_add
    _sleep_ms = time.sleep_ms
except AttributeError:  # CPython fallback for local parser tests
    import time as _pytime

    def _ticks_ms():
        return int(_pytime.monotonic() * 1000)

    def _ticks_diff(a, b):
        return a - b

    def _ticks_add(a, delta):
        return a + delta

    def _sleep_ms(ms):
        _pytime.sleep(ms / 1000.0)


RECEIVE_WAITING = 0
RECEIVE_TIMEOUT = 1
RECEIVE_OK = 2
RECEIVE_BAD = 3


class DS2:
    """DS2/KWP serial protocol helper for MicroPython.

    The API follows the Arduino DS2 library where possible. Unlike the C++
    version, getString() returns a Python str and getArray() returns bytes
    unless a destination buffer is supplied.

    Typical usage::

        from machine import UART, Pin
        from ds2 import DS2
        uart = UART(1, 9600, bits=8, parity=0, stop=1,
                    tx=Pin(4), rx=Pin(5), timeout=0, timeout_char=0)
        dme = DS2(uart)
        dme.setTimeout(500)
        reply = bytearray(255)
        ok = dme.obtainValues(bytes((0x12, 0x05, 0x0B, 0x03, 0x1F)), reply)
    """

    def __init__(self, serial):
        self.serial = serial
        self.kwp = False
        self.blocking = False
        self.messageSent = False
        self.slowSend = 0
        self.device = 0
        self.echoLength = 0
        self.responseLength = 0
        self.maxDataLength = 255
        self.ackByteOffset = 2
        self.ackByte = 0xA0
        self.ackByteCheck = True
        self.timeout = 255
        self.timeStamp = _ticks_ms()
        self.commandsPerSecond = 0.0

        self._last_command = b""
        self._request_echo_length = 0
        self._echo_frame = b""
        self._echo_seen = False
        self._rx_pending = bytearray()
        self._data_length = 0
        self._request_started = _ticks_ms()
        self._last_read_status = "idle"

    # ------------------------------------------------------------------
    # Core configuration / serial helpers
    # ------------------------------------------------------------------
    def setBlocking(self, mode):
        self.blocking = bool(mode)

    def getBlocking(self):
        return self.blocking

    def setTimeout(self, timeoutMs):
        self.timeout = max(1, int(timeoutMs))

    def setAckByte(self, ack, offset, check):
        self.ackByte = int(ack) & 0xFF
        self.ackByteOffset = int(offset)
        self.ackByteCheck = bool(check)

    def setMaxDataLength(self, dataLength):
        self.maxDataLength = max(8, min(255, int(dataLength)))

    def getDevice(self):
        return self.device

    def setDevice(self, dev):
        self.device = int(dev) & 0xFF
        return self.device

    def available(self):
        try:
            return int(self.serial.any())
        except AttributeError:
            return 0

    def flush(self):
        # machine.UART.flush() is port/version dependent. Prefer it if present.
        if hasattr(self.serial, "flush"):
            try:
                self.serial.flush()
                return
            except Exception:
                pass
        if hasattr(self.serial, "txdone"):
            deadline = _ticks_add(_ticks_ms(), self.timeout)
            while not self.serial.txdone():
                if _ticks_diff(_ticks_ms(), deadline) >= 0:
                    break
                _sleep_ms(1)

    def _drain_uart(self):
        while True:
            n = self.available()
            if n <= 0:
                break
            try:
                chunk = self.serial.read(n)
            except Exception:
                chunk = None
            if not chunk:
                break

    def clearRX(self, available=None, length=None):
        """Drain UART input. Optional arguments retain the C++ overload shape."""
        if available is None or length is None:
            self._rx_pending = bytearray()
            self._drain_uart()
            return

        available = max(0, int(available))
        length = max(1, int(length))
        while len(self._rx_pending) > available:
            take = min(length, len(self._rx_pending) - available)
            del self._rx_pending[:take]
        while self.available() > available:
            n = min(length, self.available() - available)
            chunk = self.serial.read(n)
            if not chunk:
                break

    def clearData(self, data):
        n = min(len(data), self.maxDataLength)
        for i in range(n):
            data[i] = 0

    def setKwp(self, kwpSet):
        self.kwp = bool(kwpSet)
        return self.kwp

    def getKwp(self):
        return self.kwp

    def messageStatus(self):
        return self.messageSent

    def setSlowSend(self, delay=0):
        self.slowSend = max(0, int(delay))

    def getSlowSend(self):
        return self.slowSend

    def getRespondsPerSecond(self):
        return self.commandsPerSecond

    def getResponseLength(self):
        return self.responseLength

    def getEcho(self):
        return self.echoLength

    def setEcho(self, echo):
        self.echoLength = max(0, int(echo))
        return self.echoLength

    # ------------------------------------------------------------------
    # Frame helpers
    # ------------------------------------------------------------------
    def _frame_length(self, header, start=0):
        if self.kwp:
            if len(header) < start + 4:
                return None
            length = header[start + 3] + 5
            if length < 5 or length > self.maxDataLength:
                return -1
            return length
        if len(header) < start + 2:
            return None
        length = header[start + 1]
        if length < 4 or length > self.maxDataLength:
            return -1
        return length

    def _extract_frame(self):
        """Pop one complete protocol frame from the pending UART bytes."""
        buf = self._rx_pending

        if self.kwp:
            # KWP frames carry their length at byte index 3 and do not use the
            # DS2 ECU-address sync-byte rule.
            while len(buf) >= 4:
                found = False
                for start in range(0, len(buf) - 3):
                    length = buf[start + 3] + 5
                    if length < 5 or length > self.maxDataLength:
                        continue
                    if start:
                        del buf[:start]
                    found = True
                    if len(buf) < length:
                        return None
                    frame = bytes(buf[:length])
                    del buf[:length]
                    return frame
                if not found:
                    # Retain the last three bytes as they may be a partial header.
                    del buf[:-3]
                    return None
            return None

        # DS2: seek the configured ECU address, then use byte 1 as frame length.
        while buf:
            start = -1
            for i in range(len(buf)):
                if buf[i] == self.device:
                    start = i
                    break
            if start < 0:
                # Preserve a possible address byte fragment at the end only.
                if buf and buf[-1] == self.device:
                    last = buf[-1]
                    buf[:] = bytes((last,))
                else:
                    buf[:] = b""
                return None
            if start:
                del buf[:start]
            if len(buf) < 2:
                return None
            length = buf[1]
            if length < 4 or length > self.maxDataLength:
                del buf[0]
                continue
            if len(buf) < length:
                return None
            frame = bytes(buf[:length])
            buf[:] = buf[length:]  # Changed after testing with the real ECU; original: del buf[:length]
            return frame
        return None

    def _read_uart_into_pending(self):
        n = self.available()
        if n <= 0:
            return
        try:
            chunk = self.serial.read(n)
        except Exception:
            chunk = None
        if chunk:
            self._rx_pending.extend(chunk)
            # Prevent noise or a bad frame from growing memory without limit.
            if len(self._rx_pending) > self.maxDataLength * 2:
                del self._rx_pending[:-self.maxDataLength]

    def _get_response_frame(self, blocking):
        """Return (response_frame, echoed_command) or None while waiting/timed out."""
        deadline = _ticks_add(_ticks_ms(), self.timeout + (200 if self._request_echo_length > 50 else 0))

        while True:
            self._read_uart_into_pending()
            frame = self._extract_frame()
            if frame is not None:
                if (not self._echo_seen and self._last_command and
                        frame == self._last_command):
                    self._echo_seen = True
                    self._echo_frame = frame
                    if not blocking:
                        # A response may already be in _rx_pending. Continue to
                        # see whether a complete response frame is available.
                        continue
                    continue

                echoed = self._echo_frame if self._echo_seen else b""
                return frame, echoed

            if not blocking:
                return None
            if _ticks_diff(_ticks_ms(), deadline) >= 0:
                return None
            _sleep_ms(1)

    def _copy_to_data(self, data, echoed, response):
        self.clearData(data)
        total = len(echoed) + len(response)
        if total > min(len(data), self.maxDataLength):
            self._last_read_status = "bad"
            self._data_length = 0
            return False

        pos = 0
        for b in echoed:
            data[pos] = b
            pos += 1
        for b in response:
            data[pos] = b
            pos += 1

        self.echoLength = len(echoed)
        self.responseLength = total
        self._data_length = total
        return True

    def _frame_checksum_ok(self, frame):
        if not frame:
            return False
        if self.kwp:
            expected = frame[3] + 5 if len(frame) >= 4 else 0
        else:
            expected = frame[1] if len(frame) >= 2 else 0
        if expected < 1 or expected != len(frame):
            return False
        check = 0
        for b in frame:
            check ^= b
        return check == 0

    # ------------------------------------------------------------------
    # Send / receive API
    # ------------------------------------------------------------------
    def newCommand(self):
        self.clearRX()
        self.messageSent = False
        self._last_command = b""
        self._request_echo_length = 0
        self._echo_frame = b""
        self._echo_seen = False
        self._last_read_status = "idle"

    def writeData(self, data, length=0):
        raw = bytes(data)
        if self.kwp:
            if len(raw) < 4:
                return 0
            self.device = raw[1]
            declared = raw[3] + 5
        else:
            if len(raw) < 2:
                return 0
            self.device = raw[0]
            declared = raw[1]

        tx_len = int(length) if length else declared
        if tx_len <= 0 or tx_len > len(raw):
            return 0
        command = raw[:tx_len]

        self._last_command = command
        self._request_echo_length = len(command)
        self.echoLength = self._request_echo_length
        self._echo_frame = b""
        self._echo_seen = False
        self._request_started = _ticks_ms()
        self.timeStamp = self._request_started

        if self.slowSend:
            written = 0
            for b in command:
                _sleep_ms(self.slowSend)
                result = self.serial.write(bytes((b,)))
                if result is not None:
                    written += int(result)
        else:
            result = self.serial.write(command)
            written = len(command) if result is None else int(result)
        return written

    def readData(self, data):
        self._last_read_status = "waiting"
        result = self._get_response_frame(self.blocking)
        if result is None:
            if self.blocking:
                self._last_read_status = "timeout"
            return False

        response, echoed = result
        if not self._copy_to_data(data, echoed, response):
            return False

        if not self.checkData(data):
            self._last_read_status = "bad"
            return False

        self._last_read_status = "ok"
        return True

    def obtainValues(self, command, data, respLen=0):
        self.responseLength = int(respLen)
        self.clearData(data)
        self.newCommand()
        previous_blocking = self.blocking
        self.blocking = True
        try:
            sent = self.writeData(command)
            if not sent:
                self._last_read_status = "bad"
                return False
            result = self.readData(data)
            if not result:
                self.clearRX()
                return False
            return self.checkDataOk(data)
        finally:
            self.blocking = previous_blocking

    def sendCommand(self, command, respLen=0):
        if self.messageSent:
            return 0
        if respLen:
            self.responseLength = int(respLen)
        self.clearRX()
        self.messageSent = True
        sent = self.writeData(command)
        if not sent:
            self.messageSent = False
        return sent

    def receiveData(self, data):
        if not self.messageSent:
            return RECEIVE_WAITING

        result = self.readData(data)
        if result:
            self.messageSent = False
            if not self.checkDataOk(data) or self.echoLength == self.responseLength:
                return RECEIVE_BAD
            return RECEIVE_OK

        if self._last_read_status == "bad":
            self.messageSent = False
            return RECEIVE_BAD

        if _ticks_diff(_ticks_ms(), self._request_started) >= self.timeout:
            self.messageSent = False
            self._last_read_status = "timeout"
            return RECEIVE_TIMEOUT

        return RECEIVE_WAITING

    def readCommand(self, data):
        """Read one raw DS2/KWP command frame from the UART (no echo prefix)."""
        self._last_command = b""
        self._echo_frame = b""
        self._echo_seen = False
        deadline = _ticks_add(_ticks_ms(), self.timeout)

        while True:
            self._read_uart_into_pending()
            frame = self._extract_frame()
            if frame is not None:
                self.echoLength = 0
                self.responseLength = len(frame)
                self._data_length = len(frame)
                self.clearData(data)
                if len(frame) > min(len(data), self.maxDataLength):
                    return False
                data[:len(frame)] = frame
                self.device = frame[1] if self.kwp and len(frame) > 1 else frame[0]
                result = self.checkData(data)
                self._last_read_status = "ok" if result else "bad"
                return result
            if not self.blocking:
                return False
            if _ticks_diff(_ticks_ms(), deadline) >= 0:
                return False
            _sleep_ms(1)

    # ------------------------------------------------------------------
    # Validation and byte accessors
    # ------------------------------------------------------------------
    def checkData(self, data, fix=False):
        """Validate XOR checksum; with fix=True, repair an invalid frame.

        As in the Arduino API, the return value reports whether the input was
        already valid. If a checksum is repaired, the function returns False;
        calling it again then returns True.
        """
        start = 0 if fix else self.echoLength
        if start < 0 or start >= len(data):
            return False

        length = self._frame_length(data, start)
        if length is None or length < 0:
            return False
        end = start + length
        if end > len(data) or end > self._data_length and self._data_length:
            return False

        checksum = 0
        for i in range(start, end):
            checksum ^= data[i]
        if checksum == 0:
            elapsed = _ticks_diff(_ticks_ms(), self.timeStamp)
            if elapsed > 0:
                self.commandsPerSecond = 1000.0 / elapsed
            self.timeStamp = _ticks_ms()
            return True

        if fix:
            corrected = 0
            for i in range(start, end - 1):
                corrected ^= data[i]
            data[end - 1] = corrected
        return False

    def checkDataOk(self, data):
        if self.kwp:
            index = self.echoLength + 2
            if index >= len(data):
                return False
            return data[index] == self.device
        index = self.echoLength + self.ackByteOffset
        if not self.ackByteCheck:
            return True
        if index >= len(data):
            return False
        return data[index] == self.ackByte

    def _payload_index(self, offset):
        return self.echoLength + int(offset) + (4 if self.kwp else 3)

    def _check_payload_bounds(self, data, offset, width):
        if int(offset) < 0:
            raise IndexError("negative DS2 payload offset")
        frame_start = self.echoLength
        frame_len = self._frame_length(data, frame_start)
        if frame_len is None or frame_len < 0:
            raise IndexError("no valid DS2 response frame in buffer")
        payload_len = frame_len - (5 if self.kwp else 4)  # header + checksum
        if int(offset) + width > payload_len:
            raise IndexError("DS2 payload offset exceeds response payload")
        index = self._payload_index(offset)
        if index + width > len(data):
            raise IndexError("DS2 data buffer is too short")
        return index

    def getByte(self, data, offset):
        index = self._check_payload_bounds(data, offset, 1)
        return data[index]

    def getInt(self, data, offset):
        index = self._check_payload_bounds(data, offset, 2)
        return (data[index] << 8) | data[index + 1]

    def getUint64(self, data, offset, reverseEndianess=False, length=8):
        length = max(0, min(8, int(length)))
        index = self._check_payload_bounds(data, offset, length)
        raw = bytes(data[index:index + length])
        return int.from_bytes(raw, "little" if reverseEndianess else "big")

    def getString(self, data, *args):
        """Return a string from payload.

        Idiomatic: getString(data, offset, length=255)
        Compatibility form: getString(data, destination_bytearray, offset, length)
        """
        destination = None
        if args and isinstance(args[0], (bytearray, list)):
            destination = args[0]
            offset = args[1] if len(args) > 1 else 0
            length = args[2] if len(args) > 2 else 255
        else:
            offset = args[0] if len(args) > 0 else 0
            length = args[1] if len(args) > 1 else 255

        if int(length) <= 0:
            result = b""
        else:
            index = self._payload_index(offset)
            frame_start = self.echoLength
            frame_len = self._frame_length(data, frame_start)
            if frame_len is None or frame_len < 0:
                raise IndexError("no valid DS2 response frame in buffer")
            payload_len = max(0, frame_len - (5 if self.kwp else 4))
            count = min(int(length), max(0, payload_len - int(offset)))
            result = bytes(data[index:index + count]).split(b"\x00", 1)[0]

        if destination is not None:
            count = min(len(destination), len(result) + 1)
            for i in range(count):
                destination[i] = result[i] if i < len(result) else 0
            return len(result)
        # MicroPython firmware builds often omit the latin-1 codec. Map each
        # byte directly so this keeps latin-1's byte-to-codepoint behavior
        # without relying on an installed codec.
        return "".join(chr(value) for value in result)

    def getArray(self, data, *args):
        """Return payload bytes, or copy into a supplied destination buffer.

        Idiomatic: getArray(data, offset, length=255)
        Compatibility form: getArray(data, destination, offset, length)
        """
        destination = None
        if args and isinstance(args[0], (bytearray, list)):
            destination = args[0]
            offset = args[1] if len(args) > 1 else 0
            length = args[2] if len(args) > 2 else 255
        else:
            offset = args[0] if len(args) > 0 else 0
            length = args[1] if len(args) > 1 else 255

        index = self._payload_index(offset)
        frame_start = self.echoLength
        frame_len = self._frame_length(data, frame_start)
        if frame_len is None or frame_len < 0:
            raise IndexError("no valid DS2 response frame in buffer")
        payload_len = max(0, frame_len - (5 if self.kwp else 4))
        count = min(max(0, int(length)), max(0, payload_len - int(offset)))
        result = bytes(data[index:index + count])

        if destination is not None:
            for i in range(min(len(destination), len(result))):
                destination[i] = result[i]
            return min(len(destination), len(result))
        return result

    # ------------------------------------------------------------------
    # Command utility helpers
    # ------------------------------------------------------------------
    def compareCommands(self, compA, compB):
        a = bytes(compA)
        b = bytes(compB)
        if self.kwp:
            if len(a) < 4 or len(b) < 4 or a[3] != b[3]:
                return False
            length = a[3] + 5
        else:
            if len(a) < 2 or len(b) < 2 or a[1] != b[1]:
                return False
            length = a[1]
        if length > len(a) or length > len(b):
            return False
        return a[:length] == b[:length]

    def copyCommand(self, target, source):
        if self.compareCommands(target, source):
            return True
        raw = bytes(source)
        if self.kwp:
            if len(raw) < 4:
                return False
            length = raw[3] + 5
        else:
            if len(raw) < 2:
                return False
            length = raw[1]
        if length > len(raw) or length > len(target):
            return False
        target[:length] = raw[:length]
        return False
