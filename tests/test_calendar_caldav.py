import importlib.util
import json
import os
import tempfile
import unittest
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from unittest import mock

LIB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "script.calendar.caldav",
                   "resources", "lib")


def load(name):  # by path: "resources.lib" is already taken by the other add-on's tests
    spec = importlib.util.spec_from_file_location("calendar_" + name, os.path.join(LIB, name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


logic, caldav, home_menu = load("logic"), load("caldav"), load("home_menu")
CET = timezone(timedelta(hours=1))


def ics(*events):
    return "BEGIN:VCALENDAR\r\n" + "".join("BEGIN:VEVENT\r\nUID:u\r\n%s\r\nEND:VEVENT\r\n" % e.replace("\n", "\r\n")
                                           for e in events) + "END:VCALENDAR\r\n"


def starts(text, first=date(2026, 12, 1), last=date(2027, 1, 31), local=CET):
    return sorted(e["start"] for e in logic.expand(text, first, last, local))


class Ical(unittest.TestCase):
    def test_utc_text_and_alarm(self):
        e, = logic.expand(ics("DTSTART:20261227T230000Z\nDTEND:20261228T000000Z\nSUMMARY:Dlouhý \n název\\, a\\nb\n"
                              "BEGIN:VALARM\nDESCRIPTION:alarm\nTRIGGER:-PT9H\nEND:VALARM\nLOCATION;X=\"a:b\":Brno"),
                          date(2026, 12, 28), date(2026, 12, 28), CET)
        self.assertEqual((e["start"], e["end"]), (datetime(2026, 12, 28), datetime(2026, 12, 28, 1)))
        self.assertEqual((e["title"], e["location"], e["description"]), ("Dlouhý název, a\nb", "Brno", ""))

    def test_all_day_end_is_exclusive(self):
        e, = logic.expand(ics("DTSTART;VALUE=DATE:20261224\nDTEND;VALUE=DATE:20261227"),
                          date(2026, 12, 26), date(2026, 12, 31))
        self.assertEqual(sorted(logic.by_day([e])), [date(2026, 12, d) for d in (24, 25, 26)])
        self.assertEqual(logic.expand(ics("DTSTART;VALUE=DATE:20261224"), date(2026, 12, 25), date(2026, 12, 31)), [])

    def test_weekly_until_exdate_and_moved(self):
        text = ics("DTSTART:20261203T100000\nDURATION:PT1H\nRRULE:FREQ=WEEKLY;UNTIL=20261231T090000Z;BYDAY=TH\n"
                   "EXDATE:20261210T100000", "DTSTART:20261218T120000\nRECURRENCE-ID:20261217T100000",
                   "DTSTART:20261224T100000\nRECURRENCE-ID:20261224T100000\nSTATUS:CANCELLED")
        self.assertEqual(starts(text), [datetime(2026, 12, 3, 10), datetime(2026, 12, 18, 12),
                                        datetime(2026, 12, 31, 10)])

    def test_yearly_birthday_and_broken_rule(self):
        self.assertEqual(starts(ics("DTSTART;VALUE=DATE:19920115\nRRULE:FREQ=YEARLY;INTERVAL=1;BYMONTH=1")),
                         [datetime(2027, 1, 15)])
        self.assertEqual(starts(ics("DTSTART;VALUE=DATE:20261205\nRRULE:FREQ=NONSENSE")), [datetime(2026, 12, 5)])
        self.assertEqual(starts(ics("SUMMARY:no start")), [])

    def test_summer_time(self):
        if logic.zone("Europe/Prague") is None:
            self.skipTest("no time zone database")
        prague = logic.zone("Europe/Prague")
        text = ics("DTSTART;TZID=Europe/Prague:20260326T100000\nDTEND;TZID=Europe/Prague:20260326T110000\n"
                   "RRULE:FREQ=WEEKLY;COUNT=2")
        self.assertEqual(starts(text, date(2026, 3, 1), date(2026, 4, 30), prague),
                         [datetime(2026, 3, 26, 10), datetime(2026, 4, 2, 10)])
        self.assertEqual(starts(text, date(2026, 3, 1), date(2026, 4, 30), timezone.utc),
                         [datetime(2026, 3, 26, 9), datetime(2026, 4, 2, 8)])

    def test_emoji(self):
        self.assertEqual(logic.split_mark("\U0001F7E1 Plast"), ("Plast", "F5C842"))
        self.assertEqual(logic.split_mark("\u26AB Směsný odpad"), ("Směsný odpad", "8C96A1"))
        self.assertEqual(logic.split_mark("Kino \U0001F3AC s Janou"), ("Kino s Janou", None))
        self.assertEqual(logic.split_mark("\U0001F389"), ("\U0001F389", None))
        self.assertEqual(logic.split_mark(""), ("", None))

    def test_html_description(self):
        self.assertEqual(logic.plain("a<br>b &amp; <b>c</b>"), "a\nb & c")
        self.assertEqual(logic.plain("1 < 2 &amp;"), "1 < 2 &amp;")


class Views(unittest.TestCase):
    def test_grid_and_months(self):
        days = logic.grid(date(2027, 1, 15))
        self.assertEqual((len(days), days[0]), (42, date(2026, 12, 28)))
        self.assertEqual(logic.add_months(date(2027, 1, 31), 1), date(2027, 2, 28))
        self.assertEqual(logic.add_months(date(2027, 1, 31), -1), date(2026, 12, 31))

    def test_agenda_shows_long_event_once(self):
        long = {"title": "l", "start": datetime(2026, 12, 24), "end": datetime(2026, 12, 27), "all_day": True}
        late = {"title": "x", "start": datetime(2026, 12, 25, 20), "end": datetime(2026, 12, 26), "all_day": False}
        days = logic.by_day([late, long])
        self.assertEqual(logic.agenda(days, date(2026, 12, 25)), [(date(2026, 12, 25), long), (date(2026, 12, 25), late)])
        self.assertEqual(logic.agenda(days, date(2026, 12, 23)), [(date(2026, 12, 24), long), (date(2026, 12, 25), late)])
        self.assertEqual(logic.when(long, date(2026, 12, 25), "cs"), "do 26. 12.")
        self.assertEqual(logic.when(late, date(2026, 12, 25), "cs"), "20:00 – 0:00")

    def test_texts(self):
        d = date(2026, 12, 27)
        self.assertEqual(logic.long_date(d, "cs"), "Neděle 27. prosince")
        self.assertEqual([logic.relative(d + timedelta(days=n), d, "cs") for n in (0, 1, 3, 7, -2)],
                         ["Dnes", "Zítra", "Za 3 dny", "Za 7 dní", "Před 2 dny"])
        self.assertRegex(logic.rgb("#4e9a06ff"), "^[0-9A-F]{6}$")
        self.assertEqual(logic.rgb("rubbish"), logic.rgb(""))


class Client(unittest.TestCase):
    def test_requests_stay_on_the_server_and_skip_address_books(self):
        reply = ET.fromstring(
            '<d:multistatus xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:caldav">'
            '<d:response><d:href>https://evil.example/u/cal/</d:href><d:propstat><d:prop><d:resourcetype><c:calendar/>'
            '</d:resourcetype></d:prop></d:propstat></d:response>'
            '<d:response><d:href>/u/book/</d:href></d:response></d:multistatus>')
        client = caldav.Client("cal.example/u", "u", "p")
        with mock.patch.object(client, "_request", return_value=reply):
            self.assertEqual(client.calendars(), [{"href": "https://cal.example/u/cal/", "name": "cal", "color": ""}])


class HomeMenu(unittest.TestCase):
    INCLUDES = '<includes>\r\n\t<include file="Includes_Home.xml" />\r\n</includes>\r\n'
    HOME = ("<window>\n\t<include>skinshortcuts-template-PersonalWidgetVariable</include>\n\t\t<onright condition=\""
            "String.IsEqual(Container(9000).ListItem.Property(widget),PersonalWidgetPanel)\">23000</onright>\n</window>\n")
    SOURCE = os.path.join(os.path.dirname(LIB), "skins", "home", home_menu.INCLUDES)

    def read(self, folder, name):
        with open(os.path.join(folder, name), encoding="utf-8", newline="") as f:
            return f.read()

    def skin(self, folder, home=None):
        for name, text in (("Includes.xml", self.INCLUDES), ("Home.xml", home or self.HOME)):
            with open(os.path.join(folder, name), "w", encoding="utf-8", newline="") as f:
                f.write(text)

    def test_patch_twice_and_back(self):
        with tempfile.TemporaryDirectory() as folder:
            self.skin(folder)
            home_menu._patch_skin(folder, self.SOURCE)
            home_menu._patch_skin(folder, self.SOURCE)
            for name, _, line in home_menu.LINES:
                self.assertEqual(self.read(folder, name).count(line), 1)
            home_menu._patch_skin(folder, self.SOURCE, add=False)
            self.assertEqual(self.read(folder, "Includes.xml"), self.INCLUDES)
            self.assertEqual(self.read(folder, "Home.xml"), self.HOME)
            self.assertEqual(sorted(os.listdir(folder)), ["Home.xml", "Includes.xml"])

    def test_unknown_skin_is_left_alone(self):
        with tempfile.TemporaryDirectory() as folder:
            self.skin(folder, "<window>\n</window>\n")
            with self.assertRaises(ValueError):
                home_menu._patch_skin(folder, self.SOURCE)
            self.assertEqual(self.read(folder, "Includes.xml"), self.INCLUDES)

    def test_menu_item_goes_above_the_weather(self):
        menu = ("<shortcuts><shortcut><defaultID>movies</defaultID><action>a</action></shortcut>"
                "<shortcut><defaultID>weather</defaultID><action>b</action></shortcut></shortcuts>")
        text = home_menu._menu_text(home_menu._menu_text(menu, "Kalendář"), "Kalendář")
        ids = [e.text for e in ET.fromstring(text).iter("defaultID")]
        self.assertEqual(ids, ["movies", home_menu.ADDON_ID, "weather"])
        self.assertNotIn(home_menu.ADDON_ID, home_menu._menu_text(text, "", add=False))
        rows = json.dumps([["mainmenu", "movies", "widget", "MoviesWidget"]])
        added = home_menu._properties_text(home_menu._properties_text(rows))
        self.assertEqual(len(json.loads(added)), 5)
        self.assertEqual(json.loads(home_menu._properties_text(added, add=False)), json.loads(rows))


if __name__ == "__main__":
    unittest.main()
