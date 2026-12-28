"""The first start: once LibreELEC's own questions (Wi-Fi, name) are answered, turns Bloodstream on. Then it removes itself."""
import json
import os
import socket
import time

WIZARD = "/storage/.kodi/userdata/addon_data/service.libreelec.settings/oe_settings.xml"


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
    done = [kodi("Addons.SetAddonEnabled", addonid=one, enabled=True) for one in ("repository.bloodstream-tigre", "script.bloodstream")]
    if done == ["OK", "OK"]:
        os.remove(__file__)


main()
