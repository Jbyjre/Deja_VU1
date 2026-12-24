"""
The printer's screen, touch panel and backlight, read and written with the standard library only.

  Display    /dev/fb0, the framebuffer the U1's display driver (rockchipdrmfb) offers: 480x320, 32 bits a pixel.
             Size, line length and colour order come from /sys/class/graphics/fb0, never assumed.
  Touch      /dev/input/event0 (the TLSC6x panel), Linux input events; the axis ranges come from the device.
  Backlight  /sys/class/backlight/backlight (brightness 0-255, bl_power 0 on / 4 off).

Each can be overridden in settings.json (fb, touch, swap_xy, invert_x, invert_y) for a panel that reports
differently. Nothing here is written anywhere but those device files.
"""

import fcntl
import mmap
import os
import select
import struct

EV_SYN, EV_KEY, EV_ABS = 0, 1, 3
ABS_X, ABS_Y, ABS_MT_X, ABS_MT_Y, ABS_MT_TRACKING_ID = 0x00, 0x01, 0x35, 0x36, 0x39
BTN_TOUCH = 0x14A
_EVENT = struct.Struct("llHHi")


def _read(path, default=""):
    try:
        with open(path) as fh:
            return fh.read().strip()
    except OSError:
        return default


def wifi_level(path="/proc/net/wireless"):
    """How strong the Wi-Fi signal is, 0 to 1, from the kernel's link quality (out of 70), or None when the printer
    has no wireless link to report (a cable, Wi-Fi switched off, or not a Linux machine)."""
    for line in _read(path).splitlines()[2:]:
        name, _, rest = line.partition(":")
        parts = rest.split()
        if name.strip() and len(parts) >= 2:
            try:
                return max(0.0, min(1.0, float(parts[1].rstrip(".")) / 70.0))
            except ValueError:
                return None
    return None


def has_route(path="/proc/net/route"):
    """True when the printer has a default route (a way out of its own network), False when it has none, None when
    this can't be read. It says nothing about the internet itself: it is a read of the printer's own routing table."""
    lines = _read(path).splitlines()[1:]
    if not lines:
        return None
    for line in lines:
        cols = line.split()
        if len(cols) >= 4 and cols[1] == "00000000":
            try:
                if int(cols[3], 16) & 1:
                    return True
            except ValueError:
                continue
    return False


_B5 = bytes(v >> 3 for v in range(256))              # blue's top 5 bits, low byte bits 0-4
_G_LO = bytes((v & 0x1C) << 3 for v in range(256))    # green's middle 3 bits, low byte bits 5-7
_G_HI = bytes(v >> 5 for v in range(256))             # green's top 3 bits, high byte bits 0-2
_R5 = bytes(v & 0xF8 for v in range(256))             # red's top 5 bits, high byte bits 3-7


def _or(a, b):
    return (int.from_bytes(a, "little") | int.from_bytes(b, "little")).to_bytes(len(a), "little")


def to_rgb565(buf, w, rows, stride, height):
    """A 32-bit BGRX picture as 16-bit RGB565 for a panel that wants it. Done with byte tables and whole-buffer
    operations, so the per-pixel work happens in C: a pixel loop in Python takes most of a second on the printer."""
    blue, green, red = bytes(buf[0::4]), bytes(buf[1::4]), bytes(buf[2::4])
    lo = _or(blue.translate(_B5), green.translate(_G_LO))
    hi = _or(red.translate(_R5), green.translate(_G_HI))
    packed = bytearray(len(lo) * 2)
    packed[0::2] = lo
    packed[1::2] = hi
    row = w * 2
    if stride == row and rows == height:
        return packed
    out = bytearray(stride * height)
    for y in range(rows):
        out[y * stride:y * stride + row] = packed[y * row:(y + 1) * row]
    return out


class Framebuffer:
    def __init__(self, path="/dev/fb0"):
        name = os.path.basename(path)
        sysd = "/sys/class/graphics/" + name
        w, h = (int(v) for v in _read(sysd + "/virtual_size", "480,320").split(",")[:2])
        self.bpp = int(_read(sysd + "/bits_per_pixel", "32") or 32)
        self.stride = int(_read(sysd + "/stride", "0") or 0) or w * self.bpp // 8
        # The visible area: virtual_size can be twice the height for page flipping.
        modes = _read(sysd + "/modes", "")
        if modes and ":" in modes:
            try:
                vis = modes.split(":")[1].split("p")[0].split("x")
                w, h = int(vis[0]), int(vis[1])
            except (IndexError, ValueError):
                pass
        self.w, self.h = w, h
        if self.bpp not in (16, 32):
            raise RuntimeError("Unsupported framebuffer depth: %d bits" % self.bpp)
        self.fd = os.open(path, os.O_RDWR)
        self.map = mmap.mmap(self.fd, self.stride * self.h, mmap.MAP_SHARED,
                             mmap.PROT_WRITE | mmap.PROT_READ)
        self.order = "bgrx"

    def show(self, canvas):
        buf = canvas.buf
        row = canvas.w * 4
        if self.bpp == 32:
            if self.stride == row and canvas.w == self.w:
                self.map[0:row * min(self.h, canvas.h)] = buf[0:row * min(self.h, canvas.h)]
            else:
                for y in range(min(self.h, canvas.h)):
                    self.map[y * self.stride:y * self.stride + row] = buf[y * row:(y + 1) * row]
            return
        self.map[:] = to_rgb565(buf, canvas.w, min(self.h, canvas.h), self.stride, self.h)

    def close(self):
        try:
            self.map.close()
            os.close(self.fd)
        except (OSError, ValueError):
            pass


def _absinfo(fd, code):
    buf = bytearray(24)
    req = (2 << 30) | (24 << 16) | (ord("E") << 8) | (0x40 + code)
    try:
        fcntl.ioctl(fd, req, buf, True)
        _value, lo, hi = struct.unpack_from("iii", buf)
        return lo, hi
    except OSError:
        return None


class Touch:
    """Turns raw touch events into ("down"|"move"|"up", x, y) in screen pixels."""

    def __init__(self,
                 path="/dev/input/event0",
                 width=480,
                 height=320,
                 swap_xy=False,
                 invert_x=False,
                 invert_y=False):
        self.fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
        self.w, self.h = width, height
        self.swap, self.inv_x, self.inv_y = swap_xy, invert_x, invert_y
        self.rx = _absinfo(self.fd, ABS_MT_X) or _absinfo(self.fd, ABS_X) or (0, width)
        self.ry = _absinfo(self.fd, ABS_MT_Y) or _absinfo(self.fd, ABS_Y) or (0, height)
        self.raw_x = self.raw_y = 0
        self.down = False
        self.was_down = False
        self.pending = b""

    def _scale(self):
        def norm(v, rng):
            lo, hi = rng
            return (v - lo) / float(max(1, hi - lo))
        nx, ny = norm(self.raw_x, self.rx), norm(self.raw_y, self.ry)
        if self.swap:
            nx, ny = ny, nx
        if self.inv_x:
            nx = 1 - nx
        if self.inv_y:
            ny = 1 - ny
        return int(max(0, min(self.w - 1, nx * self.w))), int(max(0, min(self.h - 1, ny * self.h)))

    def wait(self, timeout):
        r, _w, _x = select.select([self.fd], [], [], timeout)
        return bool(r)

    def events(self):
        out = []
        try:
            data = self.pending + os.read(self.fd, _EVENT.size * 64)
        except BlockingIOError:
            return out
        except OSError:
            return out
        n = len(data) // _EVENT.size * _EVENT.size
        self.pending = data[n:]
        for off in range(0, n, _EVENT.size):
            _s, _u, etype, code, value = _EVENT.unpack_from(data, off)
            if etype == EV_ABS:
                if code in (ABS_MT_X, ABS_X):
                    self.raw_x = value
                elif code in (ABS_MT_Y, ABS_Y):
                    self.raw_y = value
                elif code == ABS_MT_TRACKING_ID:
                    self.down = value >= 0
            elif etype == EV_KEY and code == BTN_TOUCH:
                self.down = value != 0
            elif etype == EV_SYN and code == 0:
                x, y = self._scale()
                if self.down and not self.was_down:
                    out.append(("down", x, y))
                elif self.down:
                    out.append(("move", x, y))
                elif self.was_down:
                    out.append(("up", x, y))
                self.was_down = self.down
        return out


class Backlight:
    def __init__(self, path="/sys/class/backlight/backlight"):
        self.path = path
        self.max = int(_read(path + "/max_brightness", "255") or 255)
        self.ok = os.path.exists(path + "/brightness")

    def _write(self, name, value):
        try:
            with open(os.path.join(self.path, name), "w") as fh:
                fh.write(str(value))
        except OSError:
            pass

    def power(self, on):
        if self.ok:
            self._write("bl_power", 0 if on else 4)

    def level(self, fraction):
        if self.ok:
            self._write("brightness", max(8, int(self.max * max(0.0, min(1.0, float(fraction))))))


KDSETMODE, KDGETMODE = 0x4B3A, 0x4B3B
KD_TEXT, KD_GRAPHICS = 0, 1


class Console:
    """Keeps the printer's own text console from drawing over the screen.

    The screen's picture is drawn straight into the display's memory, and that memory is also where the system's text
    console writes its messages: a network address a router handed out, a driver notice, a login prompt. Such a line lands
    on top of the picture, at the bottom left, and stays until something draws over it. Putting the console into
    graphics mode makes it stop drawing, and switching its blinking cursor off keeps a block from flashing in a corner.
    Both stay off when the screen stops: switching the console back on redraws its text over whatever is on the screen
    by then, which can be Snapmaker's screen, and a line with an address would sit in its bottom left corner. A restart
    brings the console back (scripts/console-quiet.sh does the same for the times this program is not running).
    Everything here is best effort: a printer without a console is left alone."""

    def __init__(self,
                 devices=("/dev/tty0", "/dev/console"),
                 blink="/sys/class/graphics/fbcon/cursor_blink"):
        self.devices = devices
        self.blink = blink
        self.fd = None

    def take(self):
        """Stop the console drawing. True when it is in graphics mode now."""
        for path in self.devices:
            try:
                fd = os.open(path, os.O_RDWR | os.O_NOCTTY)
            except OSError:
                continue
            try:
                # only a real console answers this
                fcntl.ioctl(fd, KDGETMODE, bytearray(4), True)
                fcntl.ioctl(fd, KDSETMODE, KD_GRAPHICS)
            except OSError:
                os.close(fd)
                continue
            self.fd = fd
            break
        if _read(self.blink, None) is not None:
            self._set_blink("0")
        return self.fd is not None

    def give_back(self):
        """Lets go of the console. Its drawing stays off (see the class), so nothing lands on the next screen."""
        if self.fd is not None:
            try:
                os.close(self.fd)
            except OSError:
                pass
            self.fd = None

    def _set_blink(self, value):
        try:
            with open(self.blink, "w") as fh:
                fh.write(value)
        except OSError:
            pass
