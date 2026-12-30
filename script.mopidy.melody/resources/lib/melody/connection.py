"""Mopidy over its WebSocket (JSON-RPC and events), Melody's own API over HTTP. Does not need Kodi."""
import itertools
import json
import socket
import threading
import urllib.request

import websocket

from . import logic

TIMEOUT = 30


class Mopidy:
    """One connection. on_event(name, data) and on_close() are called from the reading thread."""

    def __init__(self, base, on_event, on_close):
        self.base, self.on_event, self.on_close = base, on_event, on_close
        self.pending, self.ids, self.lock, self.closed = {}, itertools.count(1), threading.Lock(), False
        self.ws = websocket.create_connection(logic.ws_url(base), timeout=5)
        self.ws.settimeout(None)
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        try:
            while not self.closed:
                text = self.ws.recv()
                if not text:
                    break
                data = json.loads(text)
                if "event" in data:
                    self.on_event(data["event"], data)
                    continue
                with self.lock:
                    slot = self.pending.pop(data.get("id"), None)
                if slot:
                    slot["answer"] = data
                    slot["done"].set()
        except Exception:  # closed by us, by the server or a broken network: all the same here
            pass
        self.close()
        self.on_close(self)

    def close(self):
        self.closed = True
        try:
            self.ws.sock.shutdown(socket.SHUT_RDWR)  # on Linux only this wakes the reading thread
        except Exception:
            pass
        try:
            self.ws.shutdown()
        except Exception:
            pass
        with self.lock:
            slots, self.pending = list(self.pending.values()), {}
        for slot in slots:
            slot["done"].set()

    def call(self, method, _timeout=TIMEOUT, **params):
        slot, number = {"done": threading.Event(), "answer": None}, next(self.ids)
        with self.lock:
            if self.closed:
                raise ConnectionError("not connected")
            self.pending[number] = slot
        self.ws.send(json.dumps({"jsonrpc": "2.0", "id": number, "method": "core." + method, "params": params}))
        if not slot["done"].wait(_timeout):
            with self.lock:
                self.pending.pop(number, None)
            raise TimeoutError(method)
        answer = slot["answer"]
        if answer is None:
            raise ConnectionError("connection lost")
        if "error" in answer:
            error = answer["error"]
            raise RuntimeError((error.get("data") or {}).get("message") or error.get("message"))
        return answer.get("result")


def api(base, path, body=None, timeout=8):
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(base + "/melody/api/" + path, data, {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def snapcast(base, method, **params):
    answer = api(base, "snapcast", {"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
    if "error" in answer:
        raise RuntimeError(answer["error"].get("message"))
    return answer["result"]
