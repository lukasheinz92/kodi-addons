import json
import os
import sys
import tempfile
import threading
import time
import types
import unittest
import xml.etree.ElementTree as ET

ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "script.mopidy.melody")
sys.path.insert(0, os.path.join(ROOT, "resources", "lib"))
sys.modules.setdefault("websocket", types.ModuleType("websocket"))  # the network is not used here

from melody import home_menu, logic  # noqa: E402
from melody.player import Player  # noqa: E402

BASE = "http://mopidy:6680"
TRACK = {"uri": "jellyfin:track:1", "name": "Wake", "artists": [{"name": "Linkin Park"}], "length": 100000, "date": "2007-05-14",
         "album": {"uri": "jellyfin:album:1", "name": "Minutes to Midnight"}}
RADIO = {"uri": "radiobrowser:station:1", "name": "Radio Beat", "length": None}


class LogicTest(unittest.TestCase):
    def test_base_url(self):
        for text in ("mopidy:6680", "http://mopidy:6680/", "http://mopidy:6680/melody/", " http://mopidy:6680/melody/#/queue "):
            self.assertEqual(logic.base_url(text), BASE)
        self.assertEqual(logic.base_url(" "), "")
        self.assertEqual(logic.ws_url(BASE), "ws://mopidy:6680/mopidy/ws")
        self.assertEqual(logic.ws_url("https://m.example"), "wss://m.example/mopidy/ws")

    def test_texts(self):
        self.assertEqual([logic.duration(x) for x in (None, 0, 61999, 3600000)], ["", "0:00", "1:01", "1:00:00"])
        self.assertEqual([logic.plural(n, "a", "b", "c") for n in (1, 2, 4, 5)], ["1 a", "2 b", "4 b", "5 c"])
        self.assertEqual(logic.year("0001-01-01"), "")
        untagged = {"uri": "local:track:x", "name": "FLERET - Sbohem galánečko.mp3"}
        self.assertEqual((logic.artist(untagged), logic.title(untagged)), ("FLERET", "Sbohem galánečko"))

    def test_art(self):
        self.assertIn("uri=jellyfin%3Aalbum%3A1&size=256&kind=album", logic.track_art(BASE, TRACK, 256))
        self.assertTrue(logic.track_art(BASE, TRACK, 256, 7).endswith("&v=7"))
        self.assertEqual(logic.art_url("", "x:y", 256), "")

    def test_search_rows(self):
        found = [{"tracks": [TRACK] * 3, "albums": [{"uri": "a:1", "name": "A"}], "artists": []}]
        limits = {"tracks": 2, "albums": 5, "artists": 5}
        self.assertEqual([r["label"] for r in logic.search_rows(found, "jellyfin", limits, BASE)], ["A", "Wake", "Wake"])
        self.assertEqual([r["label"] for r in logic.search_rows(found, "youtube", limits, BASE)], ["Wake", "Wake", "A"])
        config = {"search_limits": {"tracks": 3}, "search_limits_by_source": {"zzz": {}, "local": {"tracks": 4}, "jellyfin": {}}}
        self.assertEqual(logic.search_sources(config), ["jellyfin", "local", "zzz"])
        self.assertEqual([logic.search_limits(config, s)["tracks"] for s in ("local", "zzz")], [4, 3])

    def test_rooms(self):
        def client(name, percent, muted=False, connected=True):
            return {"id": name, "connected": connected, "host": {"name": name},
                    "config": {"name": "", "volume": {"percent": percent, "muted": muted}}}
        status = {"server": {"streams": [{"id": "Mopidy"}], "groups": [
            {"id": "1", "muted": False, "stream_id": "Mopidy", "clients": [client("b", 44), client("off", 1, connected=False)]},
            {"id": "2", "muted": True, "stream_id": "Mopidy", "clients": [client("a", 100)]}]}}
        self.assertEqual([(r["label"], r["right"], r["muted"]) for r in logic.room_rows(status)],
                         [("a", "ztlumeno", True), ("b", "44 %", False)])


class FakeServer:
    def __init__(self):
        self.calls, self.answers = [], {"tracklist.get_tl_tracks": [], "tracklist.index": 0, "playlists.get_uri_schemes": ["m3u"],
                                        "tracklist.add": [{"tlid": 9, "track": TRACK}]}

    def call(self, method, **params):
        self.calls.append((method, params))
        return self.answers.get(method)

    def close(self):
        pass


class PlayerTest(unittest.TestCase):
    def setUp(self):
        self.player, self.server = Player(), FakeServer()
        self.player.server, self.player.base = self.server, BASE
        self.addCleanup(self.player.stop)

    def do(self, *command):
        self.server.calls = []
        self.player.do(*command)
        done = threading.Event()
        self.player.commands.put((done.set, ()))
        self.assertTrue(done.wait(5))
        return self.server.calls

    def start(self, track):
        self.player._event("track_playback_started", {"tl_track": {"tlid": 1, "track": track}})

    def test_events(self):
        self.start(TRACK)
        self.player._event("seeked", {"time_position": 50000})
        shown = self.player.properties()
        self.assertEqual((shown["state"], shown["title"], shown["position"], shown["length"], shown["percent"]),
                         ("playing", "Wake", "0:50", "1:40", "50"))
        self.player._event("track_playback_paused", {"time_position": 60000})
        time.sleep(0.02)
        self.assertEqual(self.player.position(), 60000)
        self.assertTrue(all(isinstance(v, str) for v in shown.values()))

    def test_stream(self):
        self.start(RADIO)
        self.player._event("stream_title_changed", {"title": "Pink Floyd - Time"})
        shown = self.player.properties()
        self.assertEqual((shown["title"], shown["artist"], shown["length"]), ("Pink Floyd - Time", "Radio Beat", "živě"))
        self.start(TRACK)  # a late title of the station must not rename the track
        self.player._event("stream_title_changed", {"title": "Pink Floyd - Time"})
        self.assertEqual(self.player.properties()["title"], "Wake")

    def test_nothing_plays(self):
        self.assertEqual(self.player.properties()["title"], "")
        self.assertEqual(self.player.properties()["volume"], "–")

    def test_commands(self):
        self.assertEqual(self.do("toggle"), [("playback.play", {})])
        self.start(TRACK)
        self.assertEqual(self.do("toggle"), [("playback.pause", {})])
        self.player._event("seeked", {"time_position": 95000})
        self.assertEqual(self.do("seek", 10), [("playback.seek", {"time_position": 99000})])
        self.assertEqual(self.do("previous"), [("playback.seek", {"time_position": 0})])
        self.player.volume = 98
        self.assertEqual(self.do("volume", 5), [("mixer.set_volume", {"volume": 100})])
        self.assertEqual(self.do("nonsense"), [])

    def test_play_now_keeps_the_queue(self):
        self.start(TRACK)
        calls = self.do("play_now", ["x:1"])
        self.assertEqual(calls[-2:], [("tracklist.add", {"uris": ["x:1"], "at_position": 1}), ("playback.play", {"tlid": 9})])
        self.assertNotIn("tracklist.clear", [c[0] for c in calls])

    def test_song_the_server_cannot_load(self):
        told, self.server.answers["tracklist.add"] = [], []
        self.player.notify = told.append
        self.server.answers["tracklist.get_tl_tracks"] = [{"tlid": 1, "track": TRACK}]
        for command in ("play_now", "play_all", "enqueue"):
            names = [c[0] for c in self.do(command, ["x:1"])]
            self.assertEqual([n for n in names if n in ("playback.play", "tracklist.remove", "tracklist.clear")], [])
        self.assertEqual(told, ["Server tuto skladbu neumí načíst"] * 3)

    def test_play_all_replaces_the_queue(self):
        self.server.answers["tracklist.get_tl_tracks"] = [{"tlid": 1, "track": TRACK}, {"tlid": 2, "track": TRACK}]
        calls = self.do("play_all", ["x:1"])
        self.assertEqual(calls[-2:], [("tracklist.remove", {"criteria": {"tlid": [1, 2]}}), ("playback.play", {"tlid": 9})])

    def test_command_without_connection(self):
        told, self.player.server = [], None
        self.player.notify = told.append
        self.player.do("toggle")
        time.sleep(0.3)
        self.assertEqual(told, ["Mopidy není dostupné"])

    def test_playlist_is_expanded(self):
        self.server.answers["playlists.get_items"] = [{"uri": "x:1"}, {"uri": "x:2"}]
        self.assertEqual(self.do("enqueue", ["m3u:a", "x:3"])[-1][1]["uris"], ["x:1", "x:2", "x:3"])

    def test_album_starts_with_play_all(self):
        self.server.answers["library.lookup"] = {"jellyfin:album:1": [TRACK, dict(TRACK, uri="jellyfin:track:2")]}
        rows = self.player.rows({"type": "album", "uri": "jellyfin:album:1"})
        self.assertEqual((rows[0]["kind"], rows[0]["uris"], len(rows)), ("all", ["jellyfin:track:1", "jellyfin:track:2"], 3))


class HomeMenuTest(unittest.TestCase):
    MENU = "<shortcuts><shortcut><defaultID>weather</defaultID><label>8</label><action>x</action></shortcut></shortcuts>"

    def test_menu_there_and_back(self):
        text = home_menu._menu_text(home_menu._menu_text(self.MENU, "Melody"), "Melody")
        self.assertEqual([s.findtext("label") for s in ET.fromstring(text)], ["Melody", "8"])
        self.assertEqual(len(ET.fromstring(home_menu._menu_text(text, "", add=False))), 1)
        rows = json.loads(home_menu._properties_text("[]"))
        self.assertIn(["mainmenu", "melody", "widget", "MelodyWidget"], rows)
        self.assertEqual(json.loads(home_menu._properties_text(json.dumps(rows), add=False)), [])

    def test_skin_there_and_back(self):
        with tempfile.TemporaryDirectory() as folder:
            texts = {name: "<x>\n%s</x>\n" % "".join("\t%s\n" % after for n, after, _ in home_menu.LINES if n == name)
                     for name in ("Home.xml", "Includes.xml")}
            for name, text in texts.items():
                home_menu._write(os.path.join(folder, name), text)
            source = os.path.join(ROOT, "resources", "skins", "home", home_menu.INCLUDES)
            home_menu._patch_skin(folder, source)
            home_menu._patch_skin(folder, source)
            for name, _, line in home_menu.LINES:
                self.assertEqual(home_menu._read(os.path.join(folder, name)).count(line), 1)
            home_menu._patch_skin(folder, source, add=False)
            self.assertEqual({n: home_menu._read(os.path.join(folder, n)) for n in texts}, texts)
            self.assertFalse(os.path.exists(os.path.join(folder, home_menu.INCLUDES)))


if __name__ == "__main__":
    unittest.main()
