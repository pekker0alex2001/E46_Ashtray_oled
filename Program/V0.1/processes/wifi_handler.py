import network
import ujson
import uasyncio as asyncio
from global_variables import state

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

    except (KeyError, TypeError,):
        raise RuntimeError("Wi-Fi config needs ssid, password, and channel")

    if not isinstance(ssid, str) or not isinstance(password, str):
        raise RuntimeError("Wi-Fi ssid and password must be strings")

    if not isinstance(channel, int):
        raise RuntimeError("Wi-Fi channel must be an integer")

    return ssid, password, channel

SSID, PASSWORD, CHANNEL = _load_wifi_config()

_ap = None
_ap_running = False
_web_server = None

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
            }
            body = ujson.dumps(data)
            if isinstance(body, str):
                body = body.encode()
            writer.write(b"HTTP/1.0 200 OK\r\nContent-Type: application/json\r\nCache-Control: no-store\r\nConnection: close\r\nContent-Length: " + str(len(body)).encode() + b"\r\n\r\n")
            writer.write(body)
            await writer.drain()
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
        print("Web client error:", error)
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
        print("Web page available at http://" + get_ip() + "/")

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
        # Configure the AP before activating it.
        if not ap.active():
            _configure_ap(ap)
            ap.active(True)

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

def _disable_hotspot():

    global _ap_running
    ap = _get_ap()

    if ap is not None:
        try:
            ap.active(False)
        except Exception:
            pass

    _ap_running = False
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
    this task/service rather than in buttons.py.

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

    while True:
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
                    print(f"Wifi hotspot started")
                    print("Wireless config:", get_ip())
                    try:
                        await _start_web_server()
                    except Exception as error:
                        print("Unable to start web server:", error)

            else:
                await _stop_web_server()
                _disable_hotspot()
                print(f"Wifi hotspot stopped")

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
