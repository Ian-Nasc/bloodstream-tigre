#!/usr/bin/env python3
"""Writes the windows of the add-on. Kodi has no way to say a thing once in an add-on's window, and six rows of posters look the same."""
import os

OUT = os.path.join(os.path.dirname(__file__), "../addon/script.bloodstream/resources/skins/Default/1080i")
# Bloodstream's own colors: app/view/theme.blood
BACK, CARD, LIFTED = "FF0F080A", "FF1A1113", "FF261B1C"
TEXT, SOFT, FAINT, BRIGHT, HOT = "FFFFF1EA", "FFCBB0AA", "FF9C807B", "FFFF4057", "FF9C2139"
LEFT = 96
ROWS = range(51, 57)
# A row stops at its ends. Kodi would go on at the other one.
ACROSS = "<orientation>horizontal</orientation><onleft>noop</onleft><onright>noop</onright>"


def image(x, y, w, h, texture, color="", more="", diffuse=""):
    c = ' colordiffuse="%s"' % color if color else ""
    d = ' diffuse="%s"' % diffuse if diffuse else ""
    return '<control type="image"><left>%s</left><top>%s</top><width>%s</width><height>%s</height><texture%s%s>%s</texture>%s</control>' % (x, y, w, h, c, d, texture, more)


def label(x, y, w, h, text, font="font13", color=TEXT, more="", id=""):
    return ('<control type="label"%s><left>%s</left><top>%s</top><width>%s</width><height>%s</height><font>%s</font><textcolor>%s</textcolor>'
            '<aligny>center</aligny><label>%s</label>%s</control>') % (id and ' id="%s"' % id, x, y, w, h, font, color, text, more)


def box(x, y, w, h, text, font="font13", color=SOFT):
    return ('<control type="textbox"><left>%s</left><top>%s</top><width>%s</width><height>%s</height><font>%s</font><textcolor>%s</textcolor>'
            '<label>%s</label></control>') % (x, y, w, h, font, color, text)


def backdrop(whole=False):
    """The picture of the title, and shade where words stand. Shade is a picture too: the chip of the box draws that for next to nothing."""
    if whole:
        return (image(0, 0, 1920, 1080, "$INFO[Window.Property(back)]", more="<aspectratio>scale</aspectratio><fadetime>250</fadetime>")
                + image(0, 0, 1500, 1080, "fade_left.png", BACK) + image(0, 380, 1920, 700, "fade_up.png", BACK))
    return (image(0, 0, 1920, 1080, "white.png", BACK)
            + image(480, 0, 1440, 640, "$INFO[Window.Property(back)]", more="<aspectratio>scale</aspectratio><fadetime>250</fadetime>")
            + image(480, 0, 960, 640, "fade_left.png", BACK) + image(480, 200, 1440, 442, "fade_up.png", BACK))


def heading(plot):
    title = "Window.Property(logo)"
    return (image(LEFT, 84, 620, 150, "$INFO[Window.Property(logo)]", more='<aspectratio align="left" aligny="bottom">keep</aspectratio>')
            + label(LEFT, 150, 1100, 84, "$INFO[Window.Property(title)]", "font52_title", more="<visible>String.IsEmpty(%s)</visible>" % title)
            + label(LEFT, 252, 1100, 40, "$INFO[Window.Property(facts)]", "font13", SOFT)
            + box(LEFT, 304, 900, plot, "$INFO[Window.Property(plot)]", "font13", TEXT))


def nine(control):
    """Keeps the corners as they are, and stretches only what is between them."""
    return control.replace("<texture ", '<texture border="12" ')


def ring(x, y, w, h, id):
    """Around what is picked, and only in the list where the remote is: each list has something that is picked."""
    return nine(image(x, y, w, h, "ring.png", BRIGHT, "<visible>Control.HasFocus(%d)</visible>" % id))


def poster(focused, id=0):
    """One title. What is picked grows a little and gets an edge, so that it is found from the sofa."""
    grow = '<animation effect="zoom" start="100" end="106" time="140" tween="cubic" easing="out" center="108,162" condition="Control.HasFocus(%d)">Focus</animation>' % id if focused else ""
    edge = ring(4, 8, 208, 308, id) if focused else ""
    return ('<control type="group">%s' % grow
            + image(8, 12, 200, 300, "white.png", CARD, diffuse="poster_mask.png")
            + box(24, 96, 168, 96, "$INFO[ListItem.Label]", "font10", SOFT).replace("<label>", "<align>center</align><label>")
            + label(24, 200, 168, 32, "$INFO[ListItem.Label2]", "font10", FAINT, "<align>center</align>")
            + image(8, 12, 200, 300, "$INFO[ListItem.Art(poster)]", more="<aspectratio>scale</aspectratio>") + image(8, 12, 200, 300, "poster_corners.png", BACK)
            + '<control type="group"><visible>!String.IsEmpty(ListItem.Property(share))</visible>'
            + image(20, 292, 176, 6, "white.png", "B0000000")
            + '<control type="progress"><left>20</left><top>292</top><width>176</width><height>6</height><texturebg/><lefttexture/><righttexture/><overlaytexture/>'
              '<midtexture colordiffuse="%s">white.png</midtexture><info>ListItem.PercentPlayed</info></control></control>' % BRIGHT
            + edge + "</control>")


def cells(kind, id, x, y, w, h, cw, ch, still, picked, nav, more=""):
    return ('<control type="%s" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height>%s<scrolltime tween="cubic" easing="out">180</scrolltime>'
            '<preloaditems>2</preloaditems>%s<itemlayout width="%d" height="%d">%s</itemlayout><focusedlayout width="%d" height="%d">%s</focusedlayout></control>'
            ) % (kind, id, x, y, w, h, nav, more, cw, ch, still, cw, ch, picked)


def button(id, x, y, w, text, nav, main=False):
    return ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%s</width><height>64</height><font>font13</font><align>center</align><aligny>center</aligny>'
            '<textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><textoffsetx>32</textoffsetx>'
            '<texturefocus border="12" colordiffuse="%s">button.png</texturefocus><texturenofocus border="12" colordiffuse="%s">button.png</texturenofocus>'
            '<label>%s</label>%s</control>') % (id, x, y, w, TEXT, "FF0F080A", TEXT, HOT if main else LIFTED, text, nav)


def said(y):
    """What went wrong, or that there is nothing here."""
    return label(LEFT, y, 1500, 50, "$INFO[Window.Property(said)]", "font14", SOFT)


def window(name, first, body, kind="window"):
    text = ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Written by scripts/windows.py. Change it there. -->\n<window%s><defaultcontrol always="false">%s</defaultcontrol>'
            '<coordinates><left>0</left><top>0</top></coordinates><controls>%s</controls></window>\n') % (' type="dialog"' if kind == "dialog" else "", first, body)
    with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
        f.write(text.replace("><control", ">\n<control"))


def ways(id):
    """Up and down from a row, to the nearest one that is there. The first leads up to the buttons."""
    empty = "String.IsEmpty(Window.Property(row%d))"
    out = ""
    for key, others in (("ondown", range(id + 1, ROWS[-1] + 1)), ("onup", range(id - 1, ROWS[0] - 1, -1))):
        between = []
        for other in others:
            out += '<%s condition="%s">%d</%s>' % (key, " + ".join(["!" + empty % other] + between), other, key)
            between.append(empty % other)
        if key == "onup":
            out += '<onup%s>11</onup>' % (' condition="%s"' % " + ".join(between) if between else "")
    return out


def home():
    rows = ""
    for id in ROWS:
        cell = cells("list", id, LEFT - 8, 48, 1920 - LEFT + 8, 324, 224, 324, poster(False), poster(True, id), ACROSS + ways(id))
        rows += ('<control type="group" id="%d"><height>392</height><visible>!String.IsEmpty(Window.Property(row%d))</visible>' % (id + 100, id)
                 + label(LEFT, 0, 1200, 44, "$INFO[Window.Property(row%d)]" % id, "font14", TEXT) + cell + "</control>")
    top = ""
    x = 1920 - LEFT
    for id, text, w in ((13, "Ajustes", 170), (12, "Gêneros", 180), (11, "Buscar", 160)):
        x -= w
        nav = "<onleft>%d</onleft><onright>%d</onright><ondown>50</ondown>" % (max(id - 1, 11), min(id + 1, 13))
        top += button(id, x, 48, w, text, nav)
        x -= 16
    window("bloodstream-home.xml", 50, backdrop() + heading(130) + said(560)
           + '<control type="grouplist" id="50"><left>0</left><top>500</top><width>1920</width><height>580</height><orientation>vertical</orientation>'
             '<itemgap>8</itemgap><scrolltime tween="cubic" easing="out">220</scrolltime><onup>11</onup>' + rows + "</control>" + top)


def title():
    buttons = ('<control type="grouplist" id="20"><left>%d</left><top>500</top><width>1700</width><height>64</height><orientation>horizontal</orientation><itemgap>16</itemgap>'
               '<ondown>30</ondown>' % LEFT
               + button(21, 0, 0, "auto", "$INFO[Window.Property(go)]", "<visible>!String.IsEmpty(Window.Property(go))</visible>", main=True)
               + button(22, 0, 0, "auto", "Do começo", "<visible>!String.IsEmpty(Window.Property(again))</visible>")
               + button(23, 0, 0, "auto", "Escolher versão", "<visible>!String.IsEmpty(Window.Property(go))</visible>") + "</control>")

    def season(focused):
        now = "<visible>!String.IsEmpty(ListItem.Property(now))</visible>"
        line = image(24, 52, 160, 4, "white.png", BRIGHT, now)
        if not focused:
            return line + label(0, 0, 208, 52, "$INFO[ListItem.Label]", "font13", SOFT, "<align>center</align>")
        here, away = "<visible>Control.HasFocus(30)</visible>", "<visible>!Control.HasFocus(30)</visible>"
        return (nine(image(0, 0, 208, 52, "button.png", TEXT, here)) + '<control type="group">' + away + line + "</control>"
                + label(0, 0, 208, 52, "$INFO[ListItem.Label]", "font13", BACK, "<align>center</align>" + here)
                + label(0, 0, 208, 52, "$INFO[ListItem.Label]", "font13", SOFT, "<align>center</align>" + away))

    def episode(focused):
        edge = ring(4, 8, 392, 224, 31) if focused else ""
        return (image(8, 12, 384, 216, "white.png", CARD, diffuse="wide_mask.png")
                + image(8, 12, 384, 216, "$INFO[ListItem.Art(thumb)]", more="<aspectratio>scale</aspectratio>") + image(8, 12, 384, 216, "wide_corners.png", BACK)
                + '<control type="group"><visible>!String.IsEmpty(ListItem.Property(share))</visible>' + image(24, 208, 352, 6, "white.png", "B0000000")
                + '<control type="progress"><left>24</left><top>208</top><width>352</width><height>6</height><texturebg/><lefttexture/><righttexture/><overlaytexture/>'
                  '<midtexture colordiffuse="%s">white.png</midtexture><info>ListItem.PercentPlayed</info></control></control>' % BRIGHT + edge
                + label(8, 240, 384, 40, "$INFO[ListItem.Label]", "font12", TEXT if focused else SOFT)
                + label(8, 276, 384, 34, "$INFO[ListItem.Label2]", "font10", FAINT))

    shows = "<visible>!String.IsEmpty(Window.Property(show))</visible>"
    lists = (cells("list", 30, LEFT, 604, 1824, 60, 224, 60, season(False), season(True), ACROSS + "<onup>20</onup><ondown>31</ondown>", shows)
             + cells("list", 31, LEFT - 8, 684, 1832, 330, 416, 330, episode(False), episode(True), ACROSS + "<onup>30</onup>", shows))
    # A film has nothing below its buttons. So its picture fills the screen, and the words go down to where the eye ends up.
    film = "!String.IsEmpty(Window.Property(film))"
    down = '<animation effect="slide" end="0,400" time="0" condition="%s">Conditional</animation>' % film
    window("bloodstream-title.xml", 20, image(0, 0, 1920, 1080, "white.png", BACK)
           + '<control type="group"><visible>%s</visible>%s</control>' % (film, backdrop(whole=True))
           + '<control type="group"><visible>!%s</visible>%s</control>' % ("[" + film + "]", backdrop())
           + '<control type="group">%s%s%s</control>' % (down, heading(172), buttons) + lists + said(604))


def grid():
    body = (image(0, 0, 1920, 1080, "white.png", BACK) + label(LEFT, 48, 1300, 72, "$INFO[Window.Property(title)]", "font45_title") + said(180)
            + cells("panel", 40, LEFT - 8, 150, 1800, 930, 224, 332, poster(False), poster(True, 40), "<orientation>vertical</orientation><onup>noop</onup><ondown>noop</ondown>"))
    window("bloodstream-grid.xml", 40, body)


def wait():
    bar = ('<control type="progress" id="60"><left>%d</left><top>640</top><width>620</width><height>6</height><texturebg colordiffuse="%s">white.png</texturebg>'
           '<lefttexture/><righttexture/><overlaytexture/><midtexture colordiffuse="%s">white.png</midtexture></control>') % (LEFT, LIFTED, BRIGHT)
    window("bloodstream-wait.xml", 60, image(0, 0, 1920, 1080, "white.png", BACK) + backdrop(whole=True) + image(LEFT, 330, 620, 170, "$INFO[Window.Property(logo)]", more='<aspectratio align="left" aligny="bottom">keep</aspectratio>')
           + label(LEFT, 410, 1400, 90, "$INFO[Window.Property(title)]", "font52_title", more="<visible>String.IsEmpty(Window.Property(logo))</visible>")
           + label(LEFT, 560, 1500, 48, "$INFO[Window.Property(said)]", "font14", TEXT) + bar
           + label(LEFT, 672, 1200, 40, "$INFO[Window.Property(more)]", "font12", FAINT), "dialog")


def ask():
    left, wide = 1080, 840

    def option(focused):
        ink = BACK if focused else TEXT
        one, two = "<visible>String.IsEmpty(ListItem.Label2)</visible>", "<visible>!String.IsEmpty(ListItem.Label2)</visible>"
        run = "<scroll>true</scroll>" if focused else ""
        return (nine(image(0, 4, wide - 128, 80, "button.png", TEXT if focused else LIFTED))
                + label(28, 4, wide - 184, 80, "$INFO[ListItem.Label]", "font13", ink, one)
                + label(28, 10, wide - 184, 38, "$INFO[ListItem.Label]", "font13", ink, two)
                + label(28, 46, wide - 184, 30, "$INFO[ListItem.Label2]", "font10", "FF5A3F3B" if focused else FAINT, run + two))

    lists = ""
    for id, y, h, seen in ((70, 216, 792, "String.IsEmpty(Window.Property(words))"), (71, 456, 528, "!String.IsEmpty(Window.Property(words))")):
        lists += cells("list", id, left + 64, y, wide - 128, h, wide - 128, 88, option(False), option(True), "<orientation>vertical</orientation>", "<visible>%s</visible>" % seen)
    window("bloodstream-ask.xml", 70, '<control type="group"><animation effect="fade" time="160">WindowOpen</animation><animation effect="fade" start="100" end="0" time="120">WindowClose</animation>'
           + image(0, 0, 1920, 1080, "white.png", "B3000000") + "</control>"
           '<control type="group"><animation effect="slide" start="120,0" end="0,0" time="200" tween="cubic" easing="out">WindowOpen</animation>'
           '<animation effect="fade" time="160">WindowOpen</animation><animation effect="fade" start="100" end="0" time="120">WindowClose</animation>'
           + image(left, 0, wide, 1080, "white.png", CARD) + label(left + 64, 104, wide - 128, 72, "$INFO[Window.Property(title)]", "font45_title")
           + box(left + 64, 200, wide - 128, 230, "$INFO[Window.Property(words)]") + lists + "</control>", "dialog")


os.makedirs(OUT, exist_ok=True)
for w in (home, title, grid, wait, ask):
    w()
