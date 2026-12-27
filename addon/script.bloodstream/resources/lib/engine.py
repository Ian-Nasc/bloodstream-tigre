"""The torrent engine: BloodTorrent, the one inside Bloodstream. It is a program of its own, and only this box can talk to it."""
import json
import os
import re
import shutil
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request

PORT = 47878
VIDEO = (".mkv", ".mp4", ".m4v", ".webm", ".mov", ".avi", ".ts", ".m2ts", ".mpg", ".mpeg", ".wmv")


class Away(Exception):
    """It does not run, or it said no."""


def config(films, upload_kb):
    lines = [
        "download_dir = %s" % json.dumps(films),
        'api_bind = "127.0.0.1:%d"' % PORT,
        "stream_readahead_mib = 48",
        # No door is opened in the router, and nobody at home is told what is watched.
        "enable_upnp = false",
        "enable_lsd = false",
        "max_peers_per_torrent = 50",
        "max_peers_total = 80",
    ]
    if upload_kb:
        lines.append("upload_limit_bps = %d" % (upload_kb * 1000))
    return "\n".join(lines) + "\n"


class Daemon:
    """The one who starts it and ends it."""

    def __init__(self, program, home):
        self.program, self.home, self.child = program, home, None

    def start(self, films, upload_kb):
        os.makedirs(self.home, exist_ok=True)
        os.makedirs(films, exist_ok=True)
        # An add-on comes as a zip, which forgets what may be run, and its folder is replaced by each update.
        mine = os.path.join(self.home, "bt")
        shutil.copyfile(self.program, mine + ".new")
        os.chmod(mine + ".new", 0o755)
        os.replace(mine + ".new", mine)
        at = os.path.join(self.home, "config.toml")
        with open(at, "w", encoding="utf-8") as f:
            f.write(config(films, upload_kb))
        with open(os.path.join(self.home, "engine.log"), "wb") as log:
            self.child = subprocess.Popen([mine, "--config", at, "daemon", "--foreground", "--http"], cwd=self.home, stdin=subprocess.DEVNULL,
                                          stdout=log, stderr=log, env={"HOME": self.home, "PATH": "/usr/bin:/bin", "TMPDIR": "/tmp"})

    def runs(self):
        return self.child is not None and self.child.poll() is None

    def stop(self):
        if not self.runs():
            return
        self.child.terminate()
        try:
            self.child.wait(5)
        except subprocess.TimeoutExpired:
            self.child.kill()
            self.child.wait(5)


class Engine:
    def __init__(self, port=PORT):
        self.base = "http://127.0.0.1:%d/api/v1" % port
        # A proxy that somebody set for the network has nothing to do with this box.
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def ask(self, method, path, body=None, timeout=20):
        data = None if body is None else json.dumps(body).encode()
        ask = urllib.request.Request(self.base + path, data=data, method=method, headers={"Content-Type": "application/json"})
        try:
            with self.opener.open(ask, timeout=timeout) as answer:
                text = answer.read()
            return json.loads(text) if text.strip() else {}
        except (OSError, ValueError) as why:
            raise Away(str(why)) from why

    def is_up(self):
        try:
            return self.ask("GET", "/health", timeout=2).get("status") == "ok"
        except Away:
            return False

    def wait_up(self, seconds=15):
        end = time.time() + seconds
        while time.time() < end:
            if self.is_up():
                return True
            time.sleep(0.25)
        return False

    def add(self, source, wait_ms=1000):
        magnet = "magnet:?xt=urn:btih:%s" % source.hash + "".join("&tr=" + urllib.parse.quote(t, safe="") for t in source.trackers)
        t = self.ask("POST", "/torrents", {"source": magnet, "stream_mode": True, "wait_ms": wait_ms}, timeout=wait_ms / 1000 + 10)
        if t.get("paused"):
            self.resume(source.hash)
        return t

    def torrent(self, hash):
        return self.ask("GET", "/torrents/%s" % hash)

    def torrents(self):
        return self.ask("GET", "/torrents").get("torrents") or []

    def pause(self, hash):
        self.ask("POST", "/torrents/%s/pause" % hash, {})

    def resume(self, hash):
        self.ask("POST", "/torrents/%s/resume" % hash, {})

    def drop(self, hash):
        self.ask("DELETE", "/torrents/%s?delete_files=true" % hash)

    def address(self, hash, file):
        return "%s/torrents/%s/stream/%d" % (self.base, hash, file)

    def warm(self, url, span=1024 * 1024, timeout=60):
        """Waits until the first bytes are here, and says whether they came."""
        ask = urllib.request.Request(url, headers={"Range": "bytes=0-%d" % (span - 1)})
        try:
            with self.opener.open(ask, timeout=timeout) as answer:
                return len(answer.read(span)) > 0
        except OSError:
            return False


def film_of(torrent, wanted=None, episode=None):
    """The file to watch: the one the add-on named, or the one of this season and episode, or else the largest video."""
    videos = [f for f in torrent.get("files") or [] if f.get("is_video") or str(f.get("name", "")).lower().endswith(VIDEO)]
    if wanted is not None:
        for f in videos:
            if f.get("index") == wanted:
                return f
    if episode:
        mark = re.compile(r"(?<!\d)(?:s0*%d[ ._-]*e0*%d|%dx0*%d)(?!\d)" % (episode[0], episode[1], episode[0], episode[1]), re.I)
        for f in videos:
            if mark.search(str(f.get("name", ""))):
                return f
        # The wrong episode is worse than none.
        if len(videos) > 1:
            return None
    return max(videos, key=lambda f: f.get("size") or 0, default=None)


def needs(torrent, file):
    """The bytes this torrent takes once `file` is whole: that, and what is here of its other files."""
    return (torrent.get("downloaded_bytes") or 0) - (file.get("downloaded_bytes") or 0) + (file.get("size") or 0)


def is_enough(torrent, index, room):
    """Whether to fetch no more. The engine knows no choice of files: after the episode it would go on with the whole season."""
    file = next((f for f in torrent.get("files") or [] if f.get("index") == index), {})
    size = file.get("size") or 0
    return 0 < size <= (file.get("downloaded_bytes") or 0) or (torrent.get("downloaded_bytes") or 0) >= room


def to_drop(torrents, used, room, keep):
    """Whose files have to go so that what stays beside `keep` fits into `room` bytes: those that nobody watched for longest."""
    size = {t["info_hash"]: t.get("downloaded_bytes") or 0 for t in torrents if t["info_hash"] != keep}
    total, out = sum(size.values()), []
    for hash in sorted(size, key=lambda h: used.get(h, 0)):
        if total <= room:
            break
        out.append(hash)
        total -= size[hash]
    return out
