"""The full-screen window: the same page as on the home screen, bigger. Only for looking."""
import threading

import xbmc
import xbmcaddon
import xbmcgui

from . import connection, home_menu, render

IMAGE = 200
CLOSE, MENU, OK = (9, 10, 92), (11, 117), (7, 100)
REFRESH_SECONDS = 30
SIZE = {"width": 1540, "height": 850, "zoom": 1.2}  # 1848 × 1020 on the screen


class Dashboard(xbmcgui.WindowXML):
    def setup(self):
        self.wake, self.closed, self.again, self.started = threading.Event(), False, None, False
        self.worker = threading.Thread(target=self.work, daemon=True)

    def onInit(self):
        if not self.started:  # Kodi calls it again after returning from another window
            self.started = True
            self.worker.start()

    def work(self):
        self.setProperty("status", "Načítání…")
        render.use_skin()
        while not self.closed:
            self.wake.clear()
            try:
                path = render.picture("window", **SIZE)
                if self.closed:
                    return
                self.getControl(IMAGE).setImage(path, False)
                self.setProperty("status", "")
            except Exception as exc:
                if self.closed:
                    return
                render.log("window: %r" % exc)
                self.setProperty("status", render.problem(exc))
            self.wake.wait(REFRESH_SECONDS)

    def onAction(self, action):
        if action.getId() in CLOSE:
            self.finish()
        elif action.getId() in MENU + OK:
            self.menu()

    def menu(self):
        entries = [("choose", "Vybrat dashboardy"), ("settings", "Nastavení doplňku")]
        if home_menu.supported():
            entries.append(("remove", "Odebrat z hlavního menu") if home_menu.installed() else ("add", "Přidat do hlavního menu"))
        choice = xbmcgui.Dialog().contextmenu([text for _, text in entries])
        if choice >= 0:
            self.finish(entries[choice][0])

    def finish(self, again=None):
        self.again, self.closed = again, True
        self.wake.set()
        self.close()


def choose(addon):
    """Lets the user choose the dashboards, returns True when some are set."""
    try:
        found = connection.list_dashboards(addon.getSetting("url"), addon.getSetting("token"))
    except Exception as exc:
        render.log("dashboards: %r" % exc)
        xbmcgui.Dialog().ok("Home Assistant", render.problem(exc) + ". Zkontrolujte nastavení doplňku.")
        return False
    now = connection.paths(addon.getSetting("dashboard"))
    chosen = xbmcgui.Dialog().multiselect("Dashboardy na stránce", [title for _, title in found],
                                          preselect=[i for i, (path, _) in enumerate(found) if path in now])
    if chosen:
        addon.setSetting("dashboard", ",".join(found[i][0] for i in chosen))
    return bool(chosen or now)


def change_menu(add):
    try:
        if add:
            home_menu.install("Home Assistant")
        else:
            home_menu.remove()
    except Exception as exc:
        render.log("home menu: %r" % exc, xbmc.LOGERROR)
        xbmcgui.Dialog().ok("Home Assistant", "Hlavní menu se nepodařilo upravit.")
        return
    xbmc.executebuiltin("ReloadSkin()")


def ready():
    """The settings, asking for what is missing; None = the user gave up."""
    addon = xbmcaddon.Addon(render.ADDON_ID)
    if not (connection.ws_url(addon.getSetting("url")) and addon.getSetting("token")):
        addon.openSettings()
        addon = xbmcaddon.Addon(render.ADDON_ID)
        if not (connection.ws_url(addon.getSetting("url")) and addon.getSetting("token")):
            return None
    if not connection.paths(addon.getSetting("dashboard")) and not choose(addon):
        return None
    return addon


def main(args):
    if "menu=add" in args or "menu=remove" in args:
        change_menu("menu=add" in args)
        return
    try:
        repaired = home_menu.repair()
    except Exception as exc:
        render.log("home menu: %r" % exc, xbmc.LOGERROR)
        repaired = False
    home = xbmcgui.Window(10000)
    if home.getProperty(render.ADDON_ID):  # already open
        return
    home.setProperty(render.ADDON_ID, "1")
    again = None
    try:
        while True:
            addon = ready()
            if not addon:
                return
            window = Dashboard("script-hadash-main.xml", addon.getAddonInfo("path"), "Default", "1080i")
            window.setup()
            window.doModal()
            window.closed = True
            window.wake.set()
            if window.worker.is_alive():
                window.worker.join(15)
            again = window.again
            del window
            if again == "choose":
                choose(addon)
            elif again == "settings":
                addon.openSettings()
            else:
                break
    finally:
        home.clearProperty(render.ADDON_ID)
        home.setProperty("HomeAssistant.reload", "1")  # settings may have changed
    if again in ("add", "remove"):
        change_menu(again == "add")
    elif repaired:
        xbmc.executebuiltin("ReloadSkin()")
