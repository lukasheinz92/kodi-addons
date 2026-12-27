"""Settings and downloaded calendars, kept on disk so everything opens at once and works offline."""
import json
import os
import threading
import time
from datetime import date, datetime

import xbmc
import xbmcvfs

from resources.lib import caldav, logic

ADDON_ID = "script.calendar.caldav"


def log(msg, level=xbmc.LOGINFO):
    xbmc.log("[%s] %s" % (ADDON_ID, msg), level)


def language():
    return "cs" if xbmc.getLanguage(xbmc.ISO_639_1) == "cs" else "en"


def kodi_zone():
    """The time zone set in Kodi; None = the system one."""
    reply = json.loads(xbmc.executeJSONRPC(json.dumps({
        "jsonrpc": "2.0", "id": 1, "method": "Settings.GetSettingValue", "params": {"setting": "locale.timezone"}})))
    return logic.zone((reply.get("result") or {}).get("value"))


class Store:
    def __init__(self, addon):
        self.addon = addon
        self.url, self.user, self.password = (addon.getSetting(k) for k in ("url", "user", "password"))
        self.folder = xbmcvfs.translatePath(addon.getAddonInfo("profile"))
        self.path = os.path.join(self.folder, "cache.json")
        self.zone = kodi_zone()
        self.calendars, self.first, self.last, self.updated, self.saved = [], None, None, "", 0

    @property
    def hidden(self):
        return set(filter(None, self.addon.getSetting("hidden").split("|")))

    def load_cache(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                data = json.load(f)
            if data["source"] == [self.url, self.user]:
                self.first, self.last = (date(*data[k]) for k in ("first", "last"))
                self.calendars, self.updated, self.saved = data["calendars"], data["updated"], data.get("saved", 0)
        except FileNotFoundError:
            pass
        except Exception as exc:
            log("cache ignored: %r" % exc, xbmc.LOGWARNING)

    def download(self, first, last):
        client = caldav.Client(self.url, self.user, self.password)
        calendars = client.calendars()
        if not calendars:
            raise LookupError("no calendars at this address")
        for cal in calendars:
            cal["events"] = client.events(cal["href"], first, last)
        now = datetime.now()
        self.updated = "%d. %d. %s" % (now.day, now.month, logic.clock(now))
        self.calendars, self.first, self.last, self.saved = calendars, first, last, time.time()
        if self.covers(date.today()):  # a far month must not replace what the next start will show
            try:
                self.save_cache()
            except OSError as exc:  # the downloaded data are good anyway
                log("cache not saved: %r" % exc, xbmc.LOGWARNING)
        log("loaded %d calendars, %s to %s" % (len(calendars), first, last))

    def save_cache(self):
        os.makedirs(self.folder, exist_ok=True)
        temporary = "%s.%d.tmp" % (self.path, threading.get_ident())  # the window and the home panel may save at once
        with open(temporary, "w", encoding="utf-8") as f:
            json.dump({"source": [self.url, self.user], "first": [self.first.year, self.first.month, self.first.day],
                       "last": [self.last.year, self.last.month, self.last.day], "updated": self.updated,
                       "saved": self.saved, "calendars": self.calendars}, f)
        os.replace(temporary, self.path)

    def covers(self, day):
        """Is the whole grid of the month with this day downloaded?"""
        shown = logic.grid(day)
        return self.first is not None and self.first <= shown[0] and shown[-1] <= self.last

    def days(self, first=None, last=None):
        """{day: events} of the visible calendars."""
        if self.first is None:
            return {}
        first, last = max(first or self.first, self.first), min(last or self.last, self.last)
        hidden, events = self.hidden, []
        for cal in self.calendars:
            if cal["href"] in hidden:
                continue
            for text in cal["events"]:
                for event in logic.expand(text, first, last, self.zone):
                    event.update(color=event["mark"] or logic.rgb(cal["color"]), calendar=cal["name"])
                    events.append(event)
        return logic.by_day(events)


def day_properties(d, day_shown, today, events, untitled, chips):
    """Properties of one cell of the month grid."""
    props = {"day": str(d.day), "date": d.isoformat(), "today": "1" if d == today else "",
             "other": "" if d.month == day_shown.month else "1",
             "more": "+%d" % (len(events) - chips) if len(events) > chips else ""}
    for i in range(chips):
        e = events[i] if i < len(events) else None
        props["t%d" % i] = (e["title"] or untitled) if e else ""
        props["c%d" % i] = "FF" + e["color"] if e else "00000000"
        props["b%d" % i] = "60" + e["color"] if e else "00000000"
    return props
