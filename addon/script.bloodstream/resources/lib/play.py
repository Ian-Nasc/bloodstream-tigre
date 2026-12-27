"""From what was picked to a film on the screen, and on to the next episode."""
import os
import shutil
import threading
import time

import xbmc
import xbmcgui

import settings
import stremio
from ask import ask
from engine import Away, film_of, is_enough, needs, to_drop
from library import after
from release import order

TRIES = 4
TONGUES = {"pob": "Brasil", "por": "Portugal"}


class Stop(Exception):
    """It cannot go on, and why, as a person reads it. No words when they stopped it themselves."""


class TooBig(Exception):
    """It takes more room than there is for films."""


class Wait(xbmcgui.WindowXMLDialog):
    gone = False

    def onAction(self, action):
        if action.getId() in (9, 10, 13, 92, 110):
            self.gone = True
            self.say("Parando…")

    def say(self, words, more="", share=None):
        self.setProperty("said", words)
        self.setProperty("more", more)
        if share is not None:
            try:
                self.getControl(60).setPercent(share * 100)
            except RuntimeError:
                pass


def beside(wait, work, tick=None):
    """Runs `work` in a thread, so that the window goes on hearing the remote. What it gives, or what it fails with, comes back."""
    out = {}

    def run():
        try:
            out["is"] = work()
        except Exception as why:  # It is raised again below.
            out["why"] = why

    t = threading.Thread(target=run, daemon=True)
    t.start()
    here = xbmc.Monitor()
    while t.is_alive():
        if here.waitForAbort(0.15) or wait.gone:
            raise Stop("")
        if tick:
            tick()
    if "why" in out:
        raise out["why"]
    return out["is"]


def play(desk, meta, kind, season, episode, videos, choose=False, again=False):
    """Plays it, and what comes after it, until somebody stops or it is over."""
    while True:
        wait = Wait("bloodstream-wait.xml", settings.HOME, "Default", "1080i")
        for name, value in (("title", meta.get("name")), ("logo", meta.get("logo")), ("back", meta.get("background"))):
            wait.setProperty(name, str(value or ""))
        wait.show()
        said = ""
        ended = False
        try:
            ended = one(desk, wait, meta, kind, season, episode, videos, choose, again)
        except Stop as why:
            said = str(why)
        except Away as why:
            xbmc.log("bloodstream: engine: %s" % why, xbmc.LOGERROR)
            said = "O motor parou de responder. Tente de novo em alguns segundos."
        finally:
            wait.close()
            del wait
        if said:
            ask("Não deu para tocar", said)
        following = after(videos, season, episode) if season is not None else None
        if not (ended and following and desk.settings.goes_on):
            return
        season, episode = following
        choose = again = False


def one(desk, wait, meta, kind, season, episode, videos, choose, again):
    """Whether it was watched to its end."""
    id = meta["id"] if season is None else "%s:%d:%d" % (meta["id"], season, episode)
    where = "" if season is None else "Temporada %d, episódio %d" % (season, episode)
    wait.say("Procurando quem tem…", where, 0.05)
    try:
        found = beside(wait, lambda: desk.addons.sources(kind, id))
    except stremio.Trouble:
        raise Stop("Nenhuma fonte respondeu. Confira a internet e tente de novo.")
    os.makedirs(desk.settings.films, exist_ok=True)
    held = sum(t.get("downloaded_bytes") or 0 for t in desk.engine.torrents()) if desk.engine.wait_up(10) else 0
    # Half a gigabyte stays free, or the box itself gets into trouble.
    room = min(desk.settings.room, shutil.disk_usage(desk.settings.films).free + held - 5 * 10 ** 8)
    if room < 5 * 10 ** 8:
        raise Stop("O cartão está quase cheio. Libere espaço ou escolha outra pasta em Ajustes.")
    ranked = order(found, desk.settings.quality, desk.settings.portuguese, room, trust=desk.addons.streams)
    if not ranked:
        if desk.settings.addons:
            raise Stop("Nenhuma das suas fontes tem este título.")
        raise Stop("Só o domínio público está ligado, e ele não tem este título. Você pode adicionar outra fonte em Ajustes, Fontes.")
    if choose:
        at = ask("Escolher versão", options=[(s.words(), s.name.replace("[", "(").replace("]", ")")) for s in ranked[:60]])
        if at < 0:
            raise Stop("")
        ranked = [ranked[at]]
    else:
        ranked = [s for s in ranked if s.facts.plays_here() and s.seeders != 0 and s.bytes <= room][:TRIES]
        if not ranked:
            raise Stop("Nenhuma versão serve para este aparelho. Veja todas em Escolher versão.")
    words = threading.Thread(target=lambda: None)
    subs = []
    if desk.settings.subtitles:
        words = threading.Thread(target=lambda: subs.extend(fetch_subtitles(desk, kind, id)), daemon=True)
        words.start()
    big = False
    for n, s in enumerate(ranked):
        if n:
            wait.say("Essa versão não veio. Tentando outra…", where, 0.1)
        try:
            ready = open_source(desk, wait, s, season, episode, room, where)
            if ready:
                words.join(4)
                return watch(desk, wait, meta, kind, id, season, episode, videos, s, ready, list(subs), again, room)
        except TooBig:
            big = True
        finally:
            # However it ends, also when they go back while it is still looking.
            quiet(desk, s)
    if big:
        raise Stop("Não cabe no espaço reservado. Aumente em Ajustes, Armazenamento, ou escolha uma versão menor.")
    raise Stop("Ninguém está enviando este título agora. Tente mais tarde, ou outra versão.")


def meet(desk, wait, s, where):
    """The torrent with the names of its files, or nothing when nobody tells them."""
    engine = desk.engine

    def add():
        torrent = engine.add(s)
        # They went back while this was on its way, and nobody else will stop it.
        if wait.gone:
            quiet(desk, s)
        return torrent

    torrent = beside(wait, add)
    end = time.time() + 45
    while not torrent.get("files"):
        if time.time() > end or torrent.get("state") == "error":
            return None
        people = (torrent.get("peers") or {}).get("live") or 0
        wait.say("Conectando…" if not people else "Conectado. Lendo o que há dentro…", where)
        beside(wait, lambda: time.sleep(0.6))
        torrent = beside(wait, lambda: engine.torrent(s.hash))
    return torrent


def open_source(desk, wait, s, season, episode, room, where):
    """The address to play from, its kind and its place in the torrent, or nothing when it does not come."""
    if s.url:
        return s.url, "", None
    engine = desk.engine
    desk.library.use(s.hash)
    wait.say("Conectando…", where, 0.15)
    for again in (False, True):
        torrent = meet(desk, wait, s, where)
        file = film_of(torrent, s.file, None if season is None else (season, episode)) if torrent else None
        if not file:
            engine.drop(s.hash)
            return None
        # The size that the torrent itself tells. What an add-on said of it is only a promise.
        if not 0 < (file.get("size") or 0) <= room:
            engine.drop(s.hash)
            raise TooBig()
        if needs(torrent, file) <= room or again:
            break
        # Older episodes of the same season fill the room.
        engine.drop(s.hash)
    for hash in to_drop(engine.torrents(), desk.library.all["used"], room - needs(torrent, file), s.hash):
        engine.drop(hash)
    url = engine.address(s.hash, file["index"])
    began = time.time()

    def tick():
        # Nobody knows how long the first bytes take. The line comes closer to its end, and never says that it is there.
        waited = time.time() - began
        wait.say("Começando…" if waited < 15 else "Demorando mais que o normal. Ainda tentando…", where, 0.3 + 0.65 * waited / (waited + 8))

    if not beside(wait, lambda: engine.warm(url), tick):
        return None
    return url, str(file.get("mime") or ""), file["index"]


def fetch_subtitles(desk, kind, id):
    folder = os.path.join(settings.PROFILE, "subtitles")
    shutil.rmtree(folder, ignore_errors=True)
    os.makedirs(folder, exist_ok=True)
    out = []
    try:
        for n, (tongue, url) in enumerate(desk.addons.subtitles(kind, id)):
            try:
                body = stremio.fetch(url)
            except stremio.Trouble:
                continue
            if b"-->" not in body[:4000]:
                continue
            # Kodi reads the language out of the name. No accents: a small box may know of nothing but ASCII.
            at = os.path.join(folder, "%s %d.%s.srt" % (TONGUES[tongue], n + 1, tongue))
            with open(at, "wb") as f:
                f.write(body)
            out.append(at)
    except stremio.Trouble:
        pass
    return out


def watch(desk, wait, meta, kind, id, season, episode, videos, s, ready, subs, again, room):
    url, mime, index = ready
    item = xbmcgui.ListItem(str(meta.get("name") or ""), path=url)
    tag = item.getVideoInfoTag()
    tag.setTitle(str(meta.get("name") or ""))
    tag.setPlot(str(meta.get("description") or ""))
    if season is None:
        tag.setMediaType("movie")
    else:
        name = next((v.get("name") or v.get("title") for v in videos if (v["season"], v["episode"]) == (season, episode)), "")
        tag.setMediaType("episode")
        tag.setTvShowTitle(str(meta.get("name") or ""))
        tag.setTitle(str(name or "Episódio %d" % episode))
        tag.setSeason(season)
        tag.setEpisode(episode)
    item.setArt({"poster": str(meta.get("poster") or ""), "fanart": str(meta.get("background") or ""), "clearlogo": str(meta.get("logo") or "")})
    if mime:
        item.setMimeType(mime)
        item.setContentLookup(False)
    if subs:
        item.setSubtitles(subs)
    begin = 0 if again else desk.library.place(id)
    if begin:
        item.setProperty("StartOffset", str(begin))
    following = after(videos, season, episode) if season is not None else None
    said = {"id": id, "title": meta["id"], "kind": kind, "season": season, "episode": episode, "next": following,
            "meta": {k: meta.get(k) for k in ("name", "poster", "background", "logo", "description", "releaseInfo", "runtime", "imdbRating", "genres")}}

    player, here = xbmc.Player(), xbmc.Monitor()
    player.play(url, item)
    end = time.time() + 60
    while not (player.isPlayingVideo() and xbmc.getCondVisibility("Player.HasVideo") and player.getTotalTime() > 0):
        if here.waitForAbort(0.2) or wait.gone or time.time() > end:
            player.stop()
            if wait.gone:
                raise Stop("")
            raise Stop("Este aparelho não conseguiu abrir essa versão. Tente outra em Escolher versão.")
    wait.close()
    pick_subtitles(player, desk.settings.subtitles)
    # Kodi opens the picture by itself for the first film, and not always for the one that follows it.
    for _ in range(20):
        if whole() or here.waitForAbort(0.15):
            break
        xbmc.executebuiltin("ActivateWindow(fullscreenvideo)")
    at, length, saved, away = begin, 0.0, time.time(), 0
    fetching, asked, left = index is not None, 0.0, False
    while player.isPlayingVideo():
        try:
            if player.getPlayingFile() != url:
                break
            at, length = player.getTime(), player.getTotalTime()
        except RuntimeError:
            break
        if time.time() - saved > 15 and length > 0:
            saved = time.time()
            desk.library.mark(said, at, length)
        if fetching and time.time() - asked > 3:
            asked = time.time()
            try:
                if is_enough(desk.engine.ask("GET", "/torrents/%s" % s.hash, timeout=2), index, room):
                    fetching = False
                    quiet(desk, s)
            except Away:
                pass
        # Back on the remote leaves the picture and lets Kodi play on behind it. Here it means that they are done.
        away = 0 if whole() else away + 1
        if away > 3:
            left = True
            player.stop()
        if here.waitForAbort(0.5):
            break
    if length > 0:
        desk.library.mark(said, at, length)
    # Whoever goes back during the credits wants out, and not the next episode.
    return not left and length > 0 and at > length - 20


def whole():
    return xbmc.getCondVisibility("Window.IsVisible(fullscreenvideo)")


def quiet(desk, s):
    """Nothing is fetched or sent once nobody watches."""
    if s.hash:
        try:
            desk.engine.pause(s.hash)
        except Away:
            pass


def pick_subtitles(player, wanted):
    if not wanted:
        player.showSubtitles(False)
        return
    try:
        # Whoever hears Portuguese needs no words.
        heard = xbmc.getInfoLabel("VideoPlayer.AudioLanguage").lower()
        tongues = player.getAvailableSubtitleStreams()
    except RuntimeError:
        return
    if heard in ("por", "pob", "pt"):
        player.showSubtitles(False)
        return
    for want in ("pob", "por", "pt-br", "pb", "pt"):
        for i, tongue in enumerate(tongues):
            if tongue.lower() == want:
                player.setSubtitleStream(i)
                player.showSubtitles(True)
                return
