import os, sys, tempfile, time, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../addon/script.bloodstream/resources/lib"))
import engine, library, release, stremio
from release import Facts, Source, order

H = "%040x"
def torrentio(n, name, people, size, **more):
    return Source({"infoHash": H % n, "title": "%s\n\U0001f464 %d \U0001f4be %s \u2699\ufe0f X" % (name, people, size), **more}, "a")

class Names(unittest.TestCase):
    def test_reads_a_release(self):
        f = Facts("Night.of.the.Living.Dead.1968.1080p.BluRay.x264.DTS-GROUP")
        self.assertEqual((f.quality, f.picture, f.camera), (release.P1080, "h264", False))
        self.assertEqual(Facts("Film 1920x798 H.265").quality, release.P1080)
        self.assertEqual(Facts("Film 1920x798 H.265").picture, "h265")
        self.assertTrue(Facts("Filme.2020.1080p.DUAL.Audio.PT-BR").portuguese)
    def test_what_the_chip_cannot_decode(self):
        for bad in ("A.2160p.AV1", "A.1080p.x264.Hi10P", "A.2160p.DV.x265", "A.sample.1080p"):
            self.assertFalse(Facts(bad).plays_here(), bad)
        for good in ("A.1080p.x265.10bit", "A.2160p.DV.HDR.x265", "A.1080p.x264"):
            self.assertTrue(Facts(good).plays_here(), good)

class Choosing(unittest.TestCase):
    def test_best_first(self):
        four = torrentio(1, "A.2160p.x265", 900, "20 GB"); full = torrentio(2, "A.1080p.x264", 50, "2.1 GB")
        cam = torrentio(3, "A.1080p.HDCAM", 5000, "2 GB"); av1 = torrentio(4, "A.1080p.AV1", 5000, "1 GB"); dead = torrentio(5, "A.1080p.x264", 0, "2 GB")
        self.assertEqual(order([four, cam, av1, dead, full])[0], full)
        self.assertEqual(order([four, full], quality=release.P2160)[0], four)
        self.assertEqual(order([four, full], quality=release.P2160, room=10 * release.GB)[0], full)
        self.assertEqual(order([four, full], failed={full.key})[0], four)
    def test_portuguese_when_wanted(self):
        a = torrentio(1, "A.1080p.x264", 500, "2 GB"); b = torrentio(2, "A.720p.DUBLADO", 20, "1 GB")
        self.assertEqual(order([a, b])[0], a); self.assertEqual(order([a, b], portuguese=True)[0], b)
    def test_each_once(self):
        a = Source({"infoHash": H % 1, "name": "x"}, "b"); b = torrentio(1, "x", 7, "1 GB")
        self.assertEqual([s.seeders for s in order([a, b])], [7])
    def test_words(self):
        self.assertEqual(torrentio(2, "A.1080p", 1, "2.14 GB").words(), "1080p  ·  2,1 GB  ·  1 pessoa tem")
    def test_untrusted(self):
        for bad in ({}, {"infoHash": "zz"}, {"url": "http://x/y"}, {"url": "file:///etc/passwd"}, {"infoHash": 5}):
            with self.assertRaises(ValueError): Source(bad, "a")
        s = Source({"infoHash": H % 1, "fileIdx": "../1", "sources": ["tracker:udp://a:1", "tracker:x y", "dht:1", 4]}, "a")
        self.assertEqual((s.file, s.trackers), (None, ["udp://a:1"]))

class Files(unittest.TestCase):
    T = {"files": [{"index": 0, "name": "Show.S01E01.mkv", "size": 9, "is_video": True}, {"index": 1, "name": "Show.S01E10.mkv", "size": 8, "is_video": True}, {"index": 2, "name": "a.nfo", "size": 99}]}
    def test_film(self):
        f = engine.film_of
        self.assertEqual(f(self.T)["index"], 0); self.assertEqual(f(self.T, wanted=1)["index"], 1)
        self.assertEqual(f(self.T, episode=(1, 10))["index"], 1); self.assertEqual(f(self.T, episode=(1, 1))["index"], 0)
        self.assertIsNone(f(self.T, episode=(1, 2))); self.assertIsNone(f({"files": []}))
    def test_makes_room(self):
        t = [{"info_hash": h, "downloaded_bytes": 5} for h in "abc"]
        self.assertEqual(engine.to_drop(t, {"a": 3, "b": 1, "c": 2}, 5, "a"), ["b"])
        self.assertEqual(engine.to_drop(t, {}, 10, "a"), [])
        self.assertEqual(engine.to_drop(t, {}, 0, "a"), ["b", "c"]); self.assertEqual(engine.to_drop(t, {}, 99, None), [])

class Watched(unittest.TestCase):
    def test_goes_on(self):
        with tempfile.TemporaryDirectory() as d:
            l = library.Library(d + "/x/l.json")
            l.mark({"id": "tt1", "title": "tt1"}, 600, 6000); l.mark({"id": "tt2", "title": "tt2"}, 5990, 6000)
            l.mark({"id": "tt3:1:1", "title": "tt3", "next": [1, 2]}, 5990, 6000)
            l = library.Library(d + "/x/l.json")
            self.assertEqual(l.place("tt1"), 600); self.assertEqual(l.place("tt2"), 0); self.assertEqual({s["id"] for s in l.going()}, {"tt1", "tt3:1:1"})
            open(d + "/x/l.json", "w").write("{broken"); self.assertEqual(library.Library(d + "/x/l.json").going(), [])
    def test_next(self):
        v = [{"season": s, "episode": e, "released": r} for s, e, r in ((0, 1, "1990"), (1, 1, "1990-01-01"), (1, 2, "1990-01-02"), (2, 1, "2990-01-01"))]
        self.assertEqual(library.after(v, 1, 1), (1, 2)); self.assertIsNone(library.after(v, 1, 2)); self.assertIsNone(library.after(v, 2, 1))

class Addresses(unittest.TestCase):
    def test_pasted(self):
        b = stremio.base_of
        self.assertEqual(b(" stremio://a.b/c/manifest.json "), "https://a.b/c"); self.assertEqual(b("https://a.b/"), "https://a.b")
        for bad in ("", "http://a.b", "https://a", "ftp://a.b", "https://a b.c"): self.assertIsNone(b(bad))
    def test_old_answer_when_the_line_is_down(self):
        with tempfile.TemporaryDirectory() as d:
            a = stremio.Addons(d); real = stremio.fetch
            try:
                stremio.fetch = lambda u: b'{"metas":[{"id":"tt00001","name":"A"},{"id":"../x","name":"B"},5]}'
                self.assertEqual(len(a.catalog("movie")), 1)
                def down(u): raise stremio.Trouble("down")
                stremio.fetch = down
                for n in os.listdir(d): os.utime(d + "/" + n, (1, 1))
                self.assertEqual(len(a.catalog("movie")), 1)
                with self.assertRaises(stremio.Trouble): a.catalog("series")
            finally: stremio.fetch = real

class FullCard(unittest.TestCase):
    def test_nothing_can_be_written(self):
        with tempfile.TemporaryDirectory() as d:
            # A file where the folder should be: every write fails.
            with open(d + "/x", "w"):
                pass
            lib = library.Library(d + "/x/library.json")
            lib.mark({"id": "tt1", "title": "tt1"}, 100, 1000)
            self.assertEqual(lib.place("tt1"), 100)


class Room(unittest.TestCase):
    """The engine fetches whole torrents, and a season is one."""
    def season(self, *here):
        return {"downloaded_bytes": sum(here), "files": [{"index": i, "size": 100, "downloaded_bytes": n} for i, n in enumerate(here)]}

    def test_stops_after_the_episode(self):
        self.assertFalse(engine.is_enough(self.season(0, 60, 0), 1, 1000))
        self.assertTrue(engine.is_enough(self.season(0, 100, 5), 1, 1000))

    def test_stops_at_the_limit(self):
        self.assertTrue(engine.is_enough(self.season(0, 60, 100), 1, 150))
        self.assertTrue(engine.is_enough({"downloaded_bytes": 150}, 1, 150))
        self.assertFalse(engine.is_enough({}, 1, 150))

    def test_older_episodes_count(self):
        t = self.season(100, 60, 0)
        self.assertEqual(engine.needs(t, t["files"][1]), 200)


class Pictures(unittest.TestCase):
    def test_only_https(self):
        m = stremio.clean({"id": "tt1", "name": "A [B]x[/B]", "poster": "http://192.168.0.1/", "logo": "/etc/passwd", "background": "https://a/b", "year": 1})
        self.assertEqual((m["name"], m["poster"], m["logo"], m["background"], m["year"]), ("A (B)x(/B)", "", "", "https://a/b", 1))
        self.assertEqual(stremio.clean({"name": 7, "poster": ["x"]})["poster"], "")


class VersionNames(unittest.TestCase):
    def test_a_size_is_no_name(self):
        s = Source({"infoHash": "a" * 40, "name": "1080p", "title": "\U0001f4be 1.51 GB"}, "x")
        self.assertEqual(s.name, "")
        self.assertEqual(s.bytes, 1510000000)
        s = Source({"infoHash": "a" * 40, "title": "Sintel.2010.1080p.x264\n\U0001f464 12 \U0001f4be 1.2 GB"}, "x")
        self.assertEqual(s.name, "Sintel.2010.1080p.x264")


if __name__ == "__main__": unittest.main()
