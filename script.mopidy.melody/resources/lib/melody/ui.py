"""The full-screen player: on the left the player (properties written by home.py), on the right a list with the queue,
the library, the search and the rooms. All waiting for the server happens in threads."""
import threading
import time

import xbmc
import xbmcaddon
import xbmcgui

from . import home_menu, logic

LIST, SEEK = 60, 400
TABS = {301: "queue", 302: "library", 303: "search", 304: "rooms"}
BUTTONS = {401: ("shuffle",), 402: ("previous",), 403: ("toggle",), 404: ("next",), 405: ("stop",), 406: ("repeat",),
           411: ("volume", -5), 412: ("mute",), 413: ("volume", 5)}
LEFT, RIGHT, BACK, MENU = 1, 2, (9, 10, 92), (11, 117)
KEYS = {12: ("pause",), 13: ("stop",), 14: ("next",), 15: ("previous",), 68: ("play",), 79: ("play",), 229: ("toggle",),
        77: ("seek", 30), 78: ("seek", -30)}
ROOMS_SECONDS, SEEK_STEP, VOLUME_STEP = 3, 10, 5


class Waiting:
    """Stands for the window until it is created."""

    def refresh(self):
        pass


class Window(xbmcgui.WindowXML):
    def setup(self, player, log, start=""):
        self.player, self.log, self.after, self.closed, self.ready = player, log, None, False, False
        self.start = start if start in TABS.values() else ""  # the place to open, from the buttons in the home panel
        self.jump = False  # the first rows that arrive get the focus
        self.lock = threading.RLock()
        self.tab, self.rows, self.shown, self.job = "queue", [], None, 0
        self.path, self.places = [], []  # the opened rows of the library and the positions in the lists above them
        self.from_search = False  # the first of the opened rows was found by the search
        self.text, self.found, self.rooms, self.touched, self.rooms_at = "", {}, None, 0, 0

    # --- called by Kodi ---

    def onInit(self):
        if self.ready:  # again after returning from another window
            return
        self.ready = True
        if self.start:
            self.tab, self.jump = self.start, self.start != "search"
            self.focus_tab()
            self.show_tab(self.start)
            if self.start == "search":
                self.ask()
            return
        self.setFocusId(403)
        self.show_tab("queue" if self.player.tracklist or not self.player.server else "library")

    def onFocus(self, control):
        if control in TABS and TABS[control] != self.tab:
            self.show_tab(TABS[control])

    def onClick(self, control):
        if control in BUTTONS:
            self.player.do(*BUTTONS[control])
        elif control == 303:
            self.ask()
        elif control == LIST:
            row = self.selected()
            if row:
                self.activate(row)

    def onAction(self, action):
        code, focus = action.getId(), self.focused()
        self.jump = False
        row = self.selected() if focus == LIST else None
        if code in BACK:
            if focus in (LIST, 302) and self.tab == "library" and self.path:
                self.up()
            elif focus == LIST:  # from anywhere in a long list to the tabs, the next Back closes the player
                self.focus_tab()
            else:
                self.close()
        elif code in MENU:
            self.menu(row)
        elif code in KEYS:
            self.player.do(*KEYS[code])
        elif code in (LEFT, RIGHT):
            sign = 1 if code == RIGHT else -1
            if focus == SEEK:
                self.player.do("seek", sign * SEEK_STEP)
            elif row and row["kind"] == "room":
                self.room_volume(row, sign * VOLUME_STEP)

    def finish(self):
        self.closed = True

    def focused(self):
        try:
            return self.getFocusId()
        except RuntimeError:  # nothing has the focus, for example when the list has just been emptied
            return 0

    def focus_tab(self):
        self.setFocusId(next(i for i, tab in TABS.items() if tab == self.tab))

    # --- the list ---

    def selected(self):
        with self.lock:
            position = self.getControl(LIST).getSelectedPosition()
            return self.rows[position] if 0 <= position < len(self.rows) else None

    def fill(self, rows, heading, message="", position=None):
        """Shows the rows; the selected one stays selected when it is still there."""
        with self.lock:
            if self.closed:
                return
            control = self.getControl(LIST)
            self.setProperty("heading", heading)
            self.setProperty("message", message)
            if self.shown == (self.tab, rows) and position is None:
                return
            old = self.selected() if position is None else None
            same = bool(self.shown) and self.shown[0] == self.tab and [r["key"] for r in self.rows] == [r["key"] for r in rows]
            self.rows, self.shown = rows, (self.tab, rows)
            if same and position is None:  # only texts have changed
                for i, row in enumerate(rows):
                    self.put(control.getListItem(i), row)
                return
            items = []
            for row in rows:
                item = xbmcgui.ListItem(offscreen=True)
                self.put(item, row)
                items.append(item)
            had_focus = self.focused() == LIST
            control.reset()
            control.addItems(items)
            if old:
                position = next((i for i, r in enumerate(rows) if r["key"] == old["key"]), 0)
            if rows:
                control.selectItem(min(position or 0, len(rows) - 1))
            if had_focus:
                self.setFocusId(LIST) if rows else self.focus_tab()
            elif rows and self.jump:
                self.jump = False
                self.setFocusId(LIST)

    def put(self, item, row):
        item.setLabel(row["label"])
        item.setLabel2(row["label2"])
        item.setArt({"thumb": row["art"]})
        item.setProperties({"right": row["right"], "icon": "melody-%s.png" % row["icon"], "current": row.get("current", ""),
                            "bar": "bar/%d.png" % row["percent"] if row["kind"] == "room" else ""})

    def show_tab(self, tab):
        with self.lock:
            self.tab, self.job = tab, self.job + 1
        self.setProperty("tab", tab)
        if tab == "queue":
            self.show_queue()
        elif tab == "library":
            self.load()
        elif tab == "search":
            self.show_found()
        else:
            self.fill([], "Místnosti", "Načítání…")
            self.rooms_at = 0
            self.refresh()

    def refresh(self):
        """Called by the service a few times per second."""
        if not self.ready or self.closed:
            return
        if self.tab == "queue":
            self.show_queue()
        elif self.tab == "rooms":
            now = time.monotonic()
            if now - self.rooms_at > ROOMS_SECONDS and now - self.touched > 1.5:
                self.rooms_at = now
                self.background(self.load_rooms)
        elif self.tab == "library" and not self.rows and self.getProperty("message") == "Bez spojení":
            self.load()

    def background(self, work, *args):
        """Runs work(job, ...) in a thread; its result is thrown away when the user has gone elsewhere meanwhile."""
        job = self.job

        def run():
            try:
                work(job, *args)
            except Exception as exc:
                self.log("%s: %r" % (work.__name__, exc))
                if job == self.job and not self.closed:
                    offline = isinstance(exc, ConnectionError)
                    self.fill([], self.getProperty("heading"), "Bez spojení" if offline else "Nepodařilo se načíst")
        threading.Thread(target=run, daemon=True).start()

    def show_queue(self):
        player = self.player
        current = (player.current or {}).get("tlid")
        rows = logic.queue_rows(player.tracklist, player.base, player.epoch)
        for row in rows:
            row["current"] = "1" if row["tlid"] == current else ""
        first = self.shown is None or self.shown[0] != "queue"
        position = next((i for i, r in enumerate(rows) if r["current"]), 0) if first else None
        with self.lock:
            if self.tab == "queue":
                self.fill(rows, logic.join("Fronta", player.properties()["count"]), "" if rows else "Fronta je prázdná", position)

    # --- library ---

    def load(self, position=0, into_list=False):
        with self.lock:
            self.job += 1
        row = self.path[-1] if self.path else None
        heading = " › ".join(r["label"] for r in self.path[-2:]) or "Knihovna"
        self.fill([], heading, "Načítání…", 0)
        self.background(self.load_rows, row, heading, position, into_list)

    def load_rows(self, job, row, heading, position, into_list):
        rows = self.player.rows(row)
        with self.lock:
            if job == self.job:
                self.fill(rows, heading, "" if rows else "Nic tu není", position)
                if rows and into_list:  # not when the user is only passing over the tab
                    self.setFocusId(LIST)

    def enter(self, row):
        self.places.append(self.getControl(LIST).getSelectedPosition())
        self.path.append(row)
        self.load(into_list=True)

    def up(self):
        self.path.pop()
        position = self.places.pop()
        if self.from_search and not self.path:
            self.from_search = False
            self.show_tab("search")
            self.getControl(LIST).selectItem(position)
            self.setFocusId(LIST)
        else:
            self.load(position, into_list=True)

    # --- search ---

    def ask(self):
        text = xbmcgui.Dialog().input("Hledat hudbu", self.text).strip()
        if len(text) < 2 or not self.player.server:
            return
        with self.lock:
            self.text, self.found, self.job = text, {}, self.job + 1
            for source in logic.search_sources(self.player.config):
                self.found[source] = None  # still searching
        for source in list(self.found):
            self.background(self.search, source)
        self.show_found()

    def search(self, job, source):
        try:
            rows = self.player.search(self.text, source)
        except Exception as exc:
            self.log("search in %s: %r" % (source, exc))
            rows = []
        with self.lock:
            if self.found.get(source, rows) is None:
                self.found[source] = rows
        if self.tab == "search":
            self.show_found()

    def show_found(self):
        with self.lock:
            rows = [row for found in self.found.values() for row in found or []]
            waiting = [logic.source_name(s) for s, found in self.found.items() if found is None]
            message = "Stiskněte OK a napište, co hledáte" if not self.text else "" if rows or waiting else "Nic nenalezeno"
            heading = logic.join("Hledání", self.text and "„%s“" % self.text, waiting and "hledám: " + ", ".join(waiting))
            self.fill(rows, heading, message, None if self.focused() == LIST else 0)

    # --- rooms ---

    def load_rooms(self, job):
        status = self.player.snapcast("Server.GetStatus")
        with self.lock:
            if job == self.job and time.monotonic() - self.touched > 1.5:
                self.rooms = status
                rows = logic.room_rows(status)
                self.fill(rows, "Místnosti", "" if rows else "Žádná místnost není připojená")

    def change_room(self, row, percent, muted):
        """Shows the new state at once and sends it."""
        self.touched = time.monotonic()
        with self.lock:
            for group in self.rooms["server"]["groups"]:
                for client in group["clients"]:
                    if client["id"] == row["id"]:
                        client["config"]["volume"].update(percent=percent, muted=muted)
                        group["muted"] = group.get("muted") and muted
            self.fill(logic.room_rows(self.rooms), "Místnosti")
        if row["group_muted"] and not muted:
            self.player.commands.put((self.set_group_mute, (row["group"],)))
        self.player.commands.put((self.set_room, (row["id"], percent, muted)))

    def set_group_mute(self, group):
        self.player.snapcast("Group.SetMute", id=group, mute=False)

    def set_room(self, client, percent, muted):
        self.player.snapcast("Client.SetVolume", id=client, volume={"percent": percent, "muted": muted})

    def room_volume(self, row, step):
        self.change_room(row, max(0, min(100, row["percent"] + step)), row["muted"] and step < 0)

    def choose_stream(self, row):
        names = logic.streams(self.rooms)
        choice = xbmcgui.Dialog().select("Zdroj pro " + row["label"], names,
                                         preselect=names.index(row["stream"]) if row["stream"] in names else -1)
        if choice >= 0:
            self.player.commands.put((self.set_stream, (row["group"], names[choice])))

    def set_stream(self, group, stream):
        self.player.snapcast("Group.SetStream", id=group, stream_id=stream)
        self.rooms_at = 0

    # --- choosing ---

    def activate(self, row):
        kind = row["kind"]
        if kind == "queue":
            self.player.do("play", row["tlid"])
        elif kind == "track":
            self.player.do("play_now", [row["uri"]])
        elif kind == "all":
            self.player.do("play_all", row["uris"])
        elif kind == "room":
            self.change_room(row, row["percent"], not row["muted"])
        elif kind == "open":
            if self.tab == "search":
                self.path, self.places, self.tab, self.from_search = [], [], "library", True
                self.setProperty("tab", "library")
            self.enter(row)

    def menu(self, row):
        do, entries = self.player.do, []
        kind = row["kind"] if row else ""
        if kind == "queue":
            entries = [("Přehrát", lambda: do("play", row["tlid"])), ("Odebrat z fronty", lambda: do("remove", row["tlid"]))]
        elif kind == "track" or kind == "all" or kind == "open" and row["type"] in ("album", "playlist"):
            uris = row["uris"] if kind == "all" else [row["uri"]]
            entries = [("Přehrát hned", lambda: do("play_now", uris)), ("Přehrát jako další", lambda: do("play_next", uris)),
                       ("Přidat do fronty", lambda: do("enqueue", uris))]
            if kind != "track":
                entries.insert(0, ("Přehrát místo fronty", lambda: do("play_all", uris)))
        elif kind == "room":
            entries = [("Vybrat zdroj", lambda: self.choose_stream(row))]
        if self.tab == "queue" and self.player.tracklist:
            entries.append(("Vyprázdnit frontu", lambda: do("clear")))
        entries.append(("Nastavení doplňku", lambda: self.leave(settings)))
        if home_menu.supported():
            entries.append(("Odebrat z hlavního menu", lambda: self.leave(lambda: change_menu(False))) if home_menu.installed()
                           else ("Přidat do hlavního menu", lambda: self.leave(lambda: change_menu(True))))
        choice = xbmcgui.Dialog().contextmenu([text for text, _ in entries])
        if choice >= 0:
            entries[choice][1]()

    def leave(self, after):
        self.after = after
        self.close()


def settings():
    xbmcaddon.Addon(home_menu.ADDON_ID).openSettings()


def change_menu(add):
    try:
        if add:
            home_menu.install("Melody")
        else:
            home_menu.remove()
    except Exception as exc:
        xbmc.log("[%s] home menu: %r" % (home_menu.ADDON_ID, exc), xbmc.LOGERROR)
        xbmcgui.Dialog().ok("Melody", "Hlavní menu se nepodařilo upravit.")
        return
    xbmc.executebuiltin("ReloadSkin()")


def main(args):
    if "menu=add" in args or "menu=remove" in args:
        change_menu("menu=add" in args)
    else:
        xbmc.executebuiltin("NotifyAll(%s,open)" % home_menu.ADDON_ID)
