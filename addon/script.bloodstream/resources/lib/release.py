"""What the name of a release says about it, and which release the box should play.

The order is Bloodstream's own (core/release.blood and core/sources.blood, MIT), with what an Amlogic S905X can decode in the place of what
a Mac can.
"""
import re

UNKNOWN, P480, P720, P1080, P2160 = range(5)
QUALITY_WORDS = {UNKNOWN: "Qualidade não informada", P480: "480p", P720: "720p", P1080: "1080p", P2160: "4K"}
CAMERA = {"cam", "camrip", "hdcam", "ts", "hdts", "telesync", "tc", "telecine", "scr", "screener", "dvdscr"}
GB = 1000 ** 3


def _quality(word):
    if word in ("4k", "8k", "uhd"):
        return P2160
    if word == "fhd":
        return P1080
    if word in ("dvdrip", "xvid", "divx"):
        return P480
    size = re.fullmatch(r"(\d{3,4})x(\d{3,4})", word)
    lines = re.fullmatch(r"(\d{3,4})[pi]", word)
    if size:
        tall = max(int(size[2]), int(size[1]) * 9 // 16)
        return P2160 if tall >= 1800 else P1080 if tall >= 900 else P720 if tall >= 620 else P480
    if lines:
        tall = int(lines[1])
        return P2160 if tall >= 1500 else P1080 if tall >= 780 else P720 if tall >= 620 else P480
    return UNKNOWN


class Facts:
    def __init__(self, name):
        words = re.findall(r"[^\W_]+", name.lower())
        pairs = set(zip(words, words[1:]))
        seen = set(words)
        self.quality = max([_quality(w) for w in words] or [UNKNOWN])
        h265 = seen & {"x265", "h265", "hevc"} or {("h", "265"), ("x", "265")} & pairs
        h264 = seen & {"x264", "h264", "avc"} or {("h", "264"), ("x", "264")} & pairs
        self.picture = "av1" if "av1" in seen else "h265" if h265 else "h264" if h264 else ""
        self.ten_bit = bool(seen & {"10bit", "hi10p", "hi10"} or ("10", "bit") in pairs)
        vision = bool(seen & {"dv", "dovi"} or ("dolby", "vision") in pairs)
        plain_hdr = bool(seen & {"hdr", "hdr10", "hlg"})
        self.hdr = vision or plain_hdr
        self.vision_only = vision and not plain_hdr
        self.camera = bool(seen & CAMERA)
        self.sample = bool(seen & {"sample", "trailer"})
        self.several = bool(seen & {"dual", "multi"})
        self.portuguese = bool(seen & {"dublado", "nacional", "ptbr"} or {("pt", "br"), ("dual", "áudio"), ("dual", "audio")} & pairs
                               or "\U0001f1e7\U0001f1f7" in name)

    def plays_here(self):
        """The chip has no AV1, and no H.264 with ten bits. Dolby Vision alone comes out green and purple."""
        return not (self.picture == "av1" or self.vision_only or self.sample or (self.picture == "h264" and self.ten_bit))


class Source:
    def __init__(self, stream, addon):
        """`stream` is what an add-on said, and nothing in it is trusted. `ValueError` when it cannot be played."""
        hints = stream.get("behaviorHints") or {}
        said = [str(stream.get(k) or "") for k in ("name", "title", "description")] + [str(hints.get("filename") or "")]
        whole = "\n".join(said)
        lines = [line.strip() for line in (said[1] or said[2] or said[0]).splitlines() if line.strip()]
        self.addon = addon
        # What names it, and not a line of nothing but its size.
        named = [line for line in lines if len(re.sub(r"[\d.,]+\s*(GB|MB)|[\W\d_]", "", line, flags=re.I)) > 2]
        self.name = named[0][:160] if named else ""
        self.facts = Facts(whole.replace("\n", " "))
        self.url, self.hash, self.file, self.trackers = "", "", None, []
        info = str(stream.get("infoHash") or "").lower()
        if re.fullmatch(r"[0-9a-f]{40}", info):
            self.hash = info
            index = stream.get("fileIdx")
            self.file = index if type(index) is int and 0 <= index < 100000 else None
            names = [str(s)[8:] for s in stream.get("sources") or [] if str(s).startswith("tracker:")]
            self.trackers = [t for t in names if re.match(r"(udp|https?)://[^\s]+$", t)][:20]
        elif str(stream.get("url") or "").startswith("https://"):
            self.url = str(stream["url"])
        else:
            raise ValueError("neither a torrent nor an address")
        people = re.search("\U0001f464\\s*(\\d+)", whole)
        self.seeders = int(people[1]) if people else None
        size = re.search(r"(\d+(?:[.,]\d+)?)\s*(GB|MB)", whole, re.I)
        self.bytes = int(float(size[1].replace(",", ".")) * (GB if size[2].upper() == "GB" else 1000 ** 2)) if size else 0
        if type(hints.get("videoSize")) is int and hints["videoSize"] > 0:
            self.bytes = hints["videoSize"]

    @property
    def key(self):
        return self.url or "%s/%s" % (self.hash, "" if self.file is None else self.file)

    def words(self):
        """One line for a person, without the words that only file sharers know."""
        out = [QUALITY_WORDS[self.facts.quality]]
        if self.bytes:
            out.append(("%.1f GB" % (self.bytes / GB)).replace(".", ","))
        if self.seeders is not None:
            out.append("1 pessoa tem" if self.seeders == 1 else "%d pessoas têm" % self.seeders)
        if self.facts.portuguese:
            out.append("português")
        return "  ·  ".join(out)


def order(sources, quality=P1080, portuguese=False, room=0, failed=(), trust=()):
    """The best first, each only once. `room` is how many bytes fit on the card, and 0 when nobody knows."""
    best = {}
    for s in sources:
        old = best.get(s.key)
        if old is None or (old.seeders is None and s.seeders is not None):
            best[s.key] = s

    def places(s):
        f = s.facts
        n = s.seeders
        if f.quality == UNKNOWN:
            far = 8
        else:
            far = quality - f.quality if f.quality <= quality else 4 + f.quality - quality
        tongue = 0 if f.portuguese or not portuguese else 1 if f.several else 2
        return (
            s.key in failed,
            not f.plays_here(),
            bool(room and s.bytes > room),
            n == 0,
            tongue,
            f.camera,
            n is not None and n < 5,
            far,
            f.hdr,
            trust.index(s.addon) if s.addon in trust else len(trust),
            # A crowd of 100 at 2 GB begins before one of 120 at 30 GB.
            -((n or 0) * 100 // (s.bytes // GB + 1)),
        )

    return sorted(best.values(), key=places)
