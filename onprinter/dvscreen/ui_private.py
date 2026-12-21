"""
The screen never shows the printer's network address unless the person asks for it.

A screen is photographed, filmed and shared, and an address on it goes with every copy. So the Wi-Fi page, the network
sheet, the Printer page and the phone sheet leave the address out, and one button (Address on the Wi-Fi page, Show
address on the phone sheet) brings it back for REVEAL_S seconds on all of them together. It is never remembered. The
phone sheet's QR code still carries the address, which is how a phone gets to the page.
"""

import re

REVEAL_S = 30.0
IP_URL = re.compile(r"^https?://(\d{1,3}\.){3}\d{1,3}")
IPV4 = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")


class Private:
    reveal_until = 0.0

    def net_shown(self):
        """True while the person has asked to see the address (30 seconds, then it hides itself)."""
        return self.clock() < self.reveal_until

    def hides(self, target):
        """True when `target` is a web address on this network (an IP number) that should stay out of sight."""
        return bool(IP_URL.match(str(target or ""))) and not self.net_shown()

    def masked(self, text):
        """`text` with any network address in it replaced by words, unless the person asked to see addresses."""
        return text if self.net_shown() else IPV4.sub("(address hidden)", text)

    def act_private(self, action, arg=None):
        if action == "reveal_net":
            self.reveal_until = self.clock() + REVEAL_S
            self.dirty = True
            return True
        if action == "hide_net":
            self.reveal_until = 0.0
            self.dirty = True
            return True
        return False

    def tick(self, now):
        super().tick(now)
        if self.reveal_until and self.clock() >= self.reveal_until:
            self.reveal_until = 0.0
            self.dirty = True
