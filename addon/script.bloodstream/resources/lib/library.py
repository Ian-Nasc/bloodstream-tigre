"""What was watched on this box, and how far. One small file, written whole each time."""
import json
import os
import time

DONE = 0.93


class Library:
    def __init__(self, path):
        self.path = path
        try:
            with open(path, encoding="utf-8") as f:
                self.all = json.load(f)
        except (OSError, ValueError):
            self.all = {}
        for part in ("seen", "used"):
            if not isinstance(self.all.get(part), dict):
                self.all[part] = {}

    def save(self):
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            with open(self.path + ".new", "w", encoding="utf-8") as f:
                json.dump(self.all, f, ensure_ascii=False)
            os.replace(self.path + ".new", self.path)
        except OSError:
            # The card is full. The film goes on, and the place is known until the box is turned off.
            pass

    def mark(self, play, at, length):
        """`play` is what `player.Play` says of itself. `play["id"]` is the film, or the show with its season and episode."""
        self.all["seen"][play["id"]] = dict(play, at=float(at), length=float(length), when=time.time())
        self.save()

    def use(self, hash):
        self.all["used"][hash] = time.time()
        self.save()

    def place(self, id):
        """Where to go on, in seconds. 0 for the beginning."""
        seen = self.all["seen"].get(id)
        if not seen or not seen.get("length") or seen["at"] < 60 or seen["at"] / seen["length"] > DONE:
            return 0.0
        return seen["at"]

    def share(self, id):
        seen = self.all["seen"].get(id)
        return min(1.0, seen["at"] / seen["length"]) if seen and seen.get("length") else 0.0

    def is_done(self, id):
        return self.share(id) > DONE

    def forget(self, title):
        self.all["seen"] = {k: v for k, v in self.all["seen"].items() if v.get("title") != title}
        self.save()

    def going(self, most=20):
        """What to go on with: the last of each title, the newest first. An episode that ended stands for the one after it."""
        last = {}
        for seen in sorted(self.all["seen"].values(), key=lambda s: -s.get("when", 0)):
            last.setdefault(seen.get("title"), seen)
        return [s for s in last.values() if s.get("next") or not self.is_done(s["id"])][:most]


def after(videos, season, episode, now=None):
    """The episode after this one that is already out, or nothing."""
    today = time.strftime("%Y-%m-%d", time.gmtime(now))
    told = sorted((v["season"], v["episode"], str(v.get("released") or "")) for v in videos
                  if type(v.get("season")) is int and type(v.get("episode")) is int and v["season"] > 0)
    for s, e, out in told:
        if (s, e) > (season, episode):
            return (s, e) if out and out[:10] <= today else None
    return None
