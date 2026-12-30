"""Everything that needs neither Kodi nor the network: texts, cover addresses, the rows of the lists."""
import re
from urllib.parse import urlencode

SOURCES = {"local": "Místní soubory", "file": "Soubory", "jellyfin": "Jellyfin", "youtube": "YouTube", "yt": "YouTube",
           "ytmusic": "YouTube Music", "invidious": "Invidious", "radiobrowser": "Rádio", "spotify": "Spotify",
           "m3u": "Playlisty", "tunein": "TuneIn", "soundcloud": "SoundCloud", "podcast": "Podcasty"}
SEARCH_ORDER = ("jellyfin", "local", "invidious", "youtube", "radiobrowser")
VIDEO_SITES = ("invidious", "youtube")
ICONS = {"track": "note", "album": "album", "artist": "artist", "playlist": "playlist", "directory": "folder"}
NEXT_ROWS = 3  # the skin darkens the bottom of the screen


def base_url(text):
    """'host:6680' or the address of the web page -> 'http://host:6680'; '' = not set."""
    text = (text or "").strip().rstrip("/")
    if not text:
        return ""
    if "://" not in text:
        text = "http://" + text
    return re.sub(r"/(melody|mopidy)(/.*)?$", "", text)


def ws_url(base):
    return re.sub(r"^http", "ws", base) + "/mopidy/ws"


def scheme(uri):
    return (uri or "").split(":")[0]


def source_name(uri):
    name = scheme(uri)
    return SOURCES.get(name) or name.capitalize()


def duration(ms):
    if ms is None:
        return ""
    s = int(ms // 1000)
    h, m, s = s // 3600, s % 3600 // 60, s % 60
    return "%d:%02d:%02d" % (h, m, s) if h else "%d:%02d" % (m, s)


def names(artists):
    return ", ".join(a["name"] for a in artists or [] if a.get("name"))


def year(date):
    text = str(date or "")[:4]
    return "" if text == "0001" else text


def _split(name):
    """Untagged files are called 'ARTIST - Title.mp3'."""
    clean = re.sub(r"\.(mp3|flac|ogg|opus|m4a|aac|wav|wma)$", "", name or "", flags=re.I)
    m = re.match(r"(.+?)\s+[-–]\s+(.+)$", clean)
    return (m.group(1).strip(), m.group(2).strip()) if m else ("", clean)


def title(track):
    if track.get("artists") or not track.get("name"):
        return track.get("name") or track.get("uri") or ""
    return _split(track["name"])[1]


def artist(track):
    return names(track["artists"]) if track.get("artists") else _split(track.get("name"))[0]


def join(*parts):
    return " · ".join(p for p in parts if p)


def plural(n, one, few, many):
    return "%d %s" % (n, one if n == 1 else few if 2 <= n <= 4 else many)


def art_url(base, uri, size, epoch=0, **hints):
    """The server finds and caches the cover; epoch changes when a cover is replaced by hand."""
    if not (base and uri):
        return ""
    query = [("uri", uri), ("size", size)] + [(k, hints[k]) for k in ("kind", "artist", "album", "title") if hints.get(k)]
    return base + "/melody/api/art?" + urlencode(query + ([("v", epoch)] if epoch else []))


def track_art(base, track, size, epoch=0):
    album = track.get("album") or {}
    who = (album.get("artists") or track.get("artists") or [{}])[0].get("name")
    hints = {"artist": who, "album": album.get("name"), "title": track.get("name")}
    if album.get("uri"):
        return art_url(base, album["uri"], size, epoch, kind="album", **hints)
    return art_url(base, track.get("uri"), size, epoch, kind="track", **hints)


def upcoming(tracklist, current):
    """The part of the queue after the current track, or the whole queue."""
    tlid = (current or {}).get("tlid")
    index = next((i for i, t in enumerate(tracklist) if t["tlid"] == tlid), -1)
    return tracklist[index + 1:]


# --- rows of the list in the window ---
# {"key", "label", "label2", "right", "art", "icon", "kind"} + what the kind needs

def track_row(track, base, epoch=0, where=False, **more):
    album = track.get("album") or {}
    return dict({"key": track["uri"], "label": title(track), "kind": "track", "uri": track["uri"], "icon": "note",
                 "label2": join(artist(track), album.get("name"), source_name(track["uri"]) if where else ""),
                 "right": duration(track.get("length")), "art": track_art(base, track, 256, epoch)}, **more)


def queue_rows(tracklist, base, epoch=0):
    return [track_row(t["track"], base, epoch, key=t["tlid"], tlid=t["tlid"], kind="queue") for t in tracklist]


def ref_row(ref, base, epoch=0, label2="", art=None):
    """A row for a reference from core.library.browse. Folders of the backends have no picture."""
    kind = ref.get("type") or "directory"
    if art is None:
        art = kind != "directory" or re.search(r"[?&](album)?artist=", ref["uri"])
    hint = kind if kind in ("album", "artist", "track") else "artist" if art else None
    return {"key": ref["uri"], "label": ref.get("name") or ref["uri"], "label2": label2, "right": "", "uri": ref["uri"],
            "kind": "track" if kind == "track" else "open", "type": kind, "icon": ICONS.get(kind, "folder"),
            "art": art_url(base, ref["uri"], 256, epoch, kind=hint, title=ref.get("name")) if art else ""}


def play_all_row(uris):
    return {"key": "all", "label": "Přehrát vše", "label2": plural(len(uris), "skladba", "skladby", "skladeb"),
            "right": "", "art": "", "icon": "play", "kind": "all", "uris": uris}


def search_rows(results, source, limits, base, epoch=0):
    """Rows of one source: songs first for the video sites, else artists, albums, songs."""
    found = {"artists": [], "albums": [], "tracks": []}
    for result in results or []:
        for kind in found:
            found[kind] += result.get(kind) or []
    rows = {"tracks": [track_row(t, base, epoch, where=True) for t in found["tracks"][:limits["tracks"]] if t.get("uri")]}
    for kind, one, text in (("artists", "artist", "Interpret"), ("albums", "album", "Album")):
        rows[kind] = [
            ref_row({"type": one, "uri": x["uri"], "name": x.get("name")}, base, epoch,
                    join(text, names(x.get("artists")), year(x.get("date")), source_name(x["uri"])))
            for x in found[kind][:limits[kind]] if x.get("uri")]
    order = ("tracks", "albums", "artists") if source in VIDEO_SITES else ("artists", "albums", "tracks")
    return [row for kind in order for row in rows[kind]]


def search_sources(config):
    known = list(config.get("search_limits_by_source") or {})
    return [s for s in SEARCH_ORDER if s in known] + sorted(s for s in known if s not in SEARCH_ORDER)


def search_limits(config, source):
    limits = {"artists": 5, "albums": 5, "tracks": 10}
    limits.update(config.get("search_limits") or {})
    limits.update((config.get("search_limits_by_source") or {}).get(source) or {})
    return limits


def room_rows(status):
    """Connected Snapcast clients of all groups."""
    rows = []
    for group in status["server"]["groups"]:
        for client in group["clients"]:
            if not client.get("connected"):
                continue
            volume = client["config"]["volume"]
            muted = volume["muted"] or group.get("muted")
            rows.append({"key": client["id"], "label": client["config"].get("name") or client["host"]["name"] or client["id"],
                         "label2": "Zdroj: " + group["stream_id"], "right": "ztlumeno" if muted else "%d %%" % volume["percent"],
                         "art": "", "icon": "volumeOff" if muted else "speaker", "kind": "room", "id": client["id"],
                         "group": group["id"], "group_muted": bool(group.get("muted")), "muted": bool(muted),
                         "percent": volume["percent"], "stream": group["stream_id"]})
    return sorted(rows, key=lambda r: r["label"].lower())


def streams(status):
    return [s["id"] for s in status["server"]["streams"]]
