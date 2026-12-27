"""The windows. Each is drawn by its file in resources/skins, and filled here."""
import re
import threading
import traceback

import xbmc
import xbmcaddon
import xbmcgui

import settings
import stremio
from ask import ask
from engine import Engine
from library import Library
from play import play

HOME_WINDOW = 10000
RUNNING = "bloodstream.running"
BACK = (9, 10, 92, 110)
MENU = (117,)

GENRES = [("Ação", "Action"), ("Animação", "Animation"), ("Aventura", "Adventure"), ("Biografia", "Biography"), ("Comédia", "Comedy"), ("Crime", "Crime"),
          ("Documentário", "Documentary"), ("Drama", "Drama"), ("Família", "Family"), ("Fantasia", "Fantasy"), ("Faroeste", "Western"),
          ("Ficção científica", "Sci-Fi"), ("Guerra", "War"), ("História", "History"), ("Mistério", "Mystery"), ("Romance", "Romance"),
          ("Suspense", "Thriller"), ("Terror", "Horror")]
IN_PORTUGUESE = {english: name for name, english in GENRES}


class Desk:
    """What all windows share."""

    def __init__(self):
        self.engine = Engine()
        self.library = Library(settings.PROFILE + "/library.json")
        self.again()

    def again(self):
        self.settings = settings.read()
        self.addons = stremio.Addons(settings.PROFILE + "/answers", self.settings.addons)


def text(value, most=2000):
    # A skin reads square brackets as orders.
    return str(value or "").replace("[", "(").replace("]", ")")[:most]


def https(value):
    return value if isinstance(value, str) and value.startswith("https://") else ""


def facts(meta):
    out = [str(meta.get("releaseInfo") or meta.get("year") or "").strip("–- ")]
    runtime = str(meta.get("runtime") or "")
    if runtime:
        out.append(runtime.strip())
    genres = meta.get("genres") or meta.get("genre") or []
    if isinstance(genres, list):
        out.append(", ".join(IN_PORTUGUESE.get(g, str(g)) for g in genres[:3]))
    if meta.get("imdbRating"):
        out.append("IMDb %s" % str(meta["imdbRating"]).replace(".", ","))
    return text("   ·   ".join(x for x in out if x))


def show_heading(window, meta):
    window.setProperty("title", text(meta.get("name")))
    window.setProperty("logo", https(meta.get("logo")))
    window.setProperty("facts", facts(meta))
    # One of the add-ons puts a score before what the film is about.
    window.setProperty("plot", re.sub(r"^Rotten Tomatoes: \d+% / ", "", text(meta.get("description"), 600)))
    # Not every add-on names a picture for behind, and Cinemeta's own server has one for nearly every title.
    window.setProperty("back", https(meta.get("background")) or "https://images.metahub.space/background/medium/%s/img" % meta["id"])


def progress(item, share):
    if 0 < share < 1:
        item.setProperty("share", "1")
        item.getVideoInfoTag().setResumePoint(share * 1000, 1000)


def poster(meta, library=None):
    item = xbmcgui.ListItem(text(meta["name"]), text(meta.get("releaseInfo") or meta.get("year")).strip("–- "), offscreen=True)
    item.setArt({"poster": https(meta.get("poster"))})
    if library is not None:
        progress(item, library.share(meta["id"]))
    return item


class Window(xbmcgui.WindowXML):
    """`fill` is run beside the window, so that it opens at once."""

    def __init__(self, *_, desk=None, **__):
        super().__init__()
        self.desk, self.ready, self.closed = desk, False, False

    @classmethod
    def open(cls, desk, **more):
        w = cls(cls.FILE, settings.HOME, "Default", "1080i", desk=desk, **more)
        w.doModal()
        w.closed = True
        return w

    def onInit(self):
        # It comes again each time a film or another window closes.
        if self.ready:
            self.back_again()
            return
        self.ready = True
        threading.Thread(target=self.fill_safely, daemon=True).start()

    def fill_safely(self):
        try:
            self.fill()
        except stremio.Trouble as why:
            xbmc.log("bloodstream: %s" % why, xbmc.LOGWARNING)
            self.setProperty("said", "Sem resposta da internet. Confira a conexão e abra de novo.")
        except Exception:
            # Whatever it is, nobody should sit before a screen that goes on searching.
            if not self.closed:
                xbmc.log("bloodstream: %s" % traceback.format_exc(), xbmc.LOGERROR)
                self.setProperty("said", "Algo deu errado aqui. Volte e tente de novo.")

    def back_again(self):
        pass

    def focus(self, id):
        # What a property lets be seen is seen from the next frame on, and what is not seen takes no focus.
        for _ in range(20):
            if self.closed:
                return
            xbmc.sleep(60)
            self.setFocusId(id)
            if xbmc.getCondVisibility("ControlGroup(%d).HasFocus" % id) or xbmc.getCondVisibility("Control.HasFocus(%d)" % id):
                return

    def is_empty(self, id):
        """Kodi empties the lists when the television goes to another mode, as it may for a film. Only Kodi knows: `size` goes on
        telling what was put in."""
        return xbmc.getInfoLabel("Container(%d).NumItems" % id) in ("", "0")

    def put(self, id, items, at=0):
        control = self.getControl(id)
        control.reset()
        control.addItems(items)
        if at:
            control.selectItem(at)

    def onAction(self, action):
        if action.getId() in BACK:
            self.close()


class Home(Window):
    FILE = "bloodstream-home.xml"

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.rows, self.shown, self.timer = {}, None, None

    def fill(self):
        self.setProperty("said", "Buscando os filmes…")
        a = self.desk.addons
        self.going()
        free = ("Domínio público", lambda: a.catalog("movie", "publicdomainmovies", stremio.PUBLIC_DOMAIN))
        found = [("Filmes populares", lambda: a.catalog("movie")), ("Séries populares", lambda: a.catalog("series")),
                 ("Filmes mais bem avaliados", lambda: a.catalog("movie", "imdbRating")), ("Séries mais bem avaliadas", lambda: a.catalog("series", "imdbRating"))]
        # Without an add-on of one's own, the public domain is what plays. So it goes first.
        found = found + [free] if self.desk.settings.addons else [free] + found
        missing = self.fetch(found, range(len(found)))
        here = xbmc.Monitor()
        # The box is up before its Wi-Fi is. So it goes on asking, and less often once there is something to look at.
        while missing and not self.closed:
            if not self.rows:
                self.setProperty("said", "Ainda sem internet. Tentando de novo…")
            if here.waitForAbort(60 if self.rows else 5):
                return
            missing = self.fetch(found, missing)

    def fetch(self, found, missing):
        """Asks for these rows, and gives back those that nobody answered for."""
        answers = {}

        def one(i):
            try:
                answers[i] = found[i][1]()
            except stremio.Trouble:
                pass

        threads = [(i, threading.Thread(target=one, args=(i,), daemon=True)) for i in missing]
        for _, t in threads:
            t.start()
        for i, t in threads:
            t.join()
            if answers.get(i) and not self.closed:
                self.row(52 + i, found[i][0], answers[i])
        return [i for i in missing if i not in answers]

    def row(self, id, name, metas):
        self.put(id, [poster(m, self.desk.library) for m in metas])
        self.rows[id] = metas
        self.setProperty("row%d" % id, name)
        if len(self.rows) == 1:
            self.clearProperty("said")
            self.focus(id)
            self.look()

    def going(self):
        metas = [dict(s.get("meta") or {}, id=s["title"], kind=s["kind"], share=self.desk.library.share(s["id"])) for s in self.desk.library.going()]
        metas = [m for m in metas if m.get("name")]
        items = []
        for m in metas:
            item = poster(m)
            progress(item, m["share"])
            items.append(item)
        if not metas:
            self.rows.pop(51, None)
            self.clearProperty("row51")
            return
        if 51 in self.rows:
            self.put(51, items)
            self.rows[51] = metas
        else:
            self.row(51, "Continuar assistindo", metas)

    def back_again(self):
        had = self.getFocusId()
        lost = [id for id in self.rows if id != 51 and self.is_empty(id)]
        for id in lost:
            self.put(id, [poster(m, self.desk.library) for m in self.rows[id]])
        self.going()
        if lost:
            self.focus(had if had in self.rows else min(self.rows))
        if had == 51 and 51 not in self.rows and self.rows:
            self.setFocusId(min(self.rows))
        self.shown = None
        self.look()

    def picked(self):
        id = self.getFocusId()
        metas = self.rows.get(id)
        at = self.getControl(id).getSelectedPosition() if metas else -1
        return metas[at] if metas and 0 <= at < len(metas) else None

    def look(self):
        meta = self.picked()
        if meta is None or meta is self.shown:
            return
        self.shown = meta
        # While somebody runs along a row, no picture is fetched for what they pass.
        if self.timer:
            self.timer.cancel()
        self.timer = threading.Timer(0.18, lambda: self.shown is meta and not self.closed and show_heading(self, meta))
        self.timer.daemon = True
        self.timer.start()

    def onAction(self, action):
        if action.getId() in BACK:
            if ask("Sair para o Kodi?", options=("Ficar", "Sair")) == 1:
                self.close()
            return
        if action.getId() in MENU and self.getFocusId() == 51 and self.picked():
            meta = self.picked()
            if ask("Continuar assistindo", text(meta["name"], 80), ("Deixar aqui", "Tirar da lista")) == 1:
                self.desk.library.forget(meta["id"])
                self.back_again()
            return
        self.look()

    def onClick(self, id):
        if id == 11:
            words = xbmcgui.Dialog().input("Buscar filme ou série").strip()
            if words:
                Grid.open(self.desk, name="“%s”" % text(words, 60), find=lambda skip: [] if skip else both(self.desk.addons, words))
        elif id == 12:
            self.genres()
        elif id == 13:
            xbmcaddon.Addon(settings.ID).openSettings()
            self.desk.again()
        elif self.picked():
            Title.open(self.desk, meta=self.picked())

    def genres(self):
        at = ask("Gêneros", options=[name for name, _ in GENRES])
        if at < 0:
            return
        name, english = GENRES[at]
        kind = ask(name, options=("Filmes", "Séries"))
        if kind >= 0:
            what = ("movie", "series")[kind]
            Grid.open(self.desk, name="%s: %s" % (name, ("filmes", "séries")[kind]),
                      find=lambda skip: self.desk.addons.catalog(what, genre=english, **({"skip": skip} if skip else {})))


def both(addons, words):
    """Films and shows in turns, since nobody knows which was meant."""
    films, shows = addons.search(words)
    out = []
    for i in range(max(len(films), len(shows))):
        out += films[i:i + 1] + shows[i:i + 1]
    return out


class Grid(Window):
    FILE = "bloodstream-grid.xml"

    def __init__(self, *a, name="", find=None, **k):
        super().__init__(*a, **k)
        self.name, self.find, self.metas, self.more, self.busy = name, find, [], True, False

    def fill(self):
        self.setProperty("title", self.name)
        self.setProperty("said", "Procurando…")
        self.next_page()
        if self.metas:
            self.clearProperty("said")
            self.focus(40)
        else:
            self.setProperty("said", "Nada com esse nome. Tente o título original, em inglês.")

    def back_again(self):
        if self.metas and self.is_empty(40):
            self.put(40, [poster(m, self.desk.library) for m in self.metas])
            self.focus(40)

    def next_page(self):
        if self.busy or not self.more:
            return
        self.busy = True
        try:
            have = {m["id"] for m in self.metas}
            new = [m for m in self.find(len(self.metas)) if m["id"] not in have]
            self.more = bool(new)
            self.metas += new
            if not self.closed:
                # One by one. Given all at once, Kodi goes back to the first.
                for m in new:
                    self.getControl(40).addItem(poster(m, self.desk.library))
        except stremio.Trouble:
            self.more = False
            if not self.metas:
                raise
        finally:
            self.busy = False

    def onAction(self, action):
        super().onAction(action)
        if self.metas and self.getControl(40).getSelectedPosition() > len(self.metas) - 17 and not self.busy and self.more:
            threading.Thread(target=self.next_page, daemon=True).start()

    def onClick(self, id):
        at = self.getControl(40).getSelectedPosition()
        if id == 40 and 0 <= at < len(self.metas):
            Title.open(self.desk, meta=self.metas[at])


class Title(Window):
    FILE = "bloodstream-title.xml"

    def __init__(self, *a, meta=None, **k):
        super().__init__(*a, **k)
        self.meta = meta
        self.kind = meta.get("kind") or meta.get("type") or "movie"
        self.videos, self.seasons, self.season, self.episodes = [], [], None, []
        self.setProperty("film", "1" if self.kind == "movie" else "")

    def fill(self):
        show_heading(self, self.meta)
        try:
            whole = self.desk.addons.about(self.kind, self.meta["id"])
        except stremio.Trouble:
            # A film can be watched without knowing more of it.
            if self.kind != "movie":
                raise
            whole = {}
        self.meta = dict(self.meta, **{k: v for k, v in whole.items() if v})
        show_heading(self, self.meta)
        if self.kind == "movie":
            self.offer()
            self.focus(21)
            return
        self.videos = [dict(v, episode=v.get("episode") or v.get("number")) for v in self.meta.get("videos") or [] if isinstance(v, dict)]
        self.videos = [v for v in self.videos if type(v.get("season")) is int and type(v["episode"]) is int]
        self.seasons = sorted({v["season"] for v in self.videos}, key=lambda s: (s == 0, s))
        if not self.seasons:
            self.setProperty("said", "Ainda não há episódios desta série.")
            return
        self.setProperty("show", "1")
        self.season = self.next_up()[0]
        self.list_seasons()
        self.list_episodes()
        self.offer()
        self.focus(21)

    def next_up(self):
        """The season and episode to go on with, which is the first one for whoever begins."""
        last = next((s for s in self.desk.library.going(1000) if s["title"] == self.meta["id"]), None)
        if last:
            return tuple(last["next"]) if self.desk.library.is_done(last["id"]) else (last["season"], last["episode"])
        first = min((v for v in self.videos if v["season"] == self.seasons[0]), key=lambda v: v["episode"])
        return first["season"], first["episode"]

    def id_of(self, season=None, episode=None):
        return self.meta["id"] if season is None else "%s:%d:%d" % (self.meta["id"], season, episode)

    def offer(self):
        where = () if self.kind == "movie" else self.next_up()
        at = self.desk.library.place(self.id_of(*where))
        words = "Continuar" if at else "Assistir"
        if where:
            words += " T%d E%d" % where
        if at:
            words += " em %s" % clock(at)
        self.setProperty("go", words)
        self.setProperty("again", "1" if at else "")

    def list_seasons(self):
        items = []
        for s in self.seasons:
            item = xbmcgui.ListItem("Especiais" if s == 0 else "Temporada %d" % s, offscreen=True)
            item.setProperty("now", "1" if s == self.season else "")
            items.append(item)
        self.put(30, items, self.seasons.index(self.season))

    def list_episodes(self):
        self.episodes = sorted((v for v in self.videos if v["season"] == self.season), key=lambda v: v["episode"])
        items = []
        for v in self.episodes:
            item = xbmcgui.ListItem("%d. %s" % (v["episode"], text(v.get("name") or v.get("title") or "Episódio %d" % v["episode"], 120)), offscreen=True)
            out = str(v.get("released") or "")[:10].split("-")
            item.setLabel2("%s/%s/%s" % (out[2], out[1], out[0]) if len(out) == 3 else "")
            item.setArt({"thumb": https(v.get("thumbnail"))})
            share = self.desk.library.share(self.id_of(v["season"], v["episode"]))
            progress(item, min(share, 0.999))
            items.append(item)
        up = self.next_up()
        self.put(31, items, next((i for i, v in enumerate(self.episodes) if (v["season"], v["episode"]) == up), 0))

    def back_again(self):
        if self.kind == "movie":
            self.offer()
        elif self.seasons:
            had = self.getFocusId()
            self.season = self.next_up()[0]
            self.list_seasons()
            self.list_episodes()
            self.offer()
            self.setFocusId(had)

    def onClick(self, id):
        if id == 30:
            self.season = self.seasons[self.getControl(30).getSelectedPosition()]
            for i, s in enumerate(self.seasons):
                self.getControl(30).getListItem(i).setProperty("now", "1" if s == self.season else "")
            self.list_episodes()
        elif id == 31:
            v = self.episodes[self.getControl(31).getSelectedPosition()]
            self.start(v["season"], v["episode"])
        elif id in (21, 22, 23):
            where = () if self.kind == "movie" else self.next_up()
            self.start(*where, choose=id == 23, again=id == 22)

    def start(self, season=None, episode=None, choose=False, again=False):
        play(self.desk, self.meta, self.kind, season, episode, self.videos, choose, again)
        self.back_again()


def clock(seconds):
    m, s = divmod(int(seconds), 60)
    h, m = divmod(m, 60)
    return "%d:%02d:%02d" % (h, m, s) if h else "%d:%02d" % (m, s)


def run():
    kodi = xbmcgui.Window(HOME_WINDOW)
    if kodi.getProperty(RUNNING):
        return
    kodi.setProperty(RUNNING, "1")
    try:
        desk = Desk()
        desk.addons.tidy()
        Home.open(desk)
    finally:
        kodi.clearProperty(RUNNING)
