"""The calendar window. The selected day is moved here, not by Kodi, so the grid can flow between months."""
import threading
import urllib.error
from datetime import date, timedelta

import xbmc
import xbmcaddon
import xbmcgui

from resources.lib import caldav, home_menu, logic
from resources.lib.store import ADDON_ID, Store, day_properties, language, log

GRID, AGENDA, DAY_BUTTON = 50, 60, 100
CHIPS = 3
REFRESH_SECONDS = 900  # while the window stays open

LEFT, RIGHT, UP, DOWN, PAGE_UP, PAGE_DOWN = 1, 2, 3, 4, 5, 6
BACK = (9, 10, 92)  # parent folder, previous menu, nav back
MENU = (11, 117)  # info, context menu
NEXT_MONTH = (PAGE_DOWN, 14, 185)  # page down, skip next, channel down
PREV_MONTH = (PAGE_UP, 15, 184)
MOVES = {LEFT: -1, RIGHT: 1, UP: -7, DOWN: 7}


class Detail(xbmcgui.WindowXMLDialog):
    event, lang = None, "en"

    def onInit(self):
        e = self.event
        for key, value in (("title", e["title"] or logic.TEXTS[self.lang]["untitled"]),
                           ("when", logic.full_when(e, self.lang)), ("location", e["location"]),
                           ("description", e["description"]), ("calendar", e["calendar"]),
                           ("color", "FF" + e["color"])):
            self.setProperty(key, value)

    def onAction(self, action):
        if action.getId() in BACK + MENU + (7, 100):  # OK and click close it too
            self.close()


class Calendar(xbmcgui.WindowXML):
    def setup(self, addon, store, lang, day):
        self.addon, self.store, self.lang = addon, store, lang
        self.days = store.days()
        self.selected = day
        self.reload_skin = False
        self.items, self.shown = [], []
        self.lock = threading.RLock()
        self.wake, self.closed = threading.Event(), False
        self.worker = threading.Thread(target=self.work)
        self.status = ""

    def text(self, number):
        return self.addon.getLocalizedString(number)

    def onInit(self):
        if self.items:  # Kodi calls it again after returning from another window
            self.render()
            return
        for i, name in enumerate(logic.TEXTS[self.lang]["short"]):
            self.setProperty("wd%d" % i, name)
        with self.lock:
            self.items = [xbmcgui.ListItem(offscreen=True) for _ in range(42)]
            self.getControl(GRID).addItems(self.items)
        self.render()
        self.setFocusId(DAY_BUTTON)
        self.worker.start()

    # --- data ---

    def work(self):
        """Downloads at start, every 15 minutes, and when a month outside the loaded range is opened."""
        while not self.closed:
            self.wake.clear()
            first, last = logic.load_range(self.selected)
            self.set_status(self.text(30010))
            try:
                store = self.store
                store.download(first, last)
                self.days = store.days()
                xbmcgui.Window(10000).setProperty("CalendarCaldav.Saved", str(int(store.saved)))  # reloads the home panel
                self.status = "%s %s" % (self.text(30011), store.updated)
            except Exception as exc:
                log("download failed: %r" % exc, xbmc.LOGWARNING)
                denied = isinstance(exc, urllib.error.HTTPError) and exc.code in (401, 403)
                self.status = self.text(30013 if denied else 30012)
                if isinstance(exc, LookupError):
                    self.status = self.text(30014)
                if self.store.updated:
                    self.status += "  ·  %s %s" % (self.text(30011), self.store.updated)
            if self.closed:
                return
            self.render()
            self.wake.wait(REFRESH_SECONDS)

    def set_status(self, text):
        self.setProperty("status", text)

    # --- drawing ---

    def render(self):
        with self.lock:
            today, day, t = date.today(), self.selected, logic.TEXTS[self.lang]
            days = self.days if self.store.covers(day) else {}
            self.setProperty("month", t["months"][day.month - 1])
            self.setProperty("year", str(day.year))
            self.set_status(self.status)
            for item, d in zip(self.items, logic.grid(day)):
                props = day_properties(d, day, today, days.get(d, []), t["untitled"], CHIPS)
                props["selected"] = "1" if d == day else ""
                item.setProperties(props)
            self.render_agenda(days, day, today, t)

    def render_agenda(self, days, day, today, t):
        self.setProperty("heading", logic.long_date(day, self.lang))
        self.setProperty("relative", logic.relative(day, today, self.lang)
                         + ("" if days.get(day) or not self.store.covers(day) else "  ·  " + t["none"]))
        shown = logic.agenda(days, day)
        control = self.getControl(AGENDA)
        if shown == self.shown and control.size() == len(shown):
            return
        keep = control.getSelectedPosition() if self.getFocusId() == AGENDA else 0
        items, previous = [], None
        for d, e in shown:
            item = xbmcgui.ListItem(e["title"] or t["untitled"], offscreen=True)
            item.setProperties({
                "weekday": "" if d == previous else t["short"][d.weekday()],
                "date": "" if d == previous else "%d. %d." % (d.day, d.month),
                "today": "1" if d == today else "", "color": "FF" + e["color"],
                "info": "  ·  ".join(filter(None, (logic.when(e, d, self.lang), e["location"])))})
            items.append(item)
            previous = d
        control.reset()
        control.addItems(items)
        self.shown = shown
        if items:
            control.selectItem(min(max(keep, 0), len(items) - 1))
        elif self.getFocusId() == AGENDA:
            self.setFocusId(DAY_BUTTON)

    # --- input ---

    def go(self, day):
        try:
            logic.load_range(day)
        except (ValueError, OverflowError):
            return
        self.selected = day
        self.render()
        if not self.store.covers(day):
            self.wake.set()

    def onAction(self, action):
        code, focus = action.getId(), self.getFocusId()
        if code in BACK:
            if focus == AGENDA:
                self.setFocusId(DAY_BUTTON)
            else:
                self.shutdown()
        elif code in MENU:
            self.menu()
        elif focus != AGENDA:
            if code in MOVES:
                self.go(self.selected + timedelta(days=MOVES[code]))
            elif code in NEXT_MONTH:
                self.go(logic.add_months(self.selected, 1))
            elif code in PREV_MONTH:
                self.go(logic.add_months(self.selected, -1))

    def onClick(self, control):
        if control == DAY_BUTTON and self.shown:
            self.getControl(AGENDA).selectItem(0)
            self.setFocusId(AGENDA)
        elif control == GRID:  # mouse or touch
            position = self.getControl(GRID).getSelectedPosition()
            self.setFocusId(DAY_BUTTON)
            if 0 <= position < 42:
                self.go(logic.grid(self.selected)[position])
        elif control == AGENDA:
            position = self.getControl(AGENDA).getSelectedPosition()
            if 0 <= position < len(self.shown):
                self.detail(self.shown[position][1])

    def detail(self, event):
        dialog = Detail("script-calendar-detail.xml", self.addon.getAddonInfo("path"), "Default", "1080i")
        dialog.event, dialog.lang = event, self.lang
        dialog.doModal()
        del dialog

    def menu(self):
        entries = [30020, 30021, 30022, 30023]
        if home_menu.supported():
            entries.append(30025 if home_menu.installed() else 30024)
        choice = xbmcgui.Dialog().contextmenu([self.text(n) for n in entries])
        if choice == 0:
            self.setFocusId(DAY_BUTTON)
            self.go(date.today())
        elif choice == 1:
            self.choose_calendars()
        elif choice == 2:
            self.wake.set()
        elif choice == 3:
            self.addon.openSettings()
            fresh = Store(xbmcaddon.Addon(ADDON_ID))
            if (fresh.url, fresh.user, fresh.password) != (self.store.url, self.store.user, self.store.password):
                fresh.load_cache()
                self.store, self.days = fresh, fresh.days()
                self.render()
                self.wake.set()
        elif choice == 4:
            self.toggle_home_menu()

    def toggle_home_menu(self):
        name = self.addon.getAddonInfo("name")
        try:
            if home_menu.installed():
                home_menu.remove()
            else:
                home_menu.install(self.text(30026) or name)
        except Exception as exc:
            log("home menu: %r" % exc, xbmc.LOGERROR)
            xbmcgui.Dialog().ok(name, self.text(30027))
            return
        self.reload_skin = True  # the window must be closed first
        self.shutdown()

    def choose_calendars(self):
        calendars, hidden = self.store.calendars, self.store.hidden
        if not calendars:
            return
        chosen = xbmcgui.Dialog().multiselect(
            self.text(30021), [c["name"] for c in calendars],
            preselect=[i for i, c in enumerate(calendars) if c["href"] not in hidden])
        if chosen is not None:
            self.addon.setSetting("hidden", "|".join(c["href"] for i, c in enumerate(calendars) if i not in chosen))
            self.days = self.store.days()
            self.render()

    def shutdown(self):
        self.closed = True
        self.wake.set()
        self.close()


def main(day=""):
    addon = xbmcaddon.Addon(ADDON_ID)
    if not addon.getSetting("url"):
        xbmcgui.Dialog().ok(addon.getAddonInfo("name"), addon.getLocalizedString(30015))
        addon.openSettings()
        addon = xbmcaddon.Addon(ADDON_ID)
        if not addon.getSetting("url"):
            return
    try:
        repaired = home_menu.repair()
    except Exception as exc:
        log("home menu: %r" % exc, xbmc.LOGERROR)
        repaired = False
    store = Store(addon)
    store.load_cache()
    try:
        selected = date(*(int(x) for x in day.split("-")))
    except (TypeError, ValueError):
        selected = date.today()
    window = Calendar("script-calendar-main.xml", addon.getAddonInfo("path"), "Default", "1080i")
    window.setup(addon, store, language(), selected)
    window.doModal()
    window.closed = True
    window.wake.set()
    if window.worker.is_alive():
        window.worker.join(caldav.TIMEOUT)
    if window.reload_skin or repaired:
        xbmc.executebuiltin("ReloadSkin()")
    del window
