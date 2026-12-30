"""The state of the player, kept up to date by the events of the server, and what can be done with it. Does not need Kodi."""
import queue
import threading
import time

from . import connection, logic

CHECK_SECONDS = 10


class Player:
    """changed() is called from any thread whenever something on the screen may be different, notify(text) when the user has
    to know that a command did nothing."""

    def __init__(self, changed=lambda: None, log=lambda text: None, notify=lambda text: None):
        self.changed, self.log, self.notify = changed, log, notify
        self.base, self.server, self.config, self.epoch = "", None, {}, 0
        self.queue_version, self.commands, self.checked = 0, queue.Queue(), 0
        self._reset()
        threading.Thread(target=self._work, daemon=True).start()

    def _reset(self):
        self.state, self.current, self.stream_title, self.tracklist = "stopped", None, None, []
        self.volume, self.mute = None, False
        self.random = self.repeat = self.single = False
        self._at, self._since = 0, time.monotonic()

    # --- connection ---

    def connect(self, base):
        self.disconnect()
        self.base = base
        server = connection.Mopidy(base, self._event, self._closed)
        self.server = server
        try:
            self.config = connection.api(base, "config")
            try:
                self.epoch = connection.api(base, "art/overrides").get("epoch") or 0
            except Exception:
                self.epoch = 0
            self.sync()
        except Exception:
            self.disconnect()
            raise

    def disconnect(self):
        server, self.server = self.server, None
        if server:
            server.close()

    def stop(self):
        self.disconnect()
        self.commands.put(None)

    def _closed(self, server):
        if self.server is server:
            self.server = None
            self.changed()

    def call(self, method, **params):
        server = self.server
        if not server:
            raise ConnectionError("not connected")
        return server.call(method, **params)

    def sync(self):
        self.state = self.call("playback.get_state")
        self.volume, self.mute = self.call("mixer.get_volume"), bool(self.call("mixer.get_mute"))
        self._sync_queue()
        self._sync_options()
        self._sync_position()
        self.stream_title = None if self.length() else self.call("playback.get_stream_title")
        self.changed()

    def check(self):
        """Called regularly while connected: corrects the position and notices a dead connection."""
        now = time.monotonic()
        if self.server and now - self.checked > CHECK_SECONDS:
            self.checked = now
            try:
                self._set_position(self.call("playback.get_time_position", _timeout=6))
            except Exception as exc:
                self.log("check: %r" % exc)
                self.disconnect()
                self.changed()

    def _sync_queue(self):
        self.tracklist = self.call("tracklist.get_tl_tracks")
        self.current = self.call("playback.get_current_tl_track")
        self.queue_version += 1

    def _sync_options(self):
        self.random, self.repeat, self.single = (
            bool(self.call("tracklist.get_" + name)) for name in ("random", "repeat", "single"))

    def _sync_position(self):
        self._set_position(self.call("playback.get_time_position"))
        self.checked = time.monotonic()

    def _event(self, name, data):
        """Runs in the reading thread, so it must not wait for an answer: such work goes to the queue of commands."""
        if name == "track_playback_started":
            self.current, self.stream_title, self.state = data["tl_track"], None, "playing"
            self._set_position(0)
        elif name in ("track_playback_paused", "track_playback_resumed"):
            self.state = "paused" if name.endswith("paused") else "playing"
            self._set_position(data["time_position"])
        elif name == "playback_state_changed":
            self._set_position(0 if data["new_state"] == "stopped" else self.position())
            self.state = data["new_state"]
            if self.state == "stopped":
                self.commands.put((self._sync_queue, ()))  # the end of the queue: there is no current track
        elif name == "seeked":
            self._set_position(data["time_position"])
        elif name == "tracklist_changed":
            self.commands.put((self._sync_queue, ()))
            return
        elif name == "options_changed":
            self.commands.put((self._sync_options, ()))
            return
        elif name == "volume_changed":
            self.volume = data["volume"]
        elif name == "mute_changed":
            self.mute = data["mute"]
        elif name == "stream_title_changed":
            if not self.length():  # for files it may come late and belong to the previous track
                self.stream_title = data["title"]
        else:
            return
        self.changed()

    # --- position ---

    def length(self):
        return ((self.current or {}).get("track") or {}).get("length")

    def _set_position(self, ms):
        self._at, self._since = ms or 0, time.monotonic()

    def position(self):
        now = self._at + ((time.monotonic() - self._since) * 1000 if self.state == "playing" else 0)
        return min(now, self.length() or now)

    # --- commands ---

    def _work(self):
        while True:
            job = self.commands.get()
            if job is None:
                return
            name = getattr(job[0], "__name__", "command")
            asked = name.startswith("do_")  # by the user, not by an event
            if not self.server:
                if asked:
                    self.notify("Mopidy není dostupné")
                continue
            try:
                job[0](*job[1])
            except Exception as exc:
                self.log("%s: %r" % (name, exc))
                if asked:
                    self.notify("Nepodařilo se, zkuste to znovu")
            self.changed()

    def do(self, name, value=None):
        """Does it in the background, so the screen never waits for the server."""
        action = getattr(self, "do_" + name, None)
        if action:
            self.commands.put((action, () if value is None else (value,)))

    def do_toggle(self):
        self.call({"playing": "playback.pause", "paused": "playback.resume"}.get(self.state, "playback.play"))

    def do_play(self, tlid=None):
        if tlid is not None:
            self.call("playback.play", tlid=tlid)
        elif self.state != "playing":
            self.do_toggle()

    def do_pause(self):
        self.call("playback.pause")

    def do_stop(self):
        self.call("playback.stop")

    def do_next(self):
        self.call("playback.next")

    def do_previous(self):
        if self.position() > 4000:  # like most players: first back to the start of the track
            self.call("playback.seek", time_position=0)
        else:
            self.call("playback.previous")

    def do_seek(self, seconds):
        length = self.length()
        if length and self.state != "stopped":
            target = int(max(0, min(self.position() + seconds * 1000, length - 1000)))
            self._set_position(target)  # the next press counts from here
            self.call("playback.seek", time_position=target)

    def do_volume(self, step):
        if self.volume is not None:
            self.volume = max(0, min(100, self.volume + step))
            self.call("mixer.set_volume", volume=self.volume)
            if self.mute and step > 0:
                self.call("mixer.set_mute", mute=False)

    def do_mute(self):
        self.call("mixer.set_mute", mute=not self.mute)

    def do_shuffle(self):
        self.call("tracklist.set_random", value=not self.random)

    def do_repeat(self):
        """off -> all -> one -> off"""
        repeat, single = (True, False) if not self.repeat else (True, True) if not self.single else (False, False)
        self.call("tracklist.set_repeat", value=repeat)
        self.call("tracklist.set_single", value=single)

    def do_remove(self, tlid):
        self.call("tracklist.remove", criteria={"tlid": [tlid]})

    def do_clear(self):
        self.call("tracklist.clear")

    def _expand(self, uris):
        """Playlists of a playlist backend have to be replaced by their tracks."""
        out, schemes = [], None
        for uri in uris:
            if uri.startswith("m3u:") or ":playlist:" in uri:
                schemes = self.call("playlists.get_uri_schemes") if schemes is None else schemes
                if logic.scheme(uri) in schemes:
                    out += [r["uri"] for r in self.call("playlists.get_items", uri=uri) or []]
                    continue
            out.append(uri)
        return out

    def do_play_now(self, uris):
        """After the current track, and play it: the queue stays."""
        added = self.do_play_next(uris)
        if added:
            self.call("playback.play", tlid=added[0]["tlid"])

    def do_play_next(self, uris):
        tlid = (self.current or {}).get("tlid")
        index = self.call("tracklist.index", tlid=tlid) if tlid is not None else None
        return self._add(self._expand(uris), None if index is None else index + 1)

    def _add(self, uris, position=None):
        """Mopidy leaves out what it cannot load without any error, for example a video that is not available."""
        added = self.call("tracklist.add", uris=uris, at_position=position) if uris else []
        if not added:
            self.log("cannot be loaded: %s" % ", ".join(uris[:3]))
            self.notify("Server tuto skladbu neumí načíst" if len(uris) == 1 else "Server tyto skladby neumí načíst")
        return added

    def do_enqueue(self, uris):
        self._add(self._expand(uris))

    def do_play_all(self, uris):
        """Replaces the queue, but only when there is something to replace it with."""
        old = [t["tlid"] for t in self.call("tracklist.get_tl_tracks")]
        added = self._add(self._expand(uris))
        if added:
            if old:
                self.call("tracklist.remove", criteria={"tlid": old})
            self.call("playback.play", tlid=added[0]["tlid"])

    # --- library (called from the threads of the window) ---

    def browse(self, uri=None):
        return self.call("library.browse", uri=uri) or []

    def lookup(self, uri):
        return self.call("library.lookup", uris=[uri]).get(uri) or []

    def root_rows(self):
        rows = [{"key": kind, "label": text, "label2": "", "right": "", "art": "", "icon": icon, "kind": "open",
                 "type": "merged", "uri": kind, "uris": self.config.get(kind + "_uris")}
                for kind, text, icon in (("album", "Alba", "album"), ("artist", "Interpreti", "artist"))
                if self.config.get(kind + "_uris")]
        lists = self.call("playlists.as_list") or []
        if lists:
            rows.append({"key": "playlists", "label": "Playlisty", "label2": "", "right": "", "art": "", "icon": "playlist",
                         "kind": "open", "type": "playlists", "uri": "playlists"})
        return rows + [ref_row for ref_row in (logic.ref_row(r, self.base, art=False) for r in self.browse())]

    def rows(self, row=None):
        """What is inside the row; None = the top of the library."""
        if row is None:
            return self.root_rows()
        kind, uri = row["type"], row["uri"]
        if kind == "merged":
            refs, failed = [], None
            for one in row["uris"]:
                try:
                    refs += self.browse(one)
                except Exception as exc:  # the other sources may work
                    failed = exc
            if failed and not refs:
                raise failed
            return [logic.ref_row(r, self.base, self.epoch, logic.source_name(r["uri"]))
                    for r in sorted(refs, key=lambda r: (r.get("name") or "").lower())]
        if kind == "playlists":
            refs = self.call("playlists.as_list") or []
            return [logic.ref_row(r, self.base, self.epoch, logic.source_name(r["uri"])) for r in refs]
        tracks = []
        if kind == "playlist":
            tracks = (self.call("playlists.lookup", uri=uri) or {}).get("tracks") or self.lookup(uri)
        elif kind == "album":
            tracks = self.lookup(uri)
        if tracks:
            rows = [logic.track_row(t, self.base, self.epoch) for t in tracks]
        else:
            rows = [logic.ref_row(r, self.base, self.epoch) for r in self.browse(uri)]
            if not rows and kind == "artist":
                rows = [logic.track_row(t, self.base, self.epoch) for t in self.lookup(uri)]
        uris = [r["uri"] for r in rows if r["kind"] == "track"]
        if len(uris) > 1 and logic.scheme(uri) != "radiobrowser":
            rows.insert(0, logic.play_all_row(uris))
        return rows

    def search(self, text, source):
        found = self.call("library.search", query={"any": [text]}, uris=[source + ":"])
        return logic.search_rows(found, source, logic.search_limits(self.config, source), self.base, self.epoch)

    # --- rooms ---

    def snapcast(self, method, **params):
        return connection.snapcast(self.base, method, **params)

    def properties(self):
        """Everything the skin shows, as texts."""
        track = (self.current or {}).get("track") or {}
        length, position = self.length(), self.position()
        live = bool(track) and not length
        out = {
            "online": "1" if self.server else "",
            "state": self.state,
            "track": "1" if track else "",
            "title": (self.stream_title or logic.title(track)) if track else "",
            "artist": (track.get("name") or "") if self.stream_title else logic.artist(track),
            "album": logic.join((track.get("album") or {}).get("name"), logic.year(track.get("date"))),
            "source": logic.source_name(track.get("uri")) if track else "",
            "art": logic.track_art(self.base, track, 1024, self.epoch) if track else "",
            "position": logic.duration(position) if track else "",
            "length": "živě" if live else logic.duration(length),
            "percent": str(int(round(position * 100.0 / length))) if length else "0",
            "volume": "–" if self.volume is None else str(self.volume),
            "mute": "1" if self.mute else "",
            "random": "1" if self.random else "",
            "repeat": ("one" if self.single else "all") if self.repeat else "",
            "count": logic.plural(len(self.tracklist), "skladba", "skladby", "skladeb") if self.tracklist else "",
        }
        after = logic.upcoming(self.tracklist, self.current)
        for i in range(logic.NEXT_ROWS):
            item = after[i]["track"] if i < len(after) else None
            out["n%dt" % i] = logic.title(item) if item else ""
            out["n%da" % i] = logic.artist(item) if item else ""
            out["n%dl" % i] = logic.duration(item.get("length")) if item else ""
            out["n%di" % i] = logic.track_art(self.base, item, 256, self.epoch) if item else ""
        more = len(after) - logic.NEXT_ROWS
        out["more"] = "a dalších %d" % more if more > 0 else ""
        return out
