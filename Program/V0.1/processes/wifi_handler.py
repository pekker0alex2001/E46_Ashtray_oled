import network
import socket
import os
import ujson
import uasyncio as asyncio
from global_variables import state
from debug_log import add_log, get_logs
from json_handler import save_config
import mlg_logger

WIFI_CONFIG_PATH = "/webserver/wifi_config.json"
WEB_PAGE_PATH = "/webserver/test.html"
WEB_SERVER_PORT = 80

# How often the Wi-Fi service checks its requested state.
POLL_MS = 100

def _load_wifi_config():

    try:
        with open(WIFI_CONFIG_PATH, "r",) as config_file:
            config = ujson.load(config_file)

    except (OSError, ValueError,):
        raise RuntimeError("Unable to load " + WIFI_CONFIG_PATH)

    try:
        ssid = config["ssid"]
        password = config["password"]
        channel = config["channel"]
        hostname = config.get("hostname", "viwepoint")

    except (KeyError, TypeError,):
        raise RuntimeError("Wi-Fi config needs ssid, password, and channel")

    if not isinstance(ssid, str) or not isinstance(password, str):
        raise RuntimeError("Wi-Fi ssid and password must be strings")

    if not isinstance(channel, int):
        raise RuntimeError("Wi-Fi channel must be an integer")

    if not isinstance(hostname, str) or not hostname or len(hostname) > 32:
        raise RuntimeError("Wi-Fi hostname must be a non-empty string of at most 32 characters")

    hostname = hostname.lower()
    valid_chars = "abcdefghijklmnopqrstuvwxyz0123456789-"
    if hostname[0] == "-" or hostname[-1] == "-" or not all(char in valid_chars for char in hostname):
        raise RuntimeError("Wi-Fi hostname must contain only letters, numbers, and internal hyphens")

    return ssid, password, channel, hostname

SSID, PASSWORD, CHANNEL, WEB_HOSTNAME = _load_wifi_config()

_ap = None
_ap_running = False
_web_server = None
_mdns_socket = None
_dns_socket = None

MDNS_GROUP = "224.0.0.251"
MDNS_PORT = 5353
DNS_PORT = 53
LOG_FILENAME_CHARS = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.-"

def _valid_log_filename(filename):
    return (filename.endswith(".mlg") and "/" not in filename and "\\" not in filename and
            all(char in LOG_FILENAME_CHARS for char in filename))

def _decode_dns_name(packet, offset):
    labels = []
    while offset < len(packet):
        length = packet[offset]
        offset += 1
        if length == 0:
            break
        if length & 0xC0 or offset + length > len(packet):
            return None, None
        labels.append(packet[offset:offset + length].lower())
        offset += length
    return b".".join(labels), offset

def _ipv4_bytes(address):
    return bytes(int(part) for part in address.split("."))

def _make_mdns_answer(packet, address):
    if len(packet) < 17:
        return None
    flags = (packet[2] << 8) | packet[3]
    question_count = (packet[4] << 8) | packet[5]
    if flags & 0x8000 or question_count < 1:
        return None

    name, end = _decode_dns_name(packet, 12)
    if name != (WEB_HOSTNAME + ".local").encode() or end is None or end + 4 > len(packet):
        return None
    record_type = (packet[end] << 8) | packet[end + 1]
    record_class = (packet[end + 2] << 8) | packet[end + 3]
    if record_type not in (1, 255) or (record_class & 0x7FFF) != 1:
        return None

    question = packet[12:end + 4]
    octets = _ipv4_bytes(address)
    header = bytes((0, 0, 0x84, 0, 0, 1, 0, 1, 0, 0, 0, 0))
    answer = b"\xc0\x0c\x00\x01\x80\x01\x00\x00\x00\x78\x00\x04" + octets
    return header + question + answer, bool(record_class & 0x8000)

def _make_dns_answer(packet, address):
    if len(packet) < 17:
        return None
    flags = (packet[2] << 8) | packet[3]
    if flags & 0x8000 or (packet[4] == 0 and packet[5] == 0):
        return None
    name, end = _decode_dns_name(packet, 12)
    if name not in ((WEB_HOSTNAME + ".local").encode(), WEB_HOSTNAME.encode()) or end is None or end + 4 > len(packet):
        return None
    record_type = (packet[end] << 8) | packet[end + 1]
    record_class = (packet[end + 2] << 8) | packet[end + 3]
    if record_type != 1 or record_class != 1:
        return None

    question = packet[12:end + 4]
    answer = b"\xc0\x0c\x00\x01\x00\x01\x00\x00\x00\x3c\x00\x04" + _ipv4_bytes(address)
    response_flags = 0x8400 | (flags & 0x0100)
    header = packet[:2] + bytes((response_flags >> 8, response_flags & 0xFF, 0, 1, 0, 1, 0, 0, 0, 0))
    return header + question + answer

async def _mdns_task():
    global _mdns_socket
    while _mdns_socket is not None:
        try:
            packet, peer = _mdns_socket.recvfrom(512)
            result = _make_mdns_answer(packet, get_ip())
            if result:
                response, unicast_requested = result
                if peer[1] != MDNS_PORT or unicast_requested:
                    response = packet[:2] + response[2:]
                    _mdns_socket.sendto(response, peer)
                else:
                    _mdns_socket.sendto(response, (MDNS_GROUP, MDNS_PORT))
                add_log("Answered mDNS lookup for " + WEB_HOSTNAME + ".local", "wifi")
        except OSError:
            # Non-blocking socket has no packet waiting, or was closed.
            await asyncio.sleep_ms(25)
        except Exception as error:
            add_log("mDNS responder error: " + str(error), "wifi")
            await asyncio.sleep_ms(100)

def _start_mdns():
    global _mdns_socket
    if _mdns_socket is not None:
        return
    mdns = None
    stage = "socket creation"
    try:
        mdns = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        stage = "SO_REUSEADDR setup"
        mdns.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        stage = "multicast group join"
        try:
            mdns.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP,
                            _ipv4_bytes(MDNS_GROUP) + _ipv4_bytes(get_ip()))
        except (ValueError, OSError):
            # Some RP2 firmware accepts the wildcard interface only.
            mdns.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP,
                            _ipv4_bytes(MDNS_GROUP) + _ipv4_bytes("0.0.0.0"))
        stage = "multicast TTL setup"
        mdns.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 255)
        stage = "port bind"
        mdns.bind(("0.0.0.0", MDNS_PORT))
        stage = "non-blocking setup"
        mdns.setblocking(False)
        _mdns_socket = mdns
        asyncio.create_task(_mdns_task())
        add_log("mDNS responder active for " + WEB_HOSTNAME + ".local", "wifi")
    except Exception as error:
        if mdns is not None:
            try:
                mdns.close()
            except Exception:
                pass
        add_log("Unable to start mDNS responder during " + stage + ": " + repr(error), "wifi")

def _start_dns():
    global _dns_socket
    if _dns_socket is not None:
        return
    dns = None
    try:
        dns = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        dns.bind(("0.0.0.0", DNS_PORT))
        dns.setblocking(False)
        _dns_socket = dns
        asyncio.create_task(_dns_task())
        add_log("Local DNS responder active for " + WEB_HOSTNAME, "wifi")
    except Exception as error:
        if dns is not None:
            try:
                dns.close()
            except Exception:
                pass
        add_log("Unable to start local DNS responder: " + repr(error), "wifi")

async def _dns_task():
    global _dns_socket
    while _dns_socket is not None:
        try:
            packet, peer = _dns_socket.recvfrom(512)
            response = _make_dns_answer(packet, get_ip())
            if response:
                _dns_socket.sendto(response, peer)
                add_log("Answered DNS lookup for " + WEB_HOSTNAME, "wifi")
        except OSError:
            await asyncio.sleep_ms(25)
        except Exception as error:
            add_log("Local DNS responder error: " + str(error), "wifi")
            await asyncio.sleep_ms(100)

def _stop_mdns():
    global _mdns_socket
    if _mdns_socket is not None:
        try:
            _mdns_socket.close()
        except Exception:
            pass
        _mdns_socket = None
    global _dns_socket
    if _dns_socket is not None:
        try:
            _dns_socket.close()
        except Exception:
            pass
        _dns_socket = None

async def _serve_page(reader, writer):
    """Serve the test page for one HTTP client."""
    try:
        request_line = await reader.readline()
        # Consume the remaining request headers before replying.
        while True:
            line = await reader.readline()
            if not line or line == b"\r\n":
                break

        path = b"/"
        if request_line:
            parts = request_line.split()
            if len(parts) > 1:
                path = parts[1]

        if path == b"/api/live":
            data = {
                "oil_pressure": state.oil_pressure,
                "afr": state.afr,
                "lambda_value": state.lambda_value,
                "ds2_enabled": state.ds2_enabled,
                "DS2_inited": state.DS2_inited,
                "rpm": state.rpm,
                "speed": state.speed,
                "tps": state.tps,
                "maf": state.maf,
                "iat_temperature": state.iat_temperature,
                "coolant_temperature": state.coolant_temperature,
                "oil_temperature": state.oil_temperature,
                "igition_deg": state.igition_deg,
                "injection_time": state.injection_time,
                "battery_voltage": state.battery_voltage,
                "short_fuel_trim_1": state.short_fuel_trim_1,
                "short_fuel_trim_2": state.short_fuel_trim_2,
                "engine_load": state.engine_load,
                "ignition_on": state.ignition_on,
            }
            body = ujson.dumps(data)
            if isinstance(body, str):
                body = body.encode()
            writer.write(b"HTTP/1.0 200 OK\r\nContent-Type: application/json\r\nCache-Control: no-store\r\nConnection: close\r\nContent-Length: " + str(len(body)).encode() + b"\r\n\r\n")
            writer.write(body)
            await writer.drain()
            return

        if path == b"/api/debug":
            body = ujson.dumps({"logs": get_logs()})
            if isinstance(body, str):
                body = body.encode()
            writer.write(b"HTTP/1.0 200 OK\r\nContent-Type: application/json\r\nCache-Control: no-store\r\nConnection: close\r\nContent-Length: " + str(len(body)).encode() + b"\r\n\r\n")
            writer.write(body)
            await writer.drain()
            return

        if path in (b"/api/ds2/enable", b"/api/ds2/disable"):
            state.ds2_enabled = path == b"/api/ds2/enable"
            save_config()
            body = ujson.dumps({"ds2_enabled": state.ds2_enabled})
            if isinstance(body, str):
                body = body.encode()
            writer.write(b"HTTP/1.0 200 OK\r\nContent-Type: application/json\r\nCache-Control: no-store\r\nConnection: close\r\nContent-Length: " + str(len(body)).encode() + b"\r\n\r\n")
            writer.write(body)
            await writer.drain()
            return

        if path in (b"/api/logger/start", b"/api/logger/stop", b"/api/logger/status"):
            if path == b"/api/logger/start":
                mlg_logger.start_logging()
            elif path == b"/api/logger/stop":
                mlg_logger.stop_logging()
            data = {
                "active": mlg_logger.is_logging(),
                "filename": mlg_logger.current_filename(),
                "files": mlg_logger.list_logs(),
            }
            body = ujson.dumps(data)
            if isinstance(body, str):
                body = body.encode()
            writer.write(b"HTTP/1.0 200 OK\r\nContent-Type: application/json\r\nCache-Control: no-store\r\nConnection: close\r\nContent-Length: " + str(len(body)).encode() + b"\r\n\r\n")
            writer.write(body)
            await writer.drain()
            return

        if path == b"/api/info":
            body = ujson.dumps({"hostname": WEB_HOSTNAME})
            if isinstance(body, str):
                body = body.encode()
            writer.write(b"HTTP/1.0 200 OK\r\nContent-Type: application/json\r\nCache-Control: no-store\r\nConnection: close\r\nContent-Length: " + str(len(body)).encode() + b"\r\n\r\n")
            writer.write(body)
            await writer.drain()
            return

        if path.startswith(b"/api/log/delete/"):
            filename = path[len(b"/api/log/delete/"):].decode()
            if not _valid_log_filename(filename):
                status = b"400 Bad Request"
                result = {"ok": False, "error": "Invalid log filename"}
            elif filename == mlg_logger.current_filename():
                status = b"409 Conflict"
                result = {"ok": False, "error": "Stop recording before deleting this log"}
            else:
                try:
                    os.remove("/logs/" + filename)
                    add_log("Deleted MLG recording: " + filename, "logger")
                    status = b"200 OK"
                    result = {"ok": True}
                except OSError:
                    status = b"404 Not Found"
                    result = {"ok": False, "error": "Log file not found"}
            body = ujson.dumps(result)
            if isinstance(body, str):
                body = body.encode()
            writer.write(b"HTTP/1.0 " + status + b"\r\nContent-Type: application/json\r\nCache-Control: no-store\r\nConnection: close\r\nContent-Length: " + str(len(body)).encode() + b"\r\n\r\n")
            writer.write(body)
            await writer.drain()
            return

        if path.startswith(b"/logs/"):
            filename = path[6:].decode()
            if not _valid_log_filename(filename):
                writer.write(b"HTTP/1.0 404 Not Found\r\nConnection: close\r\nContent-Length: 9\r\n\r\nNot found")
                await writer.drain()
                return
            if filename == mlg_logger.current_filename():
                writer.write(b"HTTP/1.0 409 Conflict\r\nConnection: close\r\nContent-Length: 24\r\n\r\nStop logging to download")
                await writer.drain()
                return
            try:
                log_file = open("/logs/" + filename, "rb")
            except OSError:
                writer.write(b"HTTP/1.0 404 Not Found\r\nConnection: close\r\nContent-Length: 9\r\n\r\nNot found")
                await writer.drain()
                return
            writer.write(b"HTTP/1.0 200 OK\r\nContent-Type: application/octet-stream\r\nContent-Disposition: attachment; filename=\"" + filename.encode() + b"\"\r\nConnection: close\r\n\r\n")
            while True:
                chunk = log_file.read(512)
                if not chunk:
                    break
                writer.write(chunk)
                await writer.drain()
            log_file.close()
            return

        if path not in (b"/", b"/test.html"):
            writer.write(b"HTTP/1.0 404 Not Found\r\nConnection: close\r\nContent-Length: 9\r\n\r\nNot found")
            await writer.drain()
            return

        try:
            page = open(WEB_PAGE_PATH, "rb")
        except OSError:
            writer.write(b"HTTP/1.0 500 Internal Server Error\r\nConnection: close\r\nContent-Length: 14\r\n\r\nPage unavailable")
            await writer.drain()
            return

        writer.write(b"HTTP/1.0 200 OK\r\nContent-Type: text/html; charset=utf-8\r\nConnection: close\r\n\r\n")
        while True:
            chunk = page.read(512)
            if not chunk:
                break
            writer.write(chunk)
            await writer.drain()
        page.close()
    except Exception as error:
        add_log("Web client error: " + str(error), "wifi")
    finally:
        try:
            writer.close()
            await writer.wait_closed()
        except Exception:
            pass

async def _start_web_server():
    global _web_server
    if _web_server is None:
        _web_server = await asyncio.start_server(_serve_page, "0.0.0.0", WEB_SERVER_PORT)
        add_log("Web page available at http://" + WEB_HOSTNAME + ".local/ (" + str(get_ip()) + ")", "wifi")

async def _stop_web_server():
    global _web_server
    if _web_server is not None:
        _web_server.close()
        try:
            await _web_server.wait_closed()
        except AttributeError:
            pass
        _web_server = None

def _get_ap():
    global _ap

    if _ap is not None:
        return _ap

    # --------------------------------------------------------
    # Current MicroPython API
    # --------------------------------------------------------

    if hasattr(network.WLAN, "IF_AP",):
        _ap = network.WLAN(network.WLAN.IF_AP)

    # --------------------------------------------------------
    # Older Pico W API
    # --------------------------------------------------------

    elif hasattr(network, "AP_IF",):
        _ap = network.WLAN(network.AP_IF)

    return _ap

def _configure_ap(ap):

    # --------------------------------------------------------
    # Current/common Pico W API
    # --------------------------------------------------------

    try:
        ap.config(
            ssid=SSID,
            password=PASSWORD,
            channel=CHANNEL,
        )
        return

    except (TypeError, ValueError,):
        pass

    # --------------------------------------------------------
    # Older Pico W firmware
    # --------------------------------------------------------

    ap.config(
        essid=SSID,
        password=PASSWORD,
        channel=CHANNEL,
        authmode=3,
    )

def _enable_hotspot():

    global _ap_running
    ap = _get_ap()

    if ap is None:
        _ap_running = False
        state.wifi_enabled = False
        return False

    try:
        # Set before activation so firmware with mDNS support can advertise it.
        if hasattr(network, "hostname"):
            network.hostname(WEB_HOSTNAME)

        # Configure the AP before activating it.
        if not ap.active():
            _configure_ap(ap)
            ap.active(True)

        _start_mdns()
        _start_dns()

        _ap_running = True
        state.wifi_enabled = True
        return True

    except Exception:
        try:
            ap.active(False)
        except Exception:
            pass

        _ap_running = False
        state.wifi_enabled = False
        return False

def _disable_hotspot(preserve_request=False):

    global _ap_running
    _stop_mdns()
    ap = _get_ap()

    if ap is not None:
        try:
            ap.active(False)
        except Exception:
            pass

    _ap_running = False
    if not preserve_request:
        state.wifi_enabled = False

def toggle_hotspot():

    """
    Toggle the requested hotspot state.

    The Wi-Fi hardware is controlled asynchronously
    by wifi_task().
    """

    state.wifi_enabled = not state.wifi_enabled
    return state.wifi_enabled

def is_active():

    ap = _get_ap()

    if ap is None:
        return False

    try:
        return ap.active()
    except Exception:
        return False

def get_ip():

    ap = _get_ap()

    if ap is None:
        return None
    else:
        try:
            return ap.ifconfig()[0]
        except Exception:
            return "192.168.4.1"

async def wifi_task():

    """
    Persistent Wi-Fi service.

    This task is started once by main.py and remains alive
    for the lifetime of the Pico.

    The hotspot itself is enabled/disabled according to:

        state.wifi_enabled

    Future Wi-Fi functionality should be implemented in
    this task/service rather than in ui.py.

    Examples for future additions:

        - Web server
        - HTTP API
        - WebSocket server
        - Live-data webpage
        - Configuration webpage
        - DTC interface
        - Firmware update interface
        - Wi-Fi client management
    """

    global _ap_running
    last_requested_state = None
    asyncio.create_task(mlg_logger.logger_task())

    while not state.sleep_requested:
        # ----------------------------------------------------
        # Read requested state
        # ----------------------------------------------------

        requested = bool(state.wifi_enabled)

        # ----------------------------------------------------
        # Detect state changes
        # ----------------------------------------------------

        if requested != last_requested_state:
            if requested:
                if _enable_hotspot():
                    add_log("Wifi hotspot started", "wifi")
                    add_log("Wireless config: " + str(get_ip()), "wifi")
                    try:
                        await _start_web_server()
                    except Exception as error:
                        add_log("Unable to start web server: " + str(error), "wifi")

            else:
                await _stop_web_server()
                _disable_hotspot()
                add_log("Wifi hotspot stopped", "wifi")

            last_requested_state = (state.wifi_enabled)

        # ----------------------------------------------------
        # FUTURE WIFI SERVICES
        # ----------------------------------------------------
        #
        # This is where additional asynchronous Wi-Fi
        # functionality will be added later.
        #
        # For example:
        #
        # if _ap_running:
        #     await handle_web_server()
        #
        # ----------------------------------------------------

        await asyncio.sleep_ms(POLL_MS)

async def shutdown_for_sleep():
    """Stop Wi-Fi services while preserving the user's enabled setting."""
    await _stop_web_server()
    _disable_hotspot(preserve_request=True)
    mlg_logger.stop_logging()
