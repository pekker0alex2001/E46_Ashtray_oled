"""Small in-memory log shared by the device services and debug page."""

_MAX_LOG_ENTRIES = 100
_entries = []

def add_log(message, source="system"):
    try:
        import time
        stamp = "{:02d}:{:02d}:{:02d}".format(*time.localtime()[3:6])
    except Exception:
        stamp = ""
    text = (stamp + " " + str(message)).strip()
    entry = {"source": source, "message": text}
    print("[{}] {}".format(source, text))
    _entries.append(entry)
    if len(_entries) > _MAX_LOG_ENTRIES:
        del _entries[0]

def get_logs():
    return _entries[:]
