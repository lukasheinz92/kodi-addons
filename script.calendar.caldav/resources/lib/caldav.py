"""Minimal read-only CalDAV client (PROPFIND + REPORT, never writes). No Kodi imports."""
import base64
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

TIMEOUT = 20
D, C, I = "{DAV:}", "{urn:ietf:params:xml:ns:caldav}", "{http://apple.com/ns/ical/}"

PROPS = """<?xml version="1.0" encoding="utf-8"?>
<d:propfind xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:caldav" xmlns:i="http://apple.com/ns/ical/"><d:prop>
<d:resourcetype/><d:displayname/><i:calendar-color/><c:supported-calendar-component-set/>
<d:current-user-principal/><c:calendar-home-set/></d:prop></d:propfind>"""

QUERY = """<?xml version="1.0" encoding="utf-8"?>
<c:calendar-query xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:caldav"><d:prop><c:calendar-data/></d:prop>
<c:filter><c:comp-filter name="VCALENDAR"><c:comp-filter name="VEVENT">
<c:time-range start="%s" end="%s"/></c:comp-filter></c:comp-filter></c:filter></c:calendar-query>"""


def server_url(raw):
    url = (raw or "").strip()
    if url and "://" not in url:
        url = "https://" + url
    return url if not url or url.endswith("/") else url + "/"


class Client:
    def __init__(self, url, user, password):
        self.url = server_url(url)
        token = base64.b64encode(("%s:%s" % (user, password)).encode("utf-8")).decode("ascii")
        self.headers = {"Authorization": "Basic " + token, "Content-Type": "application/xml; charset=utf-8"}

    def _request(self, method, url, body, depth):
        # urllib does not follow redirects of PROPFIND/REPORT, so the password never goes to another host
        req = urllib.request.Request(url, body.encode("utf-8"), dict(self.headers, Depth=depth), method=method)
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            return ET.fromstring(resp.read())

    def _resolve(self, href):
        """Only the path of an href is used: requests stay on the configured server."""
        return urllib.parse.urljoin(self.url, urllib.parse.urlsplit(href.strip()).path)

    def calendars(self):
        """Calendars at the configured address; from a bare server address follow the user's home."""
        url, seen = self.url, set()
        while url and url not in seen:
            seen.add(url)
            root = self._request("PROPFIND", url, PROPS, "1")
            found = self._collections(root)
            if found:
                return found
            url = next((self._resolve(el.text) for prop in (C + "calendar-home-set", D + "current-user-principal")
                        for el in root.iterfind(".//%s/%shref" % (prop, D))
                        if el.text and self._resolve(el.text) not in seen), None)
        return []

    def _collections(self, root):
        found = []
        for resp in root.iter(D + "response"):
            if resp.find(".//%sresourcetype/%scalendar" % (D, C)) is None:
                continue
            comps = [c.get("name") for c in resp.iter(C + "comp")]
            if comps and "VEVENT" not in comps:
                continue
            href = self._resolve(resp.findtext(D + "href"))
            name = (resp.findtext(".//%sdisplayname" % D) or "").strip()
            found.append({"href": href, "color": resp.findtext(".//%scalendar-color" % I) or "",
                          "name": name or urllib.parse.unquote(href.rstrip("/").rsplit("/", 1)[-1])})
        return found

    def events(self, href, start, end):
        """iCalendar texts of all events that touch start..end (dates)."""
        root = self._request("REPORT", href, QUERY % tuple(d.strftime("%Y%m%dT000000Z") for d in (start, end)), "1")
        return [el.text for el in root.iter(C + "calendar-data") if el.text]
