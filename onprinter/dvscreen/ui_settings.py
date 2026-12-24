"""
Settings on Deja Vu1's printer screen, laid out the way Snapmaker's own Settings are: Wi-Fi, Calibration, Maintenance
(the heads, Root Access, the filament sensors), Print preferences, Detection and About, then Deja Vu1's own Look, Screen
and Sound pages, and a way to Snapmaker's screen for the few jobs only it does (the head offset and flow wizards,
turning Root Access on or off, Local Update).

What the printer reports is read with one Moonraker query while one of these pages is open (stock_settings.QUERY) and
a switch sends the same command Snapmaker's screen sends (stock_settings.*_gcode). A value the printer does not report
shows as "Not reported", never as off. Wi-Fi goes through the printer's own wpa_cli (wifi.py), so a network joined
here is the one Snapmaker's screen finds when it comes back.
"""

import os

from . import icons, stock_settings
from . import wifi as wifi_mod
from .canvas import font, mix
from .ui_tube import TubePlayer

NET_LOG = os.environ.get("DEJAVU_NET_LOG", "/home/lava/printer_data/logs/dejavu1-network.log")
SETTINGS_POLL_S = 5.0          # how often an open page asks the printer again
WIFI_POLL_S = 10.0
LIVE_TABS = ("calibrate", "maint", "prefs", "detect")

# (tab, words, icon), in the order Snapmaker's Settings list them; None opens Snapmaker's screen
MENU = (
    ("wifi", "Wi-Fi", "wifi"),
    ("calibrate", "Calibration", "target"),
    ("maint", "Maintenance", "nozzle"),
    ("prefs", "Print preferences", "layers"),
    ("detect", "Print detection", "eye"),
    ("printer", "About this printer", "help"),
    ("look", "Look", "palette"),
    ("screen", "Screen", "bulb"),
    ("sound", "Sound & motion", "speaker"),
    (None, "Snapmaker's screen", "hex"),
)
TITLES = {
    "wifi": "Wi-Fi", "calibrate": "Calibration", "maint": "Maintenance",
    "prefs": "Print preferences", "detect": "Print detection", "printer": "About this printer",
    "look": "Look", "screen": "Screen", "sound": "Sound & motion", "log": "Connection log"
}
BACK_TO = {"log": "wifi"}       # pages opened from another page go back there

LETTERS = ("1234567890", "qwertyuiop", "asdfghjkl", "zxcvbnm")
SYMBOLS = ("1234567890", "!@#$%^&*()", "-_=+[]{}\\|", ";:'\",.<>?", "/`~")


def keyboard_rows(sym, shift):
    """The character keys of each row, as the keyboard shows them now."""
    if sym:
        return [SYMBOLS[1], SYMBOLS[2], SYMBOLS[3], SYMBOLS[4]]
    rows = list(LETTERS)
    if shift:
        rows = [r.upper() for r in rows]
    return rows


class SettingsPages(TubePlayer):
    printer_settings = None       # what the printer last reported for stock_settings.QUERY, or None
    wifi_state = None         # wifi.Wifi.status()
    wifi_nets = None          # the last scan, or None before the first
    wifi_busy = None          # words while a scan or a join runs
    wifi_page = 0
    kb = None                 # the keyboard: {"ssid", "text", "shift", "sym", "show", "sae"}
    root_state = (None, None)
    log_rows = None
    log_page = 0

    def settings_init(self):
        self.settings_tab = "menu"
        self._settings_last = {"stock": 0.0, "wifi": 0.0}
        # made on first use, so the simulator and the tests can put a stand-in here first
        self.wifi_link = None

    def wifi_tool(self):
        if self.wifi_link is None:
            self.wifi_link = wifi_mod.Wifi()
        return self.wifi_link

    # -- reading, one job at a time and only while a page needs it ---------------------------------------------------
    def settings_tick(self, now):
        if self.page != "settings" or self.overlay == "keyboard":
            return
        tab = self.settings_tab
        if tab in LIVE_TABS and now - self._settings_last["stock"] > SETTINGS_POLL_S:
            self._settings_last["stock"] = now
            self._once("stock", self.read_stock_settings)
        if tab in ("wifi", "printer", "menu") and now - self._settings_last["wifi"] > WIFI_POLL_S \
                and not self.wifi_busy:
            self._settings_last["wifi"] = now
            self._once("wifi", self.read_wifi_state)

    def read_stock_settings(self):
        ask = getattr(self.client, "settings_query", None)
        got = ask(stock_settings.QUERY) if ask else None
        root = (stock_settings.root_switch(), stock_settings.ssh_listening())
        with self.lock:
            if got is not None:
                self.printer_settings = got
            self.root_state = root
            self.dirty = True

    def read_wifi_state(self):
        got = self.wifi_tool().status()
        with self.lock:
            self.wifi_state = got
            if self.wifi_nets is None and got.get("available"):
                self.wifi_nets = [dict(r, signal=None, secure=True, sae_only=False, saved=True)
                                  for r in self.wifi_tool().saved()]
            self.dirty = True

    def read_log(self):
        rows = stock_settings.log_tail(NET_LOG, lines=200)
        with self.lock:
            self.log_rows = rows
            self.log_page = 0
            self.dirty = True

    # -- the menu and the page frame -----------------------------------------------------------------------------------
    def settings_title(self):
        return TITLES.get(self.settings_tab, "Settings")

    def settings_back(self):
        return BACK_TO.get(self.settings_tab, "menu")

    def page_settings(self, cv, x, y, w, h):
        tab = self.settings_tab
        if tab == "menu" or not hasattr(self, "settings_" + tab):
            self.settings_menu(cv, y, w, h)
            return
        if self.stocky():
            # the stock header already has the back arrow and this page's title
            top = y + 6
        else:
            back = self.settings_back()
            bw = 112 if back == "menu" else 92
            self.button(cv, 10, y + 4, bw, 30, "", "settings_tab", back, fontname="small")
            on = self.pressed_on("settings_tab", back)
            fg = self.c("accent") if on else self.c("text")
            icons.draw(cv, "back", 26, y + 19, 16, fg)
            cv.text(38,
                    y + 4 + (30 - font("small").line) / 2,
                    "Settings" if back == "menu" else TITLES[back],
                    fg,
                    "small",
                    maxw=bw - 32)
            cv.text(bw + 22,
                    y + 4 + (30 - font(self.fonts()["b"]).line) / 2,
                    TITLES.get(tab, ""),
                    self.c("text"),
                    self.fonts()["b"],
                    maxw=w - bw - 32)
            top = y + 40
        getattr(self, "settings_" + tab)(cv, top, w, y + h - top)

    def menu_sub(self, tab):
        if tab == "wifi":
            st = self.wifi_state or {}
            if st.get("connected"):
                return st.get("ssid") or "Connected"
            return "Not joined" if st.get("available") else None
        if tab == "printer":
            info = self.printer_info or {}
            return info.get("firmware") or None
        if tab == "look":
            return self.look.get("name")
        return None

    def settings_menu(self, cv, y, w, h):
        """Two columns of rows, in Snapmaker's order down the left, then Deja Vu1's own pages and Snapmaker's screen."""
        gap = 6
        rows = -(-len(MENU) // 2)
        rh = min(52, (h - 8 - gap * (rows - 1)) / rows)
        cw = (w - 20 - gap) / 2
        f = self.fonts()
        for i, (tab, words, icon) in enumerate(MENU):
            c, r = divmod(i, rows)
            rx, ry = 10 + c * (cw + gap), y + 4 + r * (rh + gap)
            action, arg = ("snapmaker_ask", None) if tab is None else ("settings_tab", tab)
            sub = "Its settings and wizards" if tab is None else self.menu_sub(tab)
            on = self.pressed_on(action, arg)
            self.panel(
                cv, rx, ry, cw, rh, tint=mix(self.c("panel"), self.c("text"), 0.2) if on else None
            )
            fg = self.c("accent") if on else self.c("text")
            icons.draw(cv, icon, rx + 24, ry + rh / 2, 24, fg)
            tx, tw = rx + 46, cw - 46 - 22
            wf = f["b"]
            for smaller in ("body", "small"):
                if font(wf).width(words) <= tw or wf == "small":
                    break
                wf = smaller
            if sub:
                cv.text(tx, ry + rh / 2 - font(wf).line + 2, words, self.c("text"), wf, maxw=tw)
                cv.text(tx, ry + rh / 2 + 2, sub, self.c("muted"), "small", maxw=tw)
            else:
                cv.text(tx, ry + (rh - font(wf).line) / 2, words, self.c("text"), wf, maxw=tw)
            icons.draw(cv, "chev", rx + cw - 14, ry + rh / 2, 14, self.c("muted"))
            self.hits.append((int(rx), int(ry), int(cw), int(rh), action, arg))

    # -- Wi-Fi ---------------------------------------------------------------------------------------------------------
    def settings_wifi(self, cv, y, w, h):
        f = self.fonts()
        st = self.wifi_state
        if st is not None and not st.get("available"):
            cv.paragraph(
                14, y + 6,
                "This printer's Wi-Fi tool (wpa_cli) didn't answer, so Wi-Fi can't be changed from "
                "here. Snapmaker's screen can: Settings, Wi-Fi.", self.c("muted"), w - 28, f["b"])
            self.button(cv,
                        10,
                        y + h - 44,
                        200,
                        38,
                        "Snapmaker's screen",
                        "snapmaker_ask",
                        None,
                        fontname="small")
            self.button(cv,
                        218,
                        y + h - 44,
                        150,
                        38,
                        "Connection log",
                        "settings_tab",
                        "log",
                        fontname="small")
            return
        # what the printer is on now
        card_h = 50
        self.panel(cv, 10, y, w - 20, card_h)
        level = wifi_mod.bars((st or {}).get("signal")) if (st or {}).get("connected") else 0
        icons.draw(cv, "wifi%d" % min(3, level), 34, y + card_h / 2, 24,
                   self.c("text") if (st or {}).get("connected") else self.c("muted"))
        if st is None:
            head, sub = "Reading the Wi-Fi", ""
        elif st.get("connected"):
            head = st.get("ssid") or "Connected"
            if self.net_shown() and st.get("ip"):
                sub = "Address " + st["ip"]
            elif st.get("signal") is not None:
                sub = "%d dBm" % st["signal"]
            else:
                sub = "Connected" if st.get("ip") else "Waiting for an address"
        else:
            head, sub = "Not joined to a network", "State: %s" % st.get(
                "state", "unknown").lower().replace("_", " ")
        cv.text(56, y + 7, head, self.c("text"), f["b"], maxw=w - 56 - 266)
        cv.text(56, y + 9 + font(f["b"]).line, sub, self.c("muted"), "small", maxw=w - 56 - 266)
        shown = self.net_shown()
        if st and st.get("connected"):
            self.button(cv, w - 266, y + 8, 76, 34, "Hide" if shown else "Address",
                        "hide_net" if shown else "reveal_net", None, fontname="small")
        self.button(cv,
                    w - 186,
                    y + 8,
                    84,
                    34,
                    "Scan",
                    "wifi_scan",
                    None,
                    "accent",
                    fontname="small",
                    enabled=not self.wifi_busy)
        self.button(cv, w - 96, y + 8, 76, 34, "Log", "settings_tab", "log", fontname="small")
        # the networks in reach
        ly = y + card_h + 6
        if self.wifi_busy:
            cv.text(14, ly + 4, self.wifi_busy, self.c("muted"), f["s"], maxw=w - 28)
            ly += font(f["s"]).line + 8
        nets = self.wifi_nets or []
        if not nets and not self.wifi_busy:
            cv.paragraph(14, ly + 4, "Press Scan to list the networks this printer can reach.",
                         self.c("muted"), w - 28, f["s"])
            return
        rh = 34
        room = int((y + h - ly) // (rh + 4))
        per = max(1, room if len(nets) <= room else room - 1)
        pages = max(1, -(-len(nets) // per))
        self.wifi_page = min(self.wifi_page, pages - 1)
        for i, net in enumerate(nets[self.wifi_page * per:(self.wifi_page + 1) * per]):
            ry = ly + i * (rh + 4)
            self.net_row(cv, 10, ry, w - 20, rh, net)
        if pages > 1:
            by = y + h - rh
            self.button(cv, 10, by, 110, rh - 2, "Previous", "wifi_page", -1, fontname="small",
                        enabled=self.wifi_page > 0)
            cv.text_center(w / 2, by + (rh - font("small").line) / 2, "%d of %d" %
                           (self.wifi_page + 1, pages), self.c("muted"), "small")
            self.button(cv, w - 120, by, 110, rh - 2, "Next", "wifi_page", 1, fontname="small",
                        enabled=self.wifi_page < pages - 1)

    def net_row(self, cv, x, y, w, h, net):
        on = self.pressed_on("wifi_pick", net["ssid"])
        self.panel(cv, x, y, w, h, tint=mix(self.c("panel"), self.c("text"), 0.2) if on else None)
        lvl = wifi_mod.bars(net.get("signal"))
        icons.draw(cv, "wifi%d" % min(3, lvl), x + 20, y + h / 2, 20,
                   self.c("text") if net.get("signal") is not None else self.c("muted"))
        tags = []
        if net.get("current"):
            tags.append("Connected")
        elif net.get("saved"):
            tags.append("Saved")
        if not net.get("secure"):
            tags.append("Open")
        tag = " · ".join(tags)
        tw = font("small").width(tag) + 14 if tag else 0
        cv.text(x + 40,
                y + (h - font("body").line) / 2,
                net["ssid"],
                self.c("text"),
                "body",
                maxw=w - 50 - tw)
        if tag:
            cv.text(x + w - tw, y + (h - font("small").line) / 2, tag,
                    self.c("accent") if net.get("current") else self.c("muted"), "small")
        self.hits.append((int(x), int(y), int(w), int(h), "wifi_pick", net["ssid"]))

    def overlay_wifi_net(self, cv):
        f = self.fonts()
        net = next((n for n in self.wifi_nets or [] if n["ssid"] == self.overlay_arg), None) or \
            {"ssid": self.overlay_arg or "", "saved": False, "current": False, "secure": True}
        x, y, w = self.sheet(cv, 30)
        cv.text(x, y, net["ssid"], self.c("text"), f["t"], maxw=w)
        st = self.wifi_state or {}
        if net.get("current"):
            words = "The printer is on this network%s." % (
                ", address " + st["ip"] if st.get("ip") and self.net_shown() else ""
            )
        elif net.get("saved"):
            words = "Saved on this printer. Connect switches to it; if it can't join, it goes back to the network " \
                    "it has now."
        elif net.get("secure"):
            words = "Connect asks for the password. The network is saved only once the printer has joined it."
        else:
            words = "An open network: anyone near it can see what goes over it."
        cv.paragraph(x, y + 36, words, self.c("muted"), w, f["b"])
        by = self.h - 30 - 54
        bw = (w - 16) / 3
        if net.get("saved"):
            self.button(cv,
                        x,
                        by,
                        bw,
                        44,
                        "Sure? Forget" if self._forget_sure == net["ssid"] else "Forget",
                        "wifi_forget",
                        net["ssid"],
                        "danger",
                        fontname="small")
        if not net.get("current"):
            self.button(cv, x + bw + 8, by, bw, 44, "Connect", "wifi_connect", net["ssid"],
                        "accent")
        self.button(cv, x + 2 * (bw + 8), by, bw, 44, "Close", "close")

    _forget_sure = None

    # -- the keyboard ------------------------------------------------------------------------------------------------
    def overlay_keyboard(self, cv):
        kb = self.kb or {}
        self.hits = []
        cv.gradient(0, 0, self.w, self.h, mix(self.c("wall_top"), (0, 0, 0), 0.45),
                    mix(self.c("wall_bottom"), (0, 0, 0), 0.45))
        cv.text(
            10, 6, "Password for %s" % kb.get("ssid", ""), self.c("text"), "body", maxw=self.w - 20
        )
        # the field: dots unless Show is on; the end shows when it is longer than the field
        fy, fh = 30, 34
        cv.rrect(10,
                 fy,
                 self.w - 20,
                 fh,
                 8,
                 mix(self.c("panel"), (0, 0, 0), 0.2),
                 border=self.c("accent"))
        text = kb.get("text", "")
        shown = text if kb.get("show") else "•" * len(text)
        while shown and font("body").width(shown) > self.w - 44:
            shown = shown[1:]
        cv.text(20, fy + (fh - font("body").line) / 2, shown or " ", self.c("text"), "body")
        cx = 20 + font("body").width(shown) + 1
        cv.fill(int(cx), fy + 7, 2, fh - 14, self.c("accent"))
        count = "%d" % len(text)
        cv.text(self.w - 20 - font("small").width(count), fy + (fh - font("small").line) / 2, count,
                self.c("muted"), "small")
        # the keys
        gap, kh = 4, 36
        unit = (self.w - 20 - 9 * gap) / 10.0
        top = fy + fh + 8
        rows = keyboard_rows(kb.get("sym"), kb.get("shift"))
        for r, keys in enumerate(rows):
            ky = top + r * (kh + gap)
            if r == 3:
                extra = [] if kb.get("sym") else [("shift", "Shift", 1.5)]
                width = len(keys) + sum(e[2] for e in extra) + 1.5
            else:
                extra, width = [], len(keys)
            used = width * unit + (len(keys) + len(extra) + (1 if r == 3 else 0) - 1) * gap
            kx = 10 + (self.w - 20 - used) / 2
            for name, label, span in extra:
                kw = span * unit + (span - 1) * gap
                self.button(cv, kx, ky, kw, kh, label, "kb_shift", None,
                            "selected" if kb.get("shift") else "normal", fontname="small")
                kx += kw + gap
            for ch in keys:
                self.button(cv, kx, ky, unit, kh, ch, "kb_key", ch, fontname="body")
                kx += unit + gap
            if r == 3:
                kw = 1.5 * unit + 0.5 * gap
                self.button(cv, kx, ky, kw, kh, "←", "kb_back", None, fontname="body")
        by = top + 4 * (kh + gap)
        bh = self.h - by - 6
        spans = (("123 #" if not kb.get("sym") else "abc", "kb_sym", 1.6, "normal"),
                 ("Hide" if kb.get("show") else "Show", "kb_show", 1.3, "normal"),
                 ("Space", "kb_key", 3.1, "normal"),
                 ("Cancel", "kb_cancel", 1.6, "normal"),
                 ("Connect", "kb_ok", 2.4, "accent"))
        total = sum(s[2] for s in spans)
        free = self.w - 20 - gap * (len(spans) - 1)
        kx = 10
        for label, action, span, kind in spans:
            kw = free * span / total
            arg = " " if label == "Space" else None
            self.button(cv, kx, by, kw, bh, label, action, arg, kind, fontname="small")
            kx += kw + gap

    # -- Calibration ---------------------------------------------------------------------------------------------------
    def settings_calibrate(self, cv, y, w, h):
        f = self.fonts()
        busy = self.state.get("state") in ("printing", "paused")
        tiles = [("Bed leveling", "bed", "calib_ask", "mesh", "normal", "Map the bed"),
                 ("Vibration", "fan", "calib_ask", "shaper", "normal", "Smooth moves"),
                 ("Heater tune", "heat", "calibrate_open", None, "normal", "Head or bed"),
                 ("Head offsets", "axes", "snapmaker_ask", None, "normal", "Snapmaker's")]
        th = int(max(46, min(64, h - 3 * 36 - 12 - 8 - font("small").line - 4)))
        if busy:
            cv.paragraph(
                14,
                y + 4,
                "Calibration waits until the print has ended. The switches below still work.",
                self.c("muted"),
                w - 28,
                f["s"],
                max_lines=2)
        else:
            self.tile_grid(cv, 10, y, w - 20, th, tiles, 4, max_h=th, min_h=th)
        ty = y + (2 * font(f["s"]).line + 8 if busy else th + 8)
        cv.text(14, ty, "Before every print", self.c("muted"), "small")
        prefs = stock_settings.preferences(self.printer_settings, stock_settings.CALIBRATE_FIRST)
        rows = [(field, label, prefs[field])
                for field, _word, label in stock_settings.CALIBRATE_FIRST]
        sy = ty + font("small").line + 4
        self.switch_rows(cv, 10, sy, w - 20, y + h - sy, rows, "pref_set", cols=1)

    def switch_rows(self, cv, x, y, w, h, rows, action, cols=2, row_h=None):
        """Cards with a switch: (key, words, True | False | None). None reads 'Not reported' and a press turns it on."""
        n = len(rows)
        lines = -(-n // cols)
        gap = 6
        rh = row_h or max(34, min(46, (h - gap * (lines - 1)) / max(1, lines)))
        cw = (w - gap * (cols - 1)) / cols
        f = self.fonts()["s"]
        for i, (key, words, on) in enumerate(rows):
            r, c = divmod(i, cols)
            rx, ry = x + c * (cw + gap), y + r * (rh + gap)
            if ry + rh > y + h + 1:
                break
            pressed = self.pressed_on(action, (key, not on))
            self.panel(cv,
                       rx,
                       ry,
                       cw,
                       rh,
                       tint=mix(self.c("panel"), self.c("text"), 0.2) if pressed else None)
            tw = cw - 14 - 58
            if on is None:
                cv.text(rx + 12, ry + 3, words, self.c("text"), f, maxw=tw)
                cv.text(rx + 12,
                        ry + 3 + font(f).line,
                        "Not reported",
                        self.c("muted"),
                        "small",
                        maxw=tw)
            else:
                cv.paragraph(rx + 12,
                             ry + (rh - font(f).line) / 2 if font(f).width(words) <= tw else ry
                             + max(2, (rh - 2 * font(f).line) / 2),
                             words,
                             self.c("text"),
                             tw,
                             f,
                             max_lines=2)
            self.toggle(cv, rx + cw - 12 - 46, ry + (rh - 26) / 2, 46, 26, bool(on))
            self.hits.append((int(rx), int(ry), int(cw), int(rh), action, (key, not on)))

    # -- Maintenance ---------------------------------------------------------------------------------------------------
    def settings_maint(self, cv, y, w, h):
        f = self.fonts()
        heads = stock_settings.heads(self.printer_settings)
        cols = (("Head", 0), ("Nozzle", 78), ("Flow", 150), ("Changes", 248), ("Retries", 330),
                ("Errors", 400))
        for name, cx in cols:
            cv.text(14 + cx, y, name, self.c("muted"), "small")
        ry = y + font("small").line + 2
        rh = font("small").line + 4
        if not heads:
            cv.text(14,
                    ry + 2,
                    "The printer hasn't reported its heads yet."
                    if self.printer_settings is None else "The printer doesn't report its heads.",
                    self.c("muted"),
                    "small",
                    maxw=w - 28)
            ry += rh
        for hd in heads:
            vals = (
                hd["label"],
                "%.2g mm" % hd["nozzle"] if hd["nozzle"] else "-",
                hd["flow"] or "-",
                "-" if hd["changes"] is None else str(hd["changes"]),
                "-" if hd["retries"] is None else str(hd["retries"]),
                "-" if hd["errors"] is None else str(hd["errors"]),
            )
            for (name, cx), v in zip(cols, vals):
                bad = name == "Errors" and hd["errors"]
                cv.text(14 + cx, ry, v, self.c("bad") if bad else self.c("text"), "small", maxw=80)
            ry += rh
        # Root Access
        ry += 6
        by = y + h - 40
        switch, listening = self.root_state
        card_h = max(40, min(64, by - 6 - ry))
        self.panel(cv, 10, ry, w - 20, card_h)
        tf = f["b"] if font(f["b"]).line + 2 * font("small").line + 10 <= card_h else "body"
        lines = int((card_h - 8 - font(tf).line) // font("small").line)
        if lines >= 1:
            cv.text(22, ry + 4, "Root Access", self.c("text"), tf)
            cv.paragraph(22,
                         ry + 5 + font(tf).line,
                         stock_settings.root_words(switch, listening),
                         self.c("muted"),
                         w - 44 - 110,
                         "small",
                         max_lines=min(2, lines))
        else:
            cv.text(22,
                    ry + (card_h - font(tf).line) / 2,
                    "Root Access: " + stock_settings.root_short(switch, listening),
                    self.c("text"),
                    tf,
                    maxw=w - 44 - 110)
        self.button(cv,
                    w - 116,
                    ry + (card_h - 34) / 2,
                    96,
                    34,
                    "Change",
                    "snapmaker_ask",
                    None,
                    fontname="small")
        bw = (w - 20 - 12) / 3
        self.button(cv, 10, by, bw, 36, "Sensor test", "sensors", None, fontname="small")
        self.button(
            cv, 10 + bw + 6, by, bw, 36, "Restart firmware", "fw_ask", None, fontname="small"
        )
        self.button(cv,
                    10 + 2 * (bw + 6),
                    by,
                    bw,
                    36,
                    "Connection log",
                    "settings_tab",
                    "log",
                    fontname="small")

    def overlay_fw_confirm(self, cv):
        f = self.fonts()
        x, y, w = self.sheet(cv, 30)
        cv.text(x, y, "Restart the printer's firmware?", self.c("text"), f["t"], maxw=w)
        busy = self.state.get("state") in ("printing", "paused")
        words = "Klipper starts again. It takes about half a minute and the heaters go off." + \
            (" A print running now stops." if busy else "")
        cv.paragraph(x, y + 36, words, self.c("bad") if busy else self.c("muted"), w, f["b"])
        by = self.h - 30 - 54
        self.button(cv, x, by, (w - 8) / 2, 44, "Keep it running", "close")
        self.button(cv, x + (w - 8) / 2 + 8, by, (w - 8) / 2, 44, "Restart", "fw_restart", None,
                    "danger" if busy else "accent")

    # -- Print preferences and Detection ---------------------------------------------------------------------------
    def settings_prefs(self, cv, y, w, h):
        prefs = stock_settings.preferences(self.printer_settings, stock_settings.PREFERENCES)
        rows = [(field, label, prefs[field]) for field, _word, label in stock_settings.PREFERENCES]
        seg_h = 40
        gap = 6                  # the same room the other pages leave under their bottom buttons
        self.switch_rows(cv, 10, y, w - 20, h - seg_h - gap - 8, rows, "pref_set", cols=2)
        self.segmented(cv, 10, y + h - seg_h - gap, w - 20, seg_h, "Tangle sensitivity",
                       [("Low", "low"), ("Medium", "medium"), ("High", "high")], "tangle_set",
                       stock_settings.tangle_sensitivity(self.printer_settings))

    def settings_detect(self, cv, y, w, h):
        det = stock_settings.detection(self.printer_settings)
        rows = [(key, label, det[key]) for key, _word, label in stock_settings.DETECTION]
        seg_h = 40
        gap = 6
        self.switch_rows(cv, 10, y, w - 20, h - seg_h - gap - 8, rows, "detect_set", cols=2)
        self.segmented(cv, 10, y + h - seg_h - gap, w - 20, seg_h, "Sensitivity",
                       [("Low", "low"), ("Medium", "medium"),
                        ("High", "high")], "detect_sen", det["sensitivity"])

    # -- the connection log --------------------------------------------------------------------------------------------
    def settings_log(self, cv, y, w, h):
        rows = self.log_rows
        if rows is None:
            cv.text(14, y + 4, "Reading the log", self.c("muted"), "small")
            return
        if not rows:
            cv.paragraph(
                14, y + 4,
                "Nothing written yet. Deja Vu1's network helper writes here when the Wi-Fi drops, "
                "comes back or SSH is started again. The same log is in Deja Vu1's Printer screen "
                "page.",
                self.c("muted"), w - 28,
                self.fonts()["s"])
            return
        lh = font("small").line + 1
        per = max(1, int((h - 40) // (2 * lh)))
        newest = list(reversed(rows))
        pages = max(1, -(-len(newest) // per))
        self.log_page = min(self.log_page, pages - 1)
        ly = y
        for line in newest[self.log_page * per:(self.log_page + 1) * per]:
            when, _, what = line.partition(" ")
            when2, _, rest = what.partition(" ")
            stamp = when2 if when[:4].isdigit() and ":" in when2 else ""
            body = self.masked(rest if stamp else line)
            cv.text(14, ly, stamp, self.c("muted"), "small")
            ly = cv.paragraph(
                14 + 70, ly, body, self.c("text"), w - 28 - 70, "small", gap=1, max_lines=2) + 3
        by = y + h - 36
        self.button(cv,
                    10,
                    by,
                    110,
                    34,
                    "Newer",
                    "log_page",
                    -1,
                    fontname="small",
                    enabled=self.log_page > 0)
        self.button(cv,
                    128,
                    by,
                    110,
                    34,
                    "Older",
                    "log_page",
                    1,
                    fontname="small",
                    enabled=self.log_page < pages - 1)
        shown = self.net_shown()
        self.button(cv,
                    246,
                    by,
                    100,
                    34,
                    "Hide" if shown else "Address",
                    "hide_net" if shown else "reveal_net",
                    None,
                    fontname="small")
        self.button(cv, w - 120, by, 110, 34, "Read again", "log_read", None, fontname="small")

    # -- what each press does ------------------------------------------------------------------------------------------
    def act_settings(self, action, arg):
        """Returns True when the action was one of these."""
        if action == "settings_tab":
            self.settings_tab = arg
            self._settings_last = {"stock": 0.0, "wifi": 0.0}     # a page that opens asks at once
            if arg == "printer" and self.printer_info is None:
                self.read_printer_info()
            if arg in ("wifi", "printer", "menu") and not self.wifi_busy:
                self._once("wifi", self.read_wifi_state)
            if arg in LIVE_TABS:
                self._once("stock", self.read_stock_settings)
            if arg == "log":
                self.log_rows = None
                self._async(self.read_log)
            return True
        if action == "wifi_scan":
            self.wifi_busy = "Looking for networks"

            def scan():
                got = self.wifi_tool().scan()
                with self.lock:
                    self.wifi_nets, self.wifi_busy, self.wifi_page = got, None, 0
                    self.dirty = True
                n = len(got)
                self.say("Found %d network%s" %
                         (n, "" if n == 1 else "s") if n else "No networks found. Scan again "
                         "in a moment: Wi-Fi can take a few seconds to wake up.",
                         bad=not n)
            self._async(scan)
            return True
        if action == "wifi_page":
            self.wifi_page = max(0, self.wifi_page + arg)
            return True
        if action == "wifi_pick":
            self.overlay, self.overlay_arg, self._forget_sure = "wifi_net", arg, None
            return True
        if action == "wifi_connect":
            net = next((n for n in self.wifi_nets or [] if n["ssid"] == arg), {})
            if net.get("saved") or not net.get("secure", True):
                self.overlay = None
                self.wifi_join(arg, "", net.get("sae_only", False))
            else:
                self.kb = {"ssid": arg, "text": "", "shift": False, "sym": False, "show": False,
                           "sae": net.get("sae_only", False)}
                self.overlay, self.toast = "keyboard", None
            return True
        if action == "wifi_forget":
            if self._forget_sure != arg:
                self._forget_sure = arg
                return True
            self._forget_sure, self.overlay = None, None

            def forget():
                ok, said = self.wifi_tool().forget(arg)
                self.say(said, bad=not ok, seconds=4)
                self.read_wifi_state()
            self._async(forget)
            return True
        if action.startswith("kb_"):
            return self.act_keyboard(action, arg)
        if action == "pref_set":
            field, on = arg
            self.stock_switch(stock_settings.preference_gcode(field, on),
                              ("print_task_config", field), on)
            return True
        if action == "tangle_set":
            self.stock_switch(stock_settings.tangle_gcode(arg),
                              ("print_task_config", "filament_entangle_sen"), arg)
            return True
        if action == "detect_set":
            key, on = arg
            where = (("defect_detection", key) if key == "main_enable" else
                     ("defect_detection", key, "enable"))
            self.stock_switch(stock_settings.detection_gcode(key, on), where, on)
            return True
        if action == "detect_sen":
            self.stock_switch(stock_settings.detection_sensitivity_gcode(arg),
                              ("defect_detection", "clean_bed", "sensitivity"), arg)
            return True
        if action == "fw_ask":
            self.overlay = "fw_confirm"
            return True
        if action == "log_page":
            self.log_page = max(0, self.log_page + arg)
            return True
        if action == "log_read":
            self._async(self.read_log)
            return True
        return False

    def act_keyboard(self, action, arg):
        kb = self.kb
        if kb is None:
            self.overlay = None
            return True
        if action == "kb_key":
            if len(kb["text"]) < 63:
                kb["text"] += arg
            if kb["shift"]:
                kb["shift"] = False           # one capital, as phones do
        elif action == "kb_back":
            kb["text"] = kb["text"][:-1]
        elif action == "kb_shift":
            kb["shift"] = not kb["shift"]
        elif action == "kb_sym":
            kb["sym"] = not kb["sym"]
        elif action == "kb_show":
            kb["show"] = not kb["show"]
        elif action == "kb_cancel":
            self.kb, self.overlay = None, None
        elif action == "kb_ok":
            if not 8 <= len(kb["text"]) <= 63:
                self.say("A Wi-Fi password has 8 to 63 characters.", bad=True)
                return True
            ssid, password, sae = kb["ssid"], kb["text"], kb["sae"]
            self.kb, self.overlay = None, None
            self.wifi_join(ssid, password, sae)
        return True

    def wifi_join(self, ssid, password, sae):
        self.wifi_busy = "Joining %s. This takes up to half a minute." % ssid

        def join():
            ok, said = self.wifi_tool().join(ssid, password, sae)
            with self.lock:
                self.wifi_busy = None
                self.dirty = True
            self.say(said, bad=not ok, seconds=6)
            self.read_wifi_state()
        self._async(join)

    def stock_switch(self, script, where, value):
        """Show the new value at once, send the command, and put the old value back if the printer refuses it."""
        status = self.printer_settings if isinstance(self.printer_settings, dict) else {}
        self.printer_settings = status
        node = status
        for k in where[:-1]:
            if not isinstance(node.get(k), dict):
                node[k] = {}
            node = node[k]
        old = node.get(where[-1])
        node[where[-1]] = value

        def undo():
            node[where[-1]] = old
        self.gcode(script, "Saved on the printer", on_fail=undo)
        self._settings_last["stock"] = self.clock() - SETTINGS_POLL_S + 1.5   # read it back shortly
