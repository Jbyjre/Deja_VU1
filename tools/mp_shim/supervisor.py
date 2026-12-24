"""The supervisor: no typed bytes (the driver hands the firmware its commands),
and reload() is counted."""


class _Runtime:
    serial_bytes_available = 0


runtime = _Runtime()
reloads = 0


def reload():
    global reloads
    reloads += 1
