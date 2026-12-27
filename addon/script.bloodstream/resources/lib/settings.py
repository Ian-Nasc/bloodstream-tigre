"""What the person chose, and where things are."""
import os

import xbmcaddon
import xbmcvfs

import stremio

ID = "script.bloodstream"
HOME = xbmcvfs.translatePath(xbmcaddon.Addon(ID).getAddonInfo("path"))
PROFILE = xbmcvfs.translatePath(xbmcaddon.Addon(ID).getAddonInfo("profile"))


class Settings:
    pass


def program():
    return os.path.join(HOME, "resources", "bin", "bt")


def read():
    a = xbmcaddon.Addon(ID)
    s = Settings()
    s.quality = a.getSettingInt("quality")
    s.portuguese = a.getSettingBool("portuguese")
    s.subtitles = a.getSettingBool("subtitles")
    s.goes_on = a.getSettingBool("goes_on")
    s.at_start = a.getSettingBool("at_start")
    s.room = a.getSettingInt("room") * 1000 ** 3
    s.upload_kb = a.getSettingInt("upload_kb")
    s.films = xbmcvfs.translatePath(a.getSetting("folder") or "") or os.path.join(PROFILE, "films")
    s.addons = [b for b in (stremio.base_of(a.getSetting("addon%d" % n)) for n in (1, 2, 3)) if b]
    return s
