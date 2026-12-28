"""The first start: once LibreELEC's own questions (Wi-Fi, name) are answered, turns Bloodstream on. Then it removes itself."""
import glob
import json
import os
import re
import socket
import sqlite3
import time

WIZARD = "/storage/.kodi/userdata/addon_data/service.libreelec.settings/oe_settings.xml"

DATABASES = "/storage/.kodi/userdata/Database/Addons*.db"
UPDATES = "repository.bloodstream-tigre"


def kodi(method, **params):
    with socket.create_connection(("127.0.0.1", 9090), 5) as s:
        s.settimeout(10)
        s.sendall(json.dumps({"jsonrpc": "2.0", "id": 7, "method": method, "params": params}).encode())
        text, read = "", json.JSONDecoder()
        while True:
            text += s.recv(65536).decode()
            while text:
                try:
                    said, end = read.raw_decode(text)
                except ValueError:
                    break
                text = text[end:].lstrip()
                # Kodi also tells what happens meanwhile.
                if said.get("id") == 7:
                    return said.get("result")


def wizard_done():
    try:
        with open(WIZARD, encoding="utf-8") as f:
            return "wizard_completed" in f.read()
    except OSError:
        return False


def updates_itself():
    """Kodi only updates an add-on whose repository it knows, and it does not for one that the card brought. It has no other way to be
    told. It reads this when it starts, so it counts from the next time on."""
    newest = max(glob.glob(DATABASES), key=lambda path: int(re.search(r"(\d+)\.db$", path).group(1)))
    with sqlite3.connect(newest, timeout=20) as db:
        return db.execute("UPDATE installed SET origin = ? WHERE addonID = 'script.bloodstream'", (UPDATES,)).rowcount == 1


def main():
    while not wizard_done():
        time.sleep(2)
    while True:
        try:
            if kodi("JSONRPC.Ping") == "pong":
                break
        except OSError:
            pass
        time.sleep(2)
    for name, value in (("lookandfeel.skincolors", "maroon"), ("locale.timezonecountry", "Brazil"), ("locale.timezone", "America/Sao_Paulo")):
        kodi("Settings.SetSettingValue", setting=name, value=value)
    done = [kodi("Addons.SetAddonEnabled", addonid=one, enabled=True) for one in (UPDATES, "script.bloodstream")]
    if done == ["OK", "OK"] and updates_itself():
        os.remove(__file__)


main()
