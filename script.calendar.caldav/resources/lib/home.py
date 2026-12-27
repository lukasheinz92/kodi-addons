"""Data for the calendar panel on the home screen (see home_menu.py). Kodi asks for it at start, every hour (the hour is
in the path) and after a month change; there is no background service."""
import re
import time
from datetime import date, timedelta

import xbmc
import xbmcaddon
import xbmcgui
import xbmcplugin

from resources.lib import logic
from resources.lib.store import ADDON_ID, Store, day_properties, language, log

HOME, PREFIX = 10000, "CalendarCaldav."
OFFSET = PREFIX + "Offset"
CHIPS, ROWS = 3, 8
MAX_AGE = 50 * 60


def move(months):
    window = xbmcgui.Window(HOME)
    offset = window.getProperty(OFFSET)
    offset = (int(offset) if re.match(r"^-?\d+$", offset) else 0) + months
    window.setProperty(OFFSET, str(offset) if offset else "")


def agenda_properties(days, day, today, lang):
    """Heading and the next events from a day on."""
    t = logic.TEXTS[lang]
    props = {"heading": logic.long_date(day, lang),
             "relative": logic.relative(day, today, lang) + ("" if days.get(day) else "  ·  " + t["none"])}
    shown = logic.agenda(days, day, ROWS)
    for i in range(ROWS):
        d, e = shown[i] if i < len(shown) else (None, None)
        props["a%dt" % i] = (e["title"] or t["untitled"]) if e else ""
        props["a%di" % i] = "%s %s  ·  %s" % (t["short"][d.weekday()], logic.short_date(d, lang),
                                             logic.when(e, d, lang)) if e else ""
        props["a%dc" % i] = "FF" + e["color"] if e else "00000000"
    return props


def serve(handle, query):
    if "offset=" in query:
        directory(handle, query)
    elif handle >= 0:  # one day: the skin itself lists the focused item, so this must not open anything
        xbmcplugin.endOfDirectory(handle)


def directory(handle, query):
    match = re.search(r"offset=(-?\d+)", query)
    today, lang = date.today(), language()
    shown = logic.add_months(today.replace(day=1), int(match.group(1)) if match else 0)
    store = Store(xbmcaddon.Addon(ADDON_ID))
    store.load_cache()
    if store.url and (time.time() - store.saved > MAX_AGE or not store.covers(shown)):
        try:
            store.download(*logic.load_range(today if store_range_has(today, shown) else shown))
        except Exception as exc:  # the last downloaded data are shown
            log("download failed: %r" % exc, xbmc.LOGWARNING)

    grid, t = logic.grid(shown), logic.TEXTS[lang]
    days = store.days(min(grid[0], today), max(grid[-1], today) + timedelta(days=62))
    window = xbmcgui.Window(HOME)
    values = agenda_properties(days, today, today, lang)
    values.update(("wd%d" % i, name) for i, name in enumerate(t["short"]))
    values["month"], values["year"] = t["months"][shown.month - 1], str(shown.year)
    values["start"] = str(grid.index(today) if today in grid else grid.index(shown))
    for key, value in values.items():
        window.setProperty(PREFIX + key, value)

    items = []
    for d in grid:
        item = xbmcgui.ListItem(logic.long_date(d, lang), offscreen=True)
        item.setProperties(day_properties(d, shown, today, days.get(d, []), t["untitled"], CHIPS))
        item.setProperties(agenda_properties(days, d, today, lang))
        items.append(("plugin://%s/?date=%s" % (ADDON_ID, d.isoformat()), item, False))
    xbmcplugin.addDirectoryItems(handle, items, len(items))
    xbmcplugin.endOfDirectory(handle, cacheToDisc=False)


def store_range_has(today, shown):
    """Does the usual download (around today) include the grid of the shown month?"""
    first, last = logic.load_range(today)
    grid = logic.grid(shown)
    return first <= grid[0] and grid[-1] <= last
