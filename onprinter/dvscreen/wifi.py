"""
Wi-Fi on the printer's screen: what the printer is joined to, the networks around it, joining one and forgetting one.

Snapmaker's screen keeps its saved networks in /home/lava/printer_data/gui/wpa_supplicant.conf and runs the system's
wpa_supplicant with that file, so everything here goes through wpa_cli (the same supplicant, the same file): a network
joined on Deja Vu1's screen is there when Snapmaker's screen comes back, and the other way round.

A new network is saved only after the printer has joined it AND been given an address; until then the old network is
put back, so a wrong password or a router that hands out no address never leaves the printer off the network.
Network names and passwords are never written to a log. Standard library only.
"""
import os
import re
import shutil
import subprocess
import time

IFACE = os.environ.get("DEJAVU_WIFI_IF", "wlan0")
JOIN_WAIT_S = 30.0
_HEX = re.compile(r"\\x([0-9a-fA-F]{2})")


def find_tool(name, places=("/usr/sbin", "/sbin", "/usr/bin", "/bin")):
    for folder in places:
        path = os.path.join(folder, name)
        if os.access(path, os.X_OK):
            return path
    return shutil.which(name)


def run_wpa_cli(args, timeout=8.0, tool=None):
    """wpa_cli's answer as text, or None when there is no wpa_cli or it did not answer."""
    tool = tool or os.environ.get("DEJAVU_WPA_CLI") or find_tool("wpa_cli")
    if not tool:
        return None
    try:
        done = subprocess.run([tool, "-i", IFACE] + list(args),
                              stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE,
                              timeout=timeout,
                              check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout.decode("utf-8", "replace")


def decode_ssid(text):
    """wpa_cli writes bytes it can't print as \\xNN and a backslash as two; turn them back into the name."""
    raw = bytearray()
    i = 0
    while i < len(text):
        if text.startswith("\\\\", i):
            raw += b"\\"
            i += 2
            continue
        m = _HEX.match(text, i)
        if m:
            raw.append(int(m.group(1), 16))
            i = m.end()
            continue
        raw += text[i].encode("utf-8")
        i += 1
    return raw.decode("utf-8", "replace")


def quote(text):
    """A name or password as wpa_cli takes it: hex for a name it might misread, else a quoted string."""
    data = text.encode("utf-8")
    if any(c < 0x20 or c > 0x7e or c in b'"\\' for c in data):
        return data.hex()
    return '"%s"' % text


def bars(dbm):
    """0 to 4 bars from a signal in dBm, the way phones show it."""
    if dbm is None:
        return 0
    for limit, n in ((-55, 4), (-65, 3), (-75, 2), (-85, 1)):
        if dbm >= limit:
            return n
    return 0


class Wifi:
    def __init__(self, run=run_wpa_cli, clock=time.monotonic, sleep=time.sleep):
        self.run, self.clock, self.sleep = run, clock, sleep

    def ok(self, answer):
        return answer is not None and answer.strip().endswith("OK")

    def status(self):
        """{available, state, ssid, ip, mac, signal} from wpa_cli; available False when there is no wpa_cli."""
        out = self.run(["status"])
        if out is None:
            return {"available": False}
        kv = {}
        for line in out.splitlines():
            if "=" in line:
                k, _, v = line.partition("=")
                kv[k.strip()] = v.strip()
        st = {
            "available": True,
            "state": kv.get("wpa_state") or "UNKNOWN",
            "ssid": decode_ssid(kv.get("ssid", "")),
            "ip": kv.get("ip_address") or "",
            "mac": kv.get("address") or "",
            "signal": None,
            "connected": kv.get("wpa_state") == "COMPLETED",
        }
        if st["connected"]:
            poll = self.run(["signal_poll"]) or ""
            m = re.search(r"^RSSI=(-?\d+)", poll, re.MULTILINE)
            st["signal"] = int(m.group(1)) if m else None
        return st

    def saved(self):
        """[{id, ssid, current}] from the saved list."""
        out = self.run(["list_networks"]) or ""
        rows = []
        for line in out.splitlines()[1:]:
            parts = line.split("\t")
            if len(parts) >= 2 and parts[0].strip().isdigit():
                rows.append({"id": parts[0].strip(), "ssid": decode_ssid(parts[1]),
                             "current": len(parts) > 3 and "CURRENT" in parts[3]})
        return rows

    def scan(self, wait_s=3.0):
        """The networks in reach, strongest first, one row per name: [{ssid, signal, secure, sae_only, saved, current}]."""
        self.run(["scan"])
        self.sleep(wait_s)
        out = self.run(["scan_results"]) or ""
        saved = {r["ssid"]: r for r in self.saved()}
        best = {}
        for line in out.splitlines()[1:]:
            parts = line.split("\t")
            if len(parts) < 5:
                continue
            ssid = decode_ssid(parts[4])
            if not ssid or "\x00" in ssid:
                continue                                   # a hidden network shows no name
            try:
                level = int(parts[2])
            except ValueError:
                continue
            flags = parts[3]
            row = {
                "ssid": ssid, "signal": level, "secure": any(k in flags
                                                             for k in ("WPA", "WEP", "SAE", "RSN")),
                "sae_only": "SAE" in flags and "PSK" not in flags, "saved": ssid in saved,
                "current": bool(saved.get(ssid, {}).get("current"))
            }
            if ssid not in best or level > best[ssid]["signal"]:
                best[ssid] = row
        return sorted(best.values(), key=lambda r: (not r["current"], -r["signal"]))

    def join(self, ssid, password="", sae_only=False):
        """(True, words) once joined with an address and saved; (False, words) with the old network put back."""
        if not ssid:
            return False, "Pick a network first."
        if password and not 8 <= len(password) <= 63:
            return False, "A Wi-Fi password has 8 to 63 characters."
        before = self.saved()
        old = next((r for r in before if r["current"]), None)
        mine = next((r for r in before if r["ssid"] == ssid), None)
        made = mine is None
        if mine:
            nid = mine["id"]
        else:
            lines = (self.run(["add_network"]) or "").strip().splitlines()
            nid = lines[-1].strip() if lines else ""
        if not nid.isdigit():
            return False, "The printer's Wi-Fi didn't answer. Try again in a moment."
        steps = [["set_network", nid, "ssid", quote(ssid)]]
        if password:
            steps += [["set_network", nid, "psk", quote(password)],
                      ["set_network", nid, "key_mgmt", "SAE" if sae_only else "WPA-PSK"]]
            if sae_only:
                steps.append(["set_network", nid, "ieee80211w", "2"])
        elif made:
            steps.append(["set_network", nid, "key_mgmt", "NONE"])
        steps += [["set_network", nid, "scan_ssid", "1"], ["enable_network", nid],
                  ["select_network", nid]]
        for step in steps:
            if not self.ok(self.run(step)):
                self._undo(nid, made, old)
                return (
                    False,
                    "The printer's Wi-Fi refused that. Check the name and password and try again.",
                )
        end = self.clock() + JOIN_WAIT_S
        joined = False
        while self.clock() < end:
            self.sleep(0.5)
            st = self.status()
            if st.get("connected") and st.get("ssid") == ssid:
                joined = True
                if st.get("ip"):
                    # select_network switched every other saved network off; switch them back on before saving, so
                    # the printer can still fall back to one of them if this network goes away
                    self.run(["enable_network", "all"])
                    self.run(["save_config"])
                    return True, "Joined %s." % ssid
        self._undo(nid, made, old)
        if joined:
            return False, "The printer joined but the router gave it no address, so it went back to the network it had."
        return False, "The printer couldn't join. The password may be wrong or the signal too weak; it went back to " \
                      "the network it had."

    def _undo(self, nid, made, old):
        """Put back the saved list as it is on disk (nothing was saved yet), then the network the printer had."""
        if self.ok(self.run(["reconfigure"])):
            return
        if made:
            self.run(["remove_network", nid])
        if old and old["id"] != nid:
            self.run(["select_network", old["id"]])
        else:
            self.run(["reconnect"])

    def forget(self, ssid):
        """Remove a saved network and save the list. Forgetting the one in use leaves that network now."""
        row = next((r for r in self.saved() if r["ssid"] == ssid), None)
        if row is None:
            return False, "That network isn't saved."
        if not self.ok(self.run(["remove_network", row["id"]])):
            return False, "The printer's Wi-Fi refused that."
        self.run(["save_config"])
        return True, "Forgot %s." % ssid
