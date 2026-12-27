import importlib.util
import os
import unittest
from datetime import timezone

# Loaded by path: "resources.lib" is already taken by the other add-on's tests.
PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    "weather.skyseer", "resources", "lib", "logic.py")
spec = importlib.util.spec_from_file_location("skyseer_logic", PATH)
logic = importlib.util.module_from_spec(spec)
spec.loader.exec_module(logic)
logic.ZoneInfo = lambda name: timezone.utc  # Windows has no time zone database

LOCATIONS = [{"id": "a", "name": "Alfa"}, {"id": "b", "name": "Beta"}]


def forecast(**extra):
    f = {
        "location": {"id": "a", "name": "Alfa", "timezone": "UTC"},
        "current": {"temperature": {"v": -0.4}, "feels_like": {"v": -3.6}, "humidity": {"v": 88},
                    "wind_speed": {"v": 7.9}, "wind_dir": {"v": 313}, "condition": "clear", "is_day": False,
                    "text": "Jasno"},
        "hourly": [{"time": "2026-12-27T16:00:00Z", "temp": 4.56, "precip_prob": 13, "condition": "showers",
                    "is_day": False}],
        "daily": [{"date": "2026-12-27", "temp_max": 5.7, "temp_min": 1.26, "condition": "rain",
                   "sunrise": "2026-12-27T06:49:26Z", "sunset": None}],
        "stale": False, "updated_at": "2026-12-27T15:59:51.063875298Z",
    }
    f.update(extra)
    return f


class Helpers(unittest.TestCase):
    def test_server_url(self):
        self.assertEqual(logic.server_url(" https://x.cz/ "), "https://x.cz")
        self.assertEqual(logic.server_url("pi:8090"), "http://pi:8090")
        self.assertEqual(logic.server_url(None), "")

    def test_pick_location(self):
        for number, expected in (("1", "a"), ("2", "b"), ("3", "a"), ("0", "a"), ("loc1", "a"), (None, "a")):
            self.assertEqual(logic.pick_location(LOCATIONS, number)["id"], expected)

    def test_temperature(self):
        self.assertEqual(logic.temperature(-0.4, "°C"), "0")
        self.assertEqual(logic.temperature(None, "°C"), "")
        self.assertEqual(logic.with_unit(10, "°F"), "50.0°F")
        self.assertEqual(logic.with_unit(None, "°C"), "")
        self.assertEqual(logic.with_unit(-0.04, "°C"), "0.0°C")

    def test_wind(self):
        self.assertEqual([logic.wind_direction(d, "cs") for d in (0, 22, 23, 313, 338, 360)],
                         ["S", "S", "SV", "SZ", "S", "S"])
        self.assertEqual(logic.speed(36, "m/s"), "10 m/s")

    def test_every_condition_has_texts(self):
        for lang in ("cs", "en"):
            self.assertLessEqual(set(logic.ICONS), set(logic.TEXTS[lang]))


class Properties(unittest.TestCase):
    def test_values(self):
        p = logic.properties(LOCATIONS, forecast(), "cs")
        expected = {
            "Locations": "2", "Location2": "Beta", "Location": "Alfa", "Current.Location": "Alfa", "WeatherProvider": "sky-seer",
            "Current.Temperature": "0", "Current.FeelsLike": "-4", "Current.Wind": "8", "Current.WindDirection": "SZ", "Current.Humidity": "88",
            "Current.OutlookIcon": "31.png", "Current.Precipitation": "13%", "Current.Pressure": "",
            "Today.Sunrise": "6:49", "Today.Sunset": "", "Updated": "27. 12. 15:59",
            "Hourly.1.Time": "16:00", "Hourly.1.Temperature": "4.6°C", "Hourly.1.OutlookIcon": "45.png",
            "Hourly.2.Outlook": "", "Daily.1.LongDay": "Neděle", "Daily.1.LongDate": "27. 12.",
            "Daily.1.HighTemperature": "5.7°C", "Day0.HighTemp": "6", "Day0.Outlook": "Déšť", "Day1.Title": "",
            "Daily.IsFetched": "true", "Map.IsFetched": "",
        }
        self.assertEqual({k: p[k] for k in expected}, expected)
        self.assertTrue(all(isinstance(v, str) for v in p.values()))

    def test_missing_data(self):
        p = logic.properties(LOCATIONS, forecast(current=None, hourly=None, daily=None, stale=True), "en")
        self.assertEqual(p["Current.Condition"], "Unknown")
        self.assertEqual(p["Current.OutlookIcon"], "na.png")
        self.assertEqual(p["Hourly.IsFetched"], "")
        self.assertEqual(p["WeatherProvider"], "sky-seer (old data)")


if __name__ == "__main__":
    unittest.main()
