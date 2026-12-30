"""The service: the connection to Mopidy, the properties shown by the panel on the home screen and by the window, and the
window itself. It is connected only while one of them is visible.

It is one long run on purpose: every start of a Python script costs Kodi about 4 MB that it never gives back. So the panel
and the item in the main menu only send NotifyAll(script.mopidy.melody,<command>[,<number>]) and no script is started.
The command open shows the window, open-queue, open-library, open-search and open-rooms show it at that place."""
import json
import threading
import time

import xbmc
import xbmcaddon
import xbmcgui

from . import home_menu, logic

PREFIX = "Melody."
VISIBLE = ("Window.IsActive(home) + String.IsEqual(Container(9000).ListItem.Property(widget),MelodyWidget)"
           " + !System.ScreenSaverActive")
RETRY_SECONDS, KEEP_SECONDS = 5, 30


def log(text, level=xbmc.LOGWARNING):
    xbmc.log("[%s] %s" % (home_menu.ADDON_ID, text), level)


def notify(text):
    icon = xbmcaddon.Addon(home_menu.ADDON_ID).getAddonInfo("icon")
    xbmcgui.Dialog().notification("Melody", text, icon, 5000, False)


def address():
    return logic.base_url(xbmcaddon.Addon(home_menu.ADDON_ID).getSetting("url"))


class Service(xbmc.Monitor):
    def __init__(self):
        super().__init__()
        self.wake, self.open, self.stopped, self.window = threading.Event(), None, False, None
        self.player, self.shown, self.retry, self.visible_at, self.base = None, {}, 0, 0, None

    # --- called by Kodi ---

    def onNotification(self, sender, method, data):
        if sender != home_menu.ADDON_ID:
            return
        command = method.split(".", 1)[-1]
        if command.split("-")[0] == "open":
            self.open = command
        elif self.player:
            try:
                value = json.loads(data) if data else None
            except ValueError:
                value = None
            self.player.do(command, value if isinstance(value, (int, float)) else None)

    def onSettingsChanged(self):
        self.base = None  # read again
        self.wake.set()

    # --- the thread that keeps the screen up to date ---

    def work(self):
        # When the add-on is stopped, Kodi closes the window itself; calling close() here would wait for Kodi, and Kodi for us.
        while not (self.stopped or self.abortRequested()):
            try:
                playing = self.step()
            except Exception as exc:
                log("%r" % exc)
                playing = False
            self.wake.wait(0.25 if playing else 0.5)
            self.wake.clear()
        if self.player:
            self.player.stop()

    def step(self):
        """One look at the screen; True = something is moving there."""
        window, now = self.window, time.monotonic()
        if not window and not xbmc.getCondVisibility(VISIBLE):
            if self.player and self.player.server and now - self.visible_at > KEEP_SECONDS:
                self.player.disconnect()
            return False
        self.visible_at = now
        if self.player is None:
            from .player import Player  # loaded when the player is used for the first time
            self.player = Player(self.wake.set, log, notify)
        player = self.player
        if self.base is None:
            self.base, self.retry = address(), 0
            if player.base != self.base:
                player.disconnect()
        if not self.base:
            self.publish({"status": "Stiskněte OK a nastavte adresu Mopidy"})
            return False
        if not player.server:
            if now < self.retry:
                return False
            try:
                player.connect(self.base)
            except Exception as exc:
                log("%s: %r" % (self.base, exc))
                self.retry = time.monotonic() + RETRY_SECONDS
                self.publish({"status": "Mopidy není dostupné", "online": ""})
                return False
        player.check()
        self.publish(dict(player.properties(), status=""))
        if window:
            window.refresh()
        return player.state == "playing"

    def publish(self, properties):
        home = xbmcgui.Window(10000)
        for name, value in properties.items():
            if self.shown.get(name) != value:
                self.shown[name] = value
                home.setProperty(PREFIX + name, value)

    # --- the main thread: opens the window ---

    def run(self):
        try:
            if home_menu.repair():
                xbmc.executebuiltin("ReloadSkin()")
        except Exception as exc:
            log("home menu: %r" % exc)
        worker = threading.Thread(target=self.work, daemon=True)
        worker.start()
        while not self.waitForAbort(0.1):
            if self.open:
                try:
                    self.show(self.open.partition("-")[2])
                except Exception as exc:
                    log("window: %r" % exc, xbmc.LOGERROR)
                self.window, self.open = None, None
        self.stopped = True
        self.wake.set()
        worker.join(3)

    def show(self, tab=""):
        from . import ui

        if not address():
            xbmcaddon.Addon(home_menu.ADDON_ID).openSettings()
            self.base = None
            if not address():
                return
        for _ in range(20):  # the thread creates the player when it sees that the window is wanted
            if self.player:
                break
            self.window = self.window or ui.Waiting()
            self.wake.set()
            if self.waitForAbort(0.05):
                return
        window = ui.Window("script-melody-main.xml", xbmcaddon.Addon(home_menu.ADDON_ID).getAddonInfo("path"), "Default", "1080i")
        window.setup(self.player, log, tab)
        self.window = window
        self.wake.set()
        window.doModal()
        self.window = None
        window.finish()
        if window.after:
            window.after()


def run():
    Service().run()
