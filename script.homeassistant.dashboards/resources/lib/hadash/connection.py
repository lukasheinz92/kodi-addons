"""Reads everything the page needs from Home Assistant (WebSocket API) and sky-seer. One short connection per refresh."""
import json
import time
import urllib.parse
import urllib.request

import websocket

from . import logic

TIMEOUT = 10


def ws_url(url):
    url = (url or "").strip().rstrip("/")
    if not url:
        return ""
    if "://" not in url:
        url = "http://" + url
    return "ws" + url[4:] + "/api/websocket" if url.startswith("http") else ""


def paths(setting):
    """The setting is a list of dashboard addresses separated by commas."""
    return [p.strip() for p in (setting or "").split(",") if p.strip()]


def read_states(event):
    """The first message of subscribe_entities: all entities."""
    return {entity: {"s": s.get("s"), "a": s.get("a") or {}, "lc": s.get("lc") or s.get("lu") or time.time()}
            for entity, s in (event.get("a") or {}).items()}


class Session:
    """with Session(url, token) as s: s.ask([command, …]). Raises PermissionError for a wrong token."""

    def __init__(self, url, token):
        self.ws, self.next_id = websocket.create_connection(ws_url(url), timeout=TIMEOUT), 1
        try:
            self.ws.recv()  # auth_required
            self.ws.send(json.dumps({"type": "auth", "access_token": token}))
            if json.loads(self.ws.recv()).get("type") != "auth_ok":
                raise PermissionError("wrong token")
        except Exception:
            self.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def close(self):
        try:
            self.ws.close(timeout=1)
        except Exception:
            pass

    def ask(self, commands):
        """Sends all commands at once, returns their results; an error is an Exception in the list. The result of
        a subscription is its first event."""
        waiting, out = {}, [None] * len(commands)
        for i, command in enumerate(commands):
            waiting[self.next_id] = i
            self.ws.send(json.dumps(dict(command, id=self.next_id)))
            self.next_id += 1
        end = time.time() + 2 * TIMEOUT
        while waiting:
            if time.time() > end:
                raise TimeoutError("no answer")
            text = self.ws.recv()
            if not text:
                raise ConnectionError("closed by the server")
            message = json.loads(text)
            for m in message if isinstance(message, list) else [message]:
                i = waiting.get(m.get("id"))
                if i is None:
                    continue
                if m["type"] == "event":
                    out[i] = m["event"]
                elif not m.get("success"):
                    out[i] = RuntimeError((m.get("error") or {}).get("message") or "error")
                elif commands[i]["type"].startswith("subscribe"):
                    continue
                else:
                    out[i] = m.get("result")
                del waiting[m["id"]]
        return out


def list_dashboards(url, token):
    """[(url_path, title)]"""
    with Session(url, token) as s:
        rows = s.ask([{"type": "lovelace/dashboards/list"}])[0]
    if isinstance(rows, Exception):
        raise rows
    return [(r["url_path"], r["title"]) for r in rows if r.get("mode") == "storage" and r["url_path"] != "map"]


def forecast(server, location):
    if not (server or "").startswith("http"):
        raise ValueError("unknown address of sky-seer")
    query = urllib.parse.urlencode({"location": location, "units": "metric", "lang": "cs"})
    with urllib.request.urlopen("%s/api/forecast?%s" % (server.rstrip("/"), query), timeout=TIMEOUT) as resp:
        return json.loads(resp.read().decode("utf-8"))


def load(url, token, dashboards, data, make_page, log):
    """Fills the data and returns make_page(configs of the dashboards)."""
    registries = ("config/area_registry/list", "config/device_registry/list", "config/entity_registry/list_for_display")
    with Session(url, token) as s:
        found = s.ask([{"type": "get_config"}, {"type": "lovelace/resources"}, {"type": "subscribe_entities"}]
                      + [{"type": t} for t in registries]
                      + [{"type": "lovelace/config", "url_path": p} for p in dashboards])
        for i, result in enumerate(found):
            if isinstance(result, Exception):
                log("answer %d: %s" % (i, result))
        ok = lambda i, default: default if isinstance(found[i], Exception) else found[i]
        configs = [c for c in found[6:] if not isinstance(c, Exception)]
        if not configs:
            raise found[6]
        data.now = time.time()
        try:
            from zoneinfo import ZoneInfo
            data.zone = ZoneInfo(ok(0, {})["time_zone"])
        except Exception:  # no time zone database → the zone of this device
            data.zone = None
        data.states = read_states(ok(2, {}))
        data.areas = {r["area_id"]: r for r in ok(3, [])}
        data.devices = {r["id"]: r for r in ok(4, [])}
        data.entities = {r["ei"]: r for r in ok(5, {}).get("entities", [])}
        page = make_page(configs)
        entities = sorted(set().union(*[c.history() for c in page.cards])) if page.cards else []
        if entities:
            start = logic.local(data.now - 90000, logic.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S+00:00")
            history = s.ask([{"type": "history/history_during_period", "start_time": start, "entity_ids": entities,
                              "minimal_response": True, "no_attributes": True}])[0]
            if isinstance(history, Exception):
                log("history: %s" % history)
            else:
                data.history = {e: logic.history_points(history.get(e)) for e in entities}
    # The sky-seer card is loaded from the server that has the forecast.
    server = next((r["url"].split("/widgets.js")[0] for r in ok(1, []) if "/widgets.js" in r.get("url", "")), None)
    for where in {c.location() for c in page.cards if hasattr(c, "location")}:
        try:
            data.forecast[where] = forecast(where[1] or server, where[0])
        except Exception as exc:
            log("sky-seer: %r" % exc)
    return page
