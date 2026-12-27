"""Generate the windows and textures of script.calendar.caldav.

Kodi needs every list layout twice (focused and not) and add-on windows cannot use includes, so the XML is
generated: edit this file, not the XML. Only the standard library is needed.

Usage: python tools/calendar_skin.py
"""
import os
import struct
import zlib

ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "script.calendar.caldav", "resources")
SKIN = os.path.join(ROOT, "skins", "Default")

# Names are colours of the Estuary skins, so the calendar follows the colour theme chosen in Kodi.
TILE, TILE_OTHER, PANEL = "8C000000", "40000000", "8C000000"
TEXT, SOFT, FAINT, ACCENT, DARK = "white", "grey", "70FFFFFF", "button_focus", "FF1A2123"

CELL_W, CELL_H, GRID_X, GRID_Y = 180, 140, 50, 176
AGENDA_X, AGENDA_W, ROW_H = 1350, 520, 104


# --- textures ---

def png(path, size, inside):
    """White RGBA picture; inside(x, y) says whether a point is covered (4x4 samples per pixel)."""
    rows = b""
    for y in range(size):
        rows += b"\0"
        for x in range(size):
            hits = sum(inside(x + (i + .5) / 4, y + (j + .5) / 4) for i in range(4) for j in range(4))
            rows += b"\xff\xff\xff" + bytes([hits * 255 // 16])

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b""))


def rounded(size, radius):
    def inside(x, y):
        dx = max(radius - x, 0, x - (size - radius))
        dy = max(radius - y, 0, y - (size - radius))
        return dx * dx + dy * dy <= radius * radius
    return inside


# --- controls ---

def visible(condition):
    return "<visible>%s</visible>" % condition if condition else ""


def image(x, y, w, h, texture, color, border=0, when=""):
    return ('<control type="image"><left>%d</left><top>%d</top><width>%d</width><height>%d</height>'
            '<texture%s>%s</texture><colordiffuse>%s</colordiffuse>%s</control>'
            % (x, y, w, h, ' border="%d"' % border if border else "", texture, color, visible(when)))


def label(x, y, w, h, text, font="font12", color=TEXT, align="left", when="", scroll=False):
    return ('<control type="label"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>%s</font>'
            '<textcolor>%s</textcolor><align>%s</align><aligny>center</aligny><scroll>%s</scroll>'
            '<label>%s</label>%s</control>'
            % (x, y, w, h, font, color, align, "true" if scroll else "false", text, visible(when)))


def prop(name):
    return "$INFO[ListItem.Property(%s)]" % name


def has(name):
    return "!String.IsEmpty(ListItem.Property(%s))" % name


def lacks(name):
    return "String.IsEmpty(ListItem.Property(%s))" % name


def day_cell(w, cell_w, cell_h, chip_h, selected, focused, texture=lambda name: name):
    """selected: condition of the marked day ("" = the focused layout only); focused: do the keys go to the grid?"""
    h = cell_h - 6
    title_w = w - 26

    def layout(is_focused):
        mark = selected if selected else ("" if is_focused else None)
        out = [image(0, 0, w, h, texture("white.png"), TILE, when=lacks("other")),
               image(0, 0, w, h, texture("white.png"), TILE_OTHER, when=has("other"))]
        if mark is not None:
            join = mark + " + " if mark else ""
            out += [image(0, 0, w, h, texture("white.png"), ACCENT, when=join + focused),
                    image(0, 0, w, h, texture("white.png"), "40FFFFFF", when=join + "!" + focused)]
        out += [
            image(5, 3, 36, 36, texture("dot.png"), TEXT, when=has("today")),
            label(3, 3, 40, 36, prop("day"), "font12", DARK, "center", has("today")),
            label(3, 3, 40, 36, prop("day"), "font12", TEXT, "center", lacks("today") + " + " + lacks("other")),
            label(3, 3, 40, 36, prop("day"), "font12", FAINT, "center", lacks("today") + " + " + has("other")),
            label(w - 58, 3, 50, 36, prop("more"), "font10", TEXT, "right"),
        ]
        for i in range(3):
            y = 42 + i * (chip_h + 3)
            shown = has("t%d" % i)
            out += [image(4, y, w - 8, chip_h, texture("white.png"), "66000000", when=shown),
                    image(4, y, w - 8, chip_h, texture("white.png"), prop("b%d" % i), when=shown),
                    image(4, y, 5, chip_h, texture("white.png"), prop("c%d" % i), when=shown),
                    label(14, y, title_w + 6, chip_h, prop("t%d" % i), "font10", TEXT, when=lacks("other")),
                    label(14, y, title_w + 6, chip_h, prop("t%d" % i), "font10", SOFT, when=has("other"))]
        tag = "focusedlayout" if is_focused else "itemlayout"
        return '<%s width="%d" height="%d">\n%s\n</%s>\n' % (tag, cell_w, cell_h, "\n".join(out), tag)
    return layout(False) + layout(True)


def agenda_row(focused):
    w, h = AGENDA_W - 28, ROW_H - 8
    x = 92
    out = [label(0, 10, 84, 30, prop("weekday"), "font10", SOFT, "center"),
           label(0, 42, 84, 34, prop("date"), "font10", TEXT, "center"),
           image(x, 0, w - x, h, "white.png", "40000000")]
    if focused:
        out.append(image(x, 0, w - x, h, "white.png", ACCENT, when="Control.HasFocus(60)"))
    out += [image(x, 0, 7, h, "white.png", prop("color")),
            label(x + 24, 12, w - x - 36, 36, "$INFO[ListItem.Label]", "font12", TEXT, scroll=focused),
            label(x + 24, 48, w - x - 36, 32, prop("info"), "font10", SOFT, scroll=focused,
                  when="!Control.HasFocus(60)" if focused else "")]
    if focused:
        out.append(label(x + 24, 48, w - x - 36, 32, prop("info"), "font10", TEXT, scroll=True,
                         when="Control.HasFocus(60)"))
    tag = "focusedlayout" if focused else "itemlayout"
    return '<%s width="%d" height="%d">\n%s\n</%s>\n' % (tag, w, ROW_H, "\n".join(out), tag)


def main_window():
    win = "$INFO[Window.Property(%s)]"
    out = [
        image(0, 0, 1920, 1080, "white.png", "FF101416"),  # seen only in skins without DefaultBackground
        "<include>DefaultBackground</include>",
        label(GRID_X + 4, 36, 1000, 70, "[B]%s[/B]  %s" % (win % "month", win % "year"), "font45_title"),
        label(560, 40, 744, 64, win % "status", "font10", SOFT, "right"),
    ]
    out += [label(GRID_X + i * CELL_W, 126, CELL_W - 6, 40, win % ("wd%d" % i), "font12",
                  TEXT if i < 5 else SOFT, "center") for i in range(7)]
    out.append('<control type="panel" id="50"><left>%d</left><top>%d</top><width>%d</width><height>%d</height>'
               '<onup>100</onup><ondown>100</ondown><onleft>100</onleft><onright>100</onright>'
               '<scrolltime>0</scrolltime>\n%s</control>'
               % (GRID_X, GRID_Y, 7 * CELL_W, 6 * CELL_H,
                  day_cell(CELL_W - 6, CELL_W, CELL_H, 27, has("selected"), "Control.HasFocus(100)")))
    out += [
        image(AGENDA_X, 30, AGENDA_W, 980, "white.png", PANEL),
        label(AGENDA_X + 20, 42, AGENDA_W - 40, 50, win % "heading", "font32_title"),
        label(AGENDA_X + 20, 90, AGENDA_W - 40, 36, win % "relative", "font12", SOFT),
        '<control type="list" id="60"><left>%d</left><top>150</top><width>%d</width><height>%d</height>'
        '<onleft>100</onleft><onright>noop</onright><onup>noop</onup><ondown>noop</ondown>'
        '<orientation>vertical</orientation><scrolltime tween="cubic" easing="out">200</scrolltime>\n%s%s</control>'
        % (AGENDA_X + 14, AGENDA_W - 28, 8 * ROW_H, agenda_row(False), agenda_row(True)),
        # invisible: only takes the keys, the script moves the selected day. Kodi opens the menu at its position.
        '<control type="button" id="100"><left>680</left><top>420</top><width>1</width><height>1</height><label></label>'
        '<texturefocus>-</texturefocus><texturenofocus>-</texturenofocus>'
        '<onup>noop</onup><ondown>noop</ondown><onleft>noop</onleft><onright>noop</onright></control>',
        label(GRID_X + 4, 1026, 1250, 40, "$ADDON[script.calendar.caldav 30030]", "font10", SOFT,
              when="!Control.HasFocus(60)"),
        label(GRID_X + 4, 1026, 1250, 40, "$ADDON[script.calendar.caldav 30031]", "font10", SOFT,
              when="Control.HasFocus(60)"),
    ]
    return window(out, "window", '<animation effect="fade" start="0" end="100" time="200">WindowOpen</animation>')


def detail_window():
    win = "$INFO[Window.Property(%s)]"
    no_text = "String.IsEmpty(Window.Property(description))"
    x, y, w, h = 460, 230, 1000, 620
    small = 290  # card without a description
    out = [image(0, 0, 1920, 1080, "white.png", "B0000000")]
    for height, when in ((h, "!" + no_text), (small, no_text)):
        out += [image(x, y, w, height, "white.png", DARK, when=when),
                image(x, y, w, height, "white.png", "dialog_tint", when=when),
                label(x + 40, y + height - 56, w - 80, 40, win % "calendar", "font10", SOFT, when=when)]
    out += [
        image(x, y, w, 72, "white.png", ACCENT),  # title bar of Estuary dialogs
        image(x, y, 10, 72, "white.png", win % "color"),
        label(x + 40, y + 6, w - 80, 60, win % "title", "font32_title", scroll=True),
        label(x + 40, y + 96, w - 80, 44, win % "when", "font13", scroll=True),
        label(x + 40, y + 146, w - 80, 40, win % "location", "font12", SOFT, scroll=True),
        '<control type="textbox"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>font12</font>'
        '<textcolor>white</textcolor><label>%s</label>'
        '<autoscroll delay="6000" time="2500" repeat="8000">true</autoscroll></control>'
        % (x + 40, y + 206, w - 80, h - 276, win % "description"),
    ]
    return window(out, "dialog", '<animation effect="fade" start="0" end="100" time="150">WindowOpen</animation>'
                                 '<animation effect="fade" start="100" end="0" time="100">WindowClose</animation>')


def home_panel():
    """Include for Home.xml of Estuary MOD V2, positioned like its own widgets. home_menu.py installs it."""
    mine = "special://home/addons/script.calendar.caldav/resources/skins/Default/media/"
    home, cell = "$INFO[Window(home).Property(CalendarCaldav.%s)]", "$INFO[Container(24900).ListItem.Property(%s)]"
    cell_w, cell_h, left, top = 128, 132, 58, 196  # the skin darkens the top of the screen
    in_grid = "Control.HasFocus(24900)"
    move = ("[Control.HasFocus(9000) | ControlGroup(700).HasFocus] + Skin.HasSetting(HideMainMenuWithWidgets) + "
            "%sSkin.HasSetting(MinimizeMainMenu)")
    out = ['<animation effect="slide" end="%d,0" time="300" tween="sine" easing="inout" condition="%s">Conditional'
           '</animation>' % (end, move % no) for end, no in ((502, "!"), (135, ""))]
    out += [
        '<visible>String.IsEqual(Container(9000).ListItem.Property(widget),CalendarCaldavWidget)</visible>',
        '<include content="Visible_Right_Delayed_Home"><param name="id" value="CalendarCaldavWidget"/></include>',
        label(left, 106, 800, 50, "[B]%s[/B]  %s" % (home % "month", home % "year"), "font30_title"),
    ]
    out += [label(left + i * cell_w, 156, cell_w - 5, 36, home % ("wd%d" % i), "font12", TEXT if i < 5 else SOFT,
                  "center") for i in range(7)]
    month = "RunScript(script.calendar.caldav,month=%d)"
    out.append(
        '<control type="panel" id="24900"><left>%d</left><top>%d</top><width>%d</width><height>%d</height>'
        '<onleft>ClearProperty(CalendarCaldav.Offset,home)</onleft><onleft>SetFocus(9000)</onleft>'
        '<onright>noop</onright><onup>%s</onup><ondown>%s</ondown>'
        '<onback>ClearProperty(CalendarCaldav.Offset,home)</onback><onback>SetFocus(9000)</onback>'
        '<onclick>RunScript(script.calendar.caldav,date=$INFO[Container(24900).ListItem.Property(date)])</onclick>'
        '<scrolltime>0</scrolltime>\n%s'
        '<content>plugin://script.calendar.caldav/?offset=$INFO[Window(home).Property(CalendarCaldav.Offset)]'
        '&amp;hour=$INFO[System.Time(hh)]&amp;saved=$INFO[Window(home).Property(CalendarCaldav.Saved)]</content>'
        '</control>'
        % (left, top, 7 * cell_w, 6 * cell_h, month % -1, month % 1,
           day_cell(cell_w - 5, cell_w, cell_h, 25, "", in_grid, lambda name: mine + name)))
    x, w = left + 7 * cell_w + 14, 440
    out.append(image(x, 156, w, 6 * cell_h + 34, mine + "white.png", PANEL))
    for source, when in ((home, "!" + in_grid), (cell, in_grid)):  # the menu has the focus: from today on
        out += ['<control type="group">', visible(when),
                label(x + 18, 162, w - 36, 44, source % "heading", "font25_title"),
                label(x + 18, 202, w - 36, 34, source % "relative", "font10", SOFT)]
        for i in range(8):
            y = 246 + i * 87
            out += [image(x + 10, y, w - 20, 80, mine + "white.png", "40000000",
                          when="!String.IsEmpty(%s)" % (source % ("a%dt" % i))[6:-1]),
                    image(x + 10, y, 7, 80, mine + "white.png", source % ("a%dc" % i)),
                    label(x + 30, y + 6, w - 52, 38, source % ("a%dt" % i), "font12"),
                    label(x + 30, y + 42, w - 52, 32, source % ("a%di" % i), "font10", SOFT)]
        out.append("</control>")
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Installed by script.calendar.caldav, generated by its '
            'tools/calendar_skin.py -->\n<includes>\n<include name="CalendarCaldavWidget">\n'
            '<control type="group" id="24000">\n%s\n</control>\n</include>\n</includes>\n' % "\n".join(out))


def window(controls, kind, animations):
    default = '<defaultcontrol always="false">100</defaultcontrol>' if kind == "window" else ""
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Generated by tools/calendar_skin.py -->\n<window>\n%s%s\n'
            '<controls>\n%s\n</controls>\n</window>\n' % (default, animations, "\n".join(controls)))


def icon(path):
    """Calendar page with a highlighted day, 256 px."""
    size, page = 256, rounded(256, 52)
    head = 78
    dots = [(58 + 47 * c, 122 + 45 * r) for r in range(3) for c in range(4)]
    rows = b""
    for y in range(size):
        rows += b"\0"
        for x in range(size):
            total = [0, 0, 0, 0]
            for i in range(3):
                for j in range(3):
                    px, py = x + (i + .5) / 3, y + (j + .5) / 3
                    if not page(px, py):
                        continue
                    color = (79, 163, 255) if py < head else (26, 32, 41)
                    for n, (cx, cy) in enumerate(dots):
                        radius = 19 if n == 6 else 11
                        if (px - cx) ** 2 + (py - cy) ** 2 <= radius ** 2:
                            color = (79, 163, 255) if n == 6 else (154, 165, 177)
                    total = [a + b for a, b in zip(total, color + (1,))]
            n = total[3]
            rows += bytes([t // n for t in total[:3]] + [n * 255 // 9]) if n else b"\0\0\0\0"

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b""))


def menu_icon(x, y):
    """White calendar for the main menu, 96 px with a margin like the icons of the skin."""
    x, y = (x - 48) / .68 + 48, (y - 48) / .68 + 48

    def box(left, top, right, bottom):
        return left <= x <= right and top <= y <= bottom
    if box(28, 10, 34, 26) or box(62, 10, 68, 26):
        return True
    if not box(14, 18, 82, 84):
        return False
    return not box(20, 38, 76, 78) or any(box(cx, cy, cx + 9, cy + 9) for cx in (28, 43, 58) for cy in (45, 61))


def main():
    media, xml = os.path.join(SKIN, "media"), os.path.join(SKIN, "1080i")
    os.makedirs(media, exist_ok=True)
    os.makedirs(xml, exist_ok=True)
    png(os.path.join(media, "white.png"), 8, lambda x, y: True)
    png(os.path.join(media, "dot.png"), 64, rounded(64, 32))
    icon(os.path.join(ROOT, "icon.png"))
    png(os.path.join(ROOT, "menu.png"), 96, menu_icon)
    home = os.path.join(ROOT, "skins", "home")
    os.makedirs(home, exist_ok=True)
    with open(os.path.join(home, "Includes_CalendarCaldav.xml"), "w", encoding="utf-8", newline="\n") as f:
        f.write(home_panel())
    for name, text in (("script-calendar-main.xml", main_window()), ("script-calendar-detail.xml", detail_window())):
        with open(os.path.join(xml, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)


if __name__ == "__main__":
    main()
