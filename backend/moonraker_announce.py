"""Keeps what a real printer announces. A mixin for `MoonrakerPrinter`
(moonraker_client.py).

printer_announcements.py words each notification. This keeps them in the
printer's messages and queues a browser notice for two of them: an update
waiting and a throttled processor.

- A row about a state (updates, processor, power device) replaces its earlier
  row and goes when the state is over, and so does an update's progress line.
- Moonraker only pushes the update status after its own check, which can be
  hours away, so it is read once per connection (`GET /machine/update/status`).
  A printer without an update manager answers 404.
- A notice is queued once per change (`take_notices`), also across reconnects.
"""
from datetime import datetime

import printer_announcements as pa


class PrinterAnnouncements:
    # the notifications

    def _announce(self, method, params):
        """Called for each notification that isn't the printer's status. A line it
        doesn't understand is ignored."""
        try:
            if method == "notify_update_refreshed":
                first = params[0] if isinstance(params, list) and params else params
                self._updates_waiting(first)
            elif method == "notify_update_response":
                row = pa.update_progress(params)
                if row:
                    self._keep_notice("update", row["key"], row["text"], replace_kind=True)
            elif method == "notify_cpu_throttled":
                self._processor(pa.throttle(params))
            elif method == "notify_announcement_update":
                for row in pa.announcements(params):
                    self._keep_notice("announcement",
                                      row["key"],
                                      row["text"],
                                      priority=row["priority"],
                                      link=row["link"])
            elif method == "notify_announcement_dismissed":
                key = pa.dismissed(params)
                if key:
                    self._drop_notice("announcement", key)
            elif method == "notify_power_changed":
                row = pa.power(params)
                if row:
                    self._keep_notice("power", row["key"], row["text"], state=row["state"])
        except Exception as exc:  # drop the announcement, keep the connection
            self._note("announcement unreadable", method, error=str(exc)[:200])

    def _updates_waiting(self, status):
        found = pa.updates_available(status)
        if found is None:
            return
        if not found:
            self._drop_notice("update_available")
            self._forget_notice("update_available")
            return
        text = pa.update_words(found)
        self._keep_notice("update_available", "updates", text)
        self._queue_notice("update_available", text, text)

    def _processor(self, reading):
        if not reading:
            return
        if reading["cleared"]:
            self._drop_notice("throttled")
            self._forget_notice("throttled")
            return
        if not reading["text"]:
            return
        self._keep_notice("throttled", "processor", reading["text"])
        # keep an earlier throttling, without a pop-up for it
        if reading["now"]:
            self._queue_notice("throttled", ",".join(reading["now"]), reading["text"])

    def _read_updates(self):
        """The update manager's status once per connection. A missing manager or a
        refusal says nothing: it is not a failed connection."""
        try:
            result = self.http.request("GET", "/machine/update/status", expected=(404,))
        except Exception:  # no update manager (404), an older Moonraker, a slow answer
            return
        self._updates_waiting(result)

    # the list and the notices

    def _keep_notice(self, kind, key, text, replace_kind=False, **extra):
        """Keep one row of kind `kind`, in place of the earlier row with the same
        key (or, with `replace_kind`, of that kind for the same application)."""
        row = {
            "time": datetime.now().isoformat(timespec="seconds"), "kind": kind, "key": key,
            "detail": text
        }
        row.update({k: v for k, v in extra.items() if v is not None})
        with self.lock:
            kept = [m for m in self.messages if not (m.get("kind") == kind and m.get("key") == key)]
            if replace_kind:
                app = key.split(":")[0]
                kept = [
                    m for m in kept
                    if not (m.get("kind") == kind and str(m.get("key", "")).split(":")[0] == app)
                ]
            self.messages.clear()
            self.messages.extend(kept)
            self.messages.append(row)
        self.on_change(self.id)

    def _drop_notice(self, kind, key=None):
        with self.lock:
            kept = [
                m for m in self.messages
                if not (m.get("kind") == kind and (key is None or m.get("key") == key))
            ]
            changed = len(kept) != len(self.messages)
            if changed:
                self.messages.clear()
                self.messages.extend(kept)
        if changed:
            self.on_change(self.id)

    def _queue_notice(self, kind, signature, text):
        with self.lock:
            if self._notice_seen.get(kind) == signature:
                return
            self._notice_seen[kind] = signature
            self._notices_out.append({"kind": kind, "text": text})
            del self._notices_out[:-10]

    def _forget_notice(self, kind):
        with self.lock:
            self._notice_seen.pop(kind, None)

    def take_notices(self):
        """What is new since the last call, for the browser: `[{kind, text}]`, oldest first."""
        with self.lock:
            out, self._notices_out = self._notices_out, []
        return out
