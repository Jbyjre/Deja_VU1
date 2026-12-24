"""
moonraker_announce.py: keeping what a real printer announces.

A mixin for `MoonrakerPrinter` (moonraker_client.py), like `moonraker_files.py` and `moonraker_calibrate.py`. `printer_announcements.py` turns each
notification into words; this keeps them in the printer's list of messages ("What the printer said lately") and queues a notice for the browser
for the two an owner acts on: an update waiting, and the processor reporting that it is throttled.

- A row that describes a state (updates waiting, the processor, an announcement, a power device) replaces its earlier row, so the list never
  fills with the same thing, and is dropped when the printer says the state is over. A progress line of an update replaces its own earlier line.
- On every connection the update manager's status is read once (`GET /machine/update/status`, a read that watch-only mode allows), because
  Moonraker only pushes its status after it checks for new versions, which can be hours away. A printer without an update manager answers 404 and
  says nothing here.
- A notice for the browser is queued once per change (`take_notices`): the same update list or the same flags a second time, or after the link came
  back, is not announced again while this program runs.
`tests/fake_moonraker.py` is built from the same documents.
"""
from datetime import datetime

import printer_announcements as pa


class PrinterAnnouncements:
    # -- the notifications ---------------------------------------------------------------------------------------------------------------

    def _announce(self, method, params):
        """Called for each notification that is not the printer's status. Never raises: a line this does not understand is ignored."""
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
        except Exception as exc:                  # noqa: BLE001 - an announcement is never worth a dropped connection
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
        # an earlier throttling since start-up is kept, but nobody needs a pop-up for it
        if reading["now"]:
            self._queue_notice("throttled", ",".join(reading["now"]), reading["text"])

    def _read_updates(self):
        """The update manager's status once per connection. A missing manager or a refusal says nothing: it is not a failed connection."""
        try:
            result = self.http.request("GET", "/machine/update/status", expected=(404,))
        except Exception:                          # noqa: BLE001 - no update manager (404), an older Moonraker, a slow answer
            return
        self._updates_waiting(result)

    # -- the list and the notices ----------------------------------------------------------------------------------------------------------

    def _keep_notice(self, kind, key, text, replace_kind=False, **extra):
        """Keep one row of kind `kind`. It replaces the earlier row with the same key (or, with `replace_kind`, of that kind for the same application)."""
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
