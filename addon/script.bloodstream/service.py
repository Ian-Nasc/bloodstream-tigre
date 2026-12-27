"""Keeps the engine running while Kodi does, and opens Bloodstream when the box starts."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "resources", "lib"))

import xbmc  # noqa: E402

import engine  # noqa: E402
import settings  # noqa: E402


class Watch(xbmc.Monitor):
    changed = False

    def onSettingsChanged(self):
        self.changed = True


def main():
    watch = Watch()
    now = settings.read()
    daemon = engine.Daemon(settings.program(), os.path.join(settings.PROFILE, "engine"))
    fails = 0

    def start():
        try:
            daemon.start(now.films, now.upload_kb)
        except OSError as why:
            xbmc.log("bloodstream: the engine does not start: %s" % why, xbmc.LOGERROR)

    start()
    if now.at_start:
        xbmc.executebuiltin("RunScript(%s)" % settings.ID)
    while not watch.waitForAbort(2):
        if watch.changed:
            watch.changed = False
            new = settings.read()
            if (new.films, new.upload_kb) != (now.films, now.upload_kb):
                daemon.stop()
                now = new
                start()
        elif not daemon.runs() and fails < 5:
            # Five in a row, and it is not going to run.
            fails += 1
            xbmc.log("bloodstream: the engine is gone, and starts again", xbmc.LOGWARNING)
            start()
    daemon.stop()


main()
