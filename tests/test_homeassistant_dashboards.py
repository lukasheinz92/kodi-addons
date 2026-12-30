import json
import os
import sys
import tempfile
import types
import unittest
from datetime import timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                "script.homeassistant.dashboards", "resources", "lib"))
sys.modules.setdefault("websocket", types.ModuleType("websocket"))
from hadash import canvas, cards, connection, home_menu, logic, page  # noqa: E402

NOW = 1798394400.0  # 2026-12-27T18:00:00Z


def state(s, lc=NOW, **attrs):
    return {"s": s, "a": attrs, "lc": lc}


def data(**states):
    d = cards.Data()
    d.now, d.zone = NOW, timezone.utc
    d.states = {k.replace("__", "."): v for k, v in states.items()}
    return d


class Logic(unittest.TestCase):
    def test_numbers(self):
        self.assertEqual([logic.fmt(v) for v in (1.25, -0.04, -3.5, None)], ["1,2", "0,0", "−3,5", "–"])
        self.assertEqual([logic.number(v) for v in ("5", "unavailable", None, "nan")], [5.0, None, None, None])

    def test_colors_match_the_card(self):
        self.assertEqual(logic.temp_color(10), logic.COLD)
        self.assertEqual(logic.temp_color(30), logic.WARM)
        self.assertEqual(logic.temp_color(None), logic.GREY)

    def test_time(self):
        self.assertEqual([logic.ago(s) for s in (10, 300, 3600, 5400)], ["právě teď", "5 min", "1 h", "1 h 30 min"])
        self.assertEqual(logic.parse_iso("2026-12-27T18:00:00Z"), NOW)
        self.assertEqual(logic.parse_iso("2026-12-27T19:00:00.500000+01:00"), NOW + 0.5)
        self.assertEqual(logic.parse_iso("2026-12-27T13:00:00-05:00"), NOW)
        self.assertEqual(logic.midnight(NOW, timezone.utc), NOW - 18 * 3600)

    def test_series(self):
        line, _ = logic.series([(NOW - 90000, 20.0), (NOW - 3600, 21.0)], 22.0, NOW)
        self.assertEqual((len(line), line[0][1], line[-1]), (73, 20.0, (NOW, 22.0)))
        self.assertEqual(logic.series([], None, NOW), ([], []))

    def test_runs(self):
        day0 = NOW - 18 * 3600
        found, total = logic.runs([(day0 - 50, "on"), (day0 + 3600, "off"), (NOW - 1800, "on")], day0, NOW)
        self.assertEqual((len(found), total), (2, 5400))

    def test_visibility(self):
        q = lambda text: {"visibility": [{"condition": "screen", "media_query": text}]}
        self.assertFalse(logic.visible(q("(max-width: 767px)")))
        self.assertTrue(logic.visible(q("(min-width: 768px)")))

    def test_collect(self):
        first = {"views": [{"sections": [{"cards": [
            {"type": "custom:sky-seer-card", "location": "x"}, {"type": "custom:cerpadlo-card", "entity": "switch.p", "enable": "i.e"},
            {"type": "custom:ventily-card"}, {"type": "custom:svetla-card"},
            {"type": "custom:teplota-card", "entity": "sensor.a"}, {"type": "custom:teplota-card", "entity": "sensor.out"},
            {"type": "tile", "entity": "calendar.c", "hide_state": True}, {"type": "tile", "entity": "counter.c"}]}]}]}
        second = {"views": [{"sections": [
            {"cards": [{"type": "custom:sky-seer-card", "location": "y"}, {"type": "custom:cerpadlo-card", "entity": "switch.p", "enable": "i.e"}]},
            {"cards": [{"type": "heading", "heading": "F"}, {"type": "heading", "heading": "sub", "heading_style": "subtitle"},
                       {"type": "custom:teplota-card", "entity": "sensor.a", "name": "avg"},
                       {"type": "custom:topeni-card", "entities": ["climate.1", {"entity": "climate.2", "name": "N"},
                                                                   {"group": "G", "entities": ["climate.3", {"entity": "climate.4"}]}]}]},
            {"cards": [{"type": "heading", "heading": "empty"}, {"type": "custom:baterie-card", "entities": ["sensor.b"]}, {"type": "new"}]}]}]}
        f = logic.collect([first, second])
        self.assertEqual((f["weather"]["location"], len(f["pumps"]), f["ignored"]), ("x", 1, ["new"]))
        self.assertEqual([c["entity"] for c in f["charts"]], ["sensor.out"])  # sensor.a has its place on the floor
        self.assertEqual([c["entity"] for c in f["tiles"]], ["counter.c"])
        self.assertEqual([x["name"] for x in f["floors"]], ["F"])
        self.assertEqual([c["name"] for c in f["floors"][0]["charts"]], ["avg"])
        self.assertEqual(f["floors"][0]["valves"], [{"name": None, "entities": ["climate.1"]}, {"name": "N", "entities": ["climate.2"]},
                                                    {"name": "G", "entities": ["climate.3", "climate.4"]}])

    def test_valve_status(self):
        v = lambda cur, target, action="idle", s="heat": (s, {"current_temperature": cur, "temperature": target, "hvac_action": action})
        text = lambda *valves: logic.valve_status(valves)["text"]
        self.assertEqual(text(v(20, 22, "heating")), "topí, chybí 2,0°")
        self.assertEqual(text(v(20, 22)), "čeká, chybí 2,0°")
        self.assertEqual(text(v(20, 20.3)), "v cíli")
        self.assertEqual(text(v(22, 20)), "nad cílem +2,0°")
        self.assertEqual(text(v(22, 20, s="off")), "vypnuto")
        self.assertEqual(text(("unavailable", {})), "nedostupné")
        group = logic.valve_status([v(20, 21, "heating"), v(20, 18), ("unavailable", {})])
        self.assertEqual((group["text"], group["mixed"], group["target"], group["cur"]), ("topí 1/2, chybí 1,0°", True, 21, 20))


class FakeSocket:
    def __init__(self, answers):
        self.answers, self.sent = answers, []

    def send(self, text):
        self.sent.append(json.loads(text))

    def recv(self):
        return json.dumps(self.answers.pop(0))

    def close(self, timeout=None):
        self.closed = True


class Connection(unittest.TestCase):
    def test_url_and_paths(self):
        self.assertEqual(connection.ws_url(" https://ha.x.cz/ "), "wss://ha.x.cz/api/websocket")
        self.assertEqual(connection.ws_url("ha:8123"), "ws://ha:8123/api/websocket")
        self.assertEqual([connection.ws_url(u) for u in ("", None, "ftp://x")], ["", "", ""])
        self.assertEqual(connection.paths(" a, b,,"), ["a", "b"])

    def session(self, *answers):
        sock = FakeSocket([{"type": "auth_required"}] + list(answers))
        connection.websocket.create_connection = lambda url, timeout: sock
        return sock

    def test_ask(self):
        self.session({"type": "auth_ok"}, {"id": 2, "type": "result", "success": True, "result": None},
                     [{"id": 3, "type": "result", "success": False, "error": {"message": "no"}},
                      {"id": 1, "type": "result", "success": True, "result": 5}],
                     {"id": 2, "type": "event", "event": {"a": {}}})
        with connection.Session("http://x", "t") as s:
            one, two, three = s.ask([{"type": "x"}, {"type": "subscribe_entities"}, {"type": "y"}])
        self.assertEqual((one, two, str(three)), (5, {"a": {}}, "no"))

    def test_wrong_token(self):
        sock = self.session({"type": "auth_invalid"})
        with self.assertRaises(PermissionError):
            connection.Session("http://x", "t")
        self.assertTrue(sock.closed)


class Menu(unittest.TestCase):
    def test_menu_item(self):
        text = "<menu><shortcut><defaultID>weather</defaultID></shortcut></menu>"
        once = home_menu._menu_text(text, "HA")
        self.assertEqual(home_menu._menu_text(once, "HA").count(home_menu.ACTION), 1)
        self.assertLess(once.index(home_menu.ACTION), once.index("weather"))
        self.assertNotIn(home_menu.ACTION, home_menu._menu_text(once, "", add=False))

    def test_skin_is_restored_exactly_next_to_the_calendar(self):
        with tempfile.TemporaryDirectory() as folder:
            source = os.path.join(folder, "source.xml")
            home_menu._write(source, "<includes/>")
            files = {}
            for name, after, _ in home_menu.LINES:
                files[name] = "<x>\r\n\t%s\r\n\t<include>CalendarCaldavWidget</include>\r\n</x>\r\n" % after
                home_menu._write(os.path.join(folder, name), files[name])
            home_menu._patch_skin(folder, source)
            home_menu._patch_skin(folder, source)
            for name, _, line in home_menu.LINES:
                self.assertEqual(home_menu._read(os.path.join(folder, name)).count(line), 1)
            home_menu._patch_skin(folder, source, add=False)
            self.assertEqual({n: home_menu._read(os.path.join(folder, n)) for n in files}, files)


class Drawing(unittest.TestCase):
    CONFIG = {"views": [{"sections": [{"cards": [
        {"type": "custom:sky-seer-card", "location": "x"}, {"type": "custom:cerpadlo-card", "entity": "switch.p", "enable": "input_boolean.e"},
        {"type": "custom:ventily-card"}, {"type": "custom:teplota-card", "entity": "sensor.t"}, {"type": "custom:svetla-card"},
        {"type": "tile", "entity": "sensor.t"}, {"type": "custom:baterie-card", "entities": ["sensor.b", "sensor.no"]},
        {"type": "heading", "heading": "H", "icon": "mdi:home"}, {"type": "custom:teplota-card", "entity": "sensor.no", "variant": "average"},
        {"type": "custom:topeni-card", "entities": ["climate.termostat_1", {"group": "G", "entities": ["climate.termostat_2", "climate.no"]}]}]}]}]}

    def draw(self, d, configs=None, **size):
        p = page.Page(configs or [self.CONFIG], **size)
        for _, x, y, w, h in p.places:
            self.assertTrue(x >= 0 and y >= 0 and x + w <= p.width + 0.01 and y + h <= p.height + 0.01)
        p.draw(p.changed(d))
        self.assertEqual(p.changed(d), [])
        return p

    def test_everything_unavailable(self):
        p = self.draw(data())
        self.assertEqual((p.image.size, p.image.mode), ((page.WIDTH, page.HEIGHT), "RGBA"))

    def test_full_screen_and_empty_page(self):
        self.assertEqual(self.draw(data(), width=1540, height=850, zoom=1.2).image.size, (1848, 1020))
        self.draw(data(), [{"views": []}])

    def test_many_valves_fit(self):
        many = {"views": [{"cards": [{"type": "heading", "heading": "H"}, {"type": "custom:topeni-card", "entities": ["climate.%d" % i for i in range(20)]}]}]}
        self.draw(data(), [self.CONFIG, many])

    def test_only_the_changed_card_is_drawn_again(self):
        valves = {"climate__termostat_%d" % i: state("heat", hvac_action="heating", current_temperature=19, temperature=22,
                                                     friendly_name="Termostat velmi dlouhé jméno %d" % i) for i in range(12)}
        d = data(sensor__t=state("21.5"), sensor__b=state("5"), switch__p=state("on"), light__a=state("on", group_entities=[]), **valves)
        d.history = {"sensor.t": [(NOW - 80000, "20"), (NOW - 40000, "unavailable"), (NOW - 100, "21.5")]}
        d.forecast[("x", None)] = {
            "location": {"name": "X"}, "updated_at": "2026-12-27T17:55:00.123456789Z", "current": {}, "nowcast": {"starts_in": 5},
            "hourly": [{"time": "2026-12-27T%02d:00:00Z" % h, "temp": None if h == 20 else h - 20.5, "temp_adj": 0.5, "precip": 1,
                        "precip_prob": 50, "condition": c} for h, c in zip(range(18, 24), ("clear", "partly", "storm", "sleet", "fog", "zzz"))],
            "daily": [{"date": "2026-12-27", "temp_max": 5, "temp_min": 5, "condition": "drizzle"}, {"date": "2026-12-28"}]}
        p = self.draw(d)
        d.states["switch.p"] = state("off")
        self.assertEqual([type(p.places[i][0]).__name__ for i, _, _ in p.changed(d)], ["Pump"])

    def test_theme(self):
        before = dict(vars(canvas.Theme))
        try:
            canvas.set_theme({"button_focus": "FF009688", "selected": "FF11E7B1", "white": "bad"})
            r, g, b = canvas.Theme.accent
            self.assertTrue(g > b > r)
            self.assertEqual((canvas.Theme.selected, canvas.Theme.fg), (before["selected"], before["fg"]))  # green does not mean warm
        finally:
            for k in ("accent", "selected", "fg"):
                setattr(canvas.Theme, k, before[k])
            logic.set_scale(logic.COLD, logic.WARM)


if __name__ == "__main__":
    unittest.main()
