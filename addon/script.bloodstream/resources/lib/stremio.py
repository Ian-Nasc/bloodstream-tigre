"""Asks add-ons that speak Stremio's protocol, and keeps their answers for a while."""
import gzip
import hashlib
import json
import os
import re
import threading
import time
import urllib.parse
import urllib.request

from release import Source

CINEMETA = "https://v3-cinemeta.strem.io"
PUBLIC_DOMAIN = "https://caching.stremio.net/publicdomainmovies.now.sh"
SUBTITLES = "https://opensubtitles-v3.strem.io"
MOST = 12 * 1024 * 1024
HOUR = 3600


class Trouble(Exception):
    """An add-on could not be reached, or said something that makes no sense."""


class _OnlyHttps(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not newurl.startswith("https://"):
            raise Trouble("sent to an address without encryption")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_opener = urllib.request.build_opener(_OnlyHttps)


def fetch(url, timeout=15):
    if not url.startswith("https://"):
        raise Trouble("an address without encryption")
    # It never says who asks.
    ask = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept-Encoding": "gzip"})
    try:
        with _opener.open(ask, timeout=timeout) as answer:
            body = answer.read(MOST + 1)
            if answer.headers.get("Content-Encoding") == "gzip" and len(body) <= MOST:
                import io
                body = gzip.GzipFile(fileobj=io.BytesIO(body)).read(MOST + 1)
    except (OSError, ValueError, EOFError) as why:
        raise Trouble(str(why)) from why
    if len(body) > MOST:
        raise Trouble("an answer that is far too long")
    return body


def base_of(typed):
    """The place of an add-on from what somebody pasted, or nothing."""
    t = typed.strip()
    if t.startswith("stremio://"):
        t = "https://" + t[10:]
    t = re.sub(r"/manifest\.json$", "", t).rstrip("/")
    return t if re.fullmatch(r"https://[^\s/]+\.[^\s]+", t) else None


class Addons:
    def __init__(self, folder, extra=()):
        self.folder = folder
        self.streams = [b for b in extra if b] + [PUBLIC_DOMAIN]
        os.makedirs(folder, exist_ok=True)

    def ask(self, base, path, keep=6 * HOUR):
        """An answer that is too old is still better than none, when the line is down."""
        url = "%s/%s.json" % (base, path)
        at = os.path.join(self.folder, hashlib.sha256(url.encode()).hexdigest()[:32])
        try:
            if time.time() - os.path.getmtime(at) < keep:
                with open(at, encoding="utf-8") as f:
                    return json.load(f)
        except (OSError, ValueError):
            pass
        try:
            said = json.loads(fetch(url))
            if not isinstance(said, dict):
                raise ValueError("no object")
        except (Trouble, ValueError) as why:
            try:
                with open(at, encoding="utf-8") as f:
                    return json.load(f)
            except (OSError, ValueError):
                raise Trouble(str(why)) from why
        part = "%s.%d" % (at, threading.get_ident())
        try:
            os.makedirs(self.folder, exist_ok=True)
            with open(part, "w", encoding="utf-8") as f:
                json.dump(said, f)
            os.replace(part, at)
        except OSError:
            # A full card keeps nothing, and that is no reason to show nothing.
            pass
        return said

    def tidy(self, older=14 * 24 * HOUR):
        for name in os.listdir(self.folder):
            at = os.path.join(self.folder, name)
            if time.time() - os.path.getmtime(at) > older:
                os.remove(at)

    def catalog(self, kind, name="top", base=CINEMETA, **extra):
        path = "catalog/%s/%s" % (kind, name)
        if extra:
            path += "/" + "&".join("%s=%s" % (k, urllib.parse.quote(str(v), safe="")) for k, v in extra.items())
        return [clean(m) for m in self.ask(base, path).get("metas") or [] if isinstance(m, dict) and is_title(m.get("id")) and m.get("name")]

    def search(self, words):
        found = []
        for kind in ("movie", "series"):
            try:
                found.append(self.catalog(kind, search=words))
            except Trouble:
                found.append(None)
        if found == [None, None]:
            raise Trouble("no search")
        return (found[0] or []), (found[1] or [])

    def about(self, kind, id):
        meta = self.ask(CINEMETA, "meta/%s/%s" % (kind, id)).get("meta")
        if not isinstance(meta, dict) or not meta.get("name"):
            raise Trouble("nothing known")
        return clean(meta)

    def sources(self, kind, id):
        """Everything that every add-on knows, asked at once. `Trouble` only when none of them answered."""
        found, up = [], []

        def one(base):
            try:
                said = self.ask(base, "stream/%s/%s" % (kind, urllib.parse.quote(id, safe=":")), keep=HOUR / 2)
            except Trouble:
                return
            up.append(base)
            for s in said.get("streams") or []:
                try:
                    found.append(Source(s, base))
                except (ValueError, AttributeError, TypeError):
                    pass

        threads = [threading.Thread(target=one, args=(b,), daemon=True) for b in self.streams]
        for t in threads:
            t.start()
        for t in threads:
            t.join(20)
        if not up:
            raise Trouble("no add-on answered")
        return list(found)

    def subtitles(self, kind, id, tongues=("pob", "por"), most=3):
        """Addresses of subtitles, the best of each language first."""
        said = self.ask(SUBTITLES, "subtitles/%s/%s" % (kind, urllib.parse.quote(id, safe=":"))).get("subtitles") or []
        good = [s for s in said if isinstance(s, dict) and str(s.get("url") or "").startswith("https://")]
        out = []
        for tongue in tongues:
            out += [(tongue, s["url"]) for s in good if s.get("lang") == tongue][:most]
        return out


def clean(meta):
    """What an add-on says of a title, made fit for the screen. Kodi opens whatever stands where a picture should be, also files of
    the box and addresses in the home network, so only https gets there. And it reads square brackets as orders."""
    out = dict(meta, name=str(meta["name"]).replace("[", "(").replace("]", ")")[:200])
    for picture in ("poster", "background", "logo"):
        if not str(meta.get(picture) or "").startswith("https://"):
            out[picture] = ""
    return out


def is_title(id):
    return isinstance(id, str) and re.fullmatch(r"tt\d{5,10}", id) is not None
