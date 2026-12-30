"""Adds the player to the home screen of Estuary MOD V2: an item in the main menu (script.skinshortcuts) and the panel
shown next to it (three lines in the files of the skin). A skin update removes the lines; repair() puts them back.
The same mechanism as in script.calendar.caldav, all can be installed.
The functions starting with an underscore (except _paths) do not need Kodi and are unit-tested."""
import json
import os
import xml.etree.ElementTree as ET

try:
    import xbmc
    import xbmcvfs
except ImportError:  # unit tests
    xbmc = xbmcvfs = None

ADDON_ID = "script.mopidy.melody"
SKIN = "skin.estuary.modv2"
WIDGET = "MelodyWidget"
INCLUDES = "Includes_Melody.xml"
ACTION = "NotifyAll(%s,open)" % ADDON_ID  # to the service: starting a script would cost Kodi 4 MB every time
ICON = "special://home/addons/%s/resources/menu.png" % ADDON_ID
ITEM_ID = "melody"  # skinshortcuts makes it from the label, only for RunScript(...) from the id of the add-on

# (file, the line it goes after, the new line)
LINES = (
    ("Includes.xml", '<include file="Includes_Home.xml" />', '<include file="%s" />' % INCLUDES),
    ("Home.xml", "<include>skinshortcuts-template-PersonalWidgetVariable</include>", "<include>%s</include>" % WIDGET),
    ("Home.xml", '<onright condition="String.IsEqual(Container(9000).ListItem.Property(widget),PersonalWidgetPanel)">'
                 '23000</onright>',
     '<onright condition="String.IsEqual(Container(9000).ListItem.Property(widget),%s)">24953</onright>' % WIDGET),
)


def _read(path):
    with open(path, encoding="utf-8", newline="") as f:
        return f.read()


def _write(path, text):
    ET.fromstring(text.encode("utf-8")) if path.endswith(".xml") else json.loads(text)  # never write a broken file
    with open(path + ".tmp", "w", encoding="utf-8", newline="") as f:
        f.write(text)
    os.replace(path + ".tmp", path)


def _patched(text, after, line):
    """The text with the line added below the given one (once)."""
    if line in text:
        return text
    if text.count(after) != 1:
        raise ValueError("unknown version of the skin: %r found %d times" % (after, text.count(after)))
    start = text.rindex("\n", 0, text.index(after)) + 1
    indent = text[start:text.index(after)]
    end = text.index("\n", start) + 1
    newline = "\r\n" if text[end - 2:end] == "\r\n" else "\n"
    return text[:end] + indent + line + newline + text[end:]


def _unpatched(text, line):
    return "".join(row for row in text.splitlines(True) if row.strip() != line)


def _patch_skin(xml_folder, source, add=True):
    texts = {}
    for name, after, line in LINES:  # everything is prepared first, so a failure changes nothing
        path = os.path.join(xml_folder, name)
        text = texts.get(path) or _read(path)
        texts[path] = _patched(text, after, line) if add else _unpatched(text, line)
    target = os.path.join(xml_folder, INCLUDES)
    if add:
        _write(target, _read(source))
    for path, text in texts.items():
        if text != _read(path):
            _write(path, text)
    if not add and os.path.exists(target):
        os.remove(target)


def _menu_text(text, label, add=True):
    """mainmenu.DATA.xml with or without the item; it goes above the weather, or to the end."""
    root = ET.fromstring(text.encode("utf-8"))
    items = root.findall("shortcut")
    for item in items:
        if item.findtext("action") == ACTION:
            root.remove(item)
    if add:
        item = ET.Element("shortcut")
        for tag, value in (("defaultID", ITEM_ID), ("label", label), ("label2", "Common Shortcut"), ("icon", ICON),
                           ("thumb", None), ("action", ACTION)):
            ET.SubElement(item, tag).text = value
        for child in item:
            child.tail = "\n\t\t"
        item.text, item.tail = "\n\t\t", "\n\t"
        items = root.findall("shortcut")
        position = next((i for i, other in enumerate(items) if other.findtext("defaultID") == "weather"), len(items))
        root.insert(position, item)
    return ET.tostring(root, encoding="unicode")


def _properties_text(text, add=True):
    rows = [row for row in json.loads(text) if not (row[0] == "mainmenu" and row[1] == ITEM_ID)]
    if add:
        rows += [["mainmenu", ITEM_ID, key, value] for key, value in (
            ("widget", WIDGET), ("widgetName", "Melody"), ("widgetPath", WIDGET), ("icon", ICON))]
    return json.dumps(rows, indent=4)


def _paths():
    skin = xbmcvfs.translatePath("special://skin/")
    menu = xbmcvfs.translatePath("special://profile/addon_data/script.skinshortcuts/")
    source = xbmcvfs.translatePath("special://home/addons/%s/resources/skins/home/%s" % (ADDON_ID, INCLUDES))
    return (os.path.join(skin, "xml"), source, os.path.join(menu, "mainmenu.DATA.xml"),
            os.path.join(menu, SKIN + ".properties"))


def supported():
    """Estuary MOD V2 with a saved main menu (the skin saves it when it is edited for the first time)."""
    return xbmc.getSkinDir() == SKIN and all(os.path.isfile(path) for path in _paths()[1:])


def installed():
    return ACTION in _read(_paths()[2])


def install(label):
    xml_folder, source, menu, properties = _paths()
    new_menu, new_properties = _menu_text(_read(menu), label), _properties_text(_read(properties))
    _patch_skin(xml_folder, source)
    _write(properties, new_properties)
    _write(menu, new_menu)


def remove():
    xml_folder, source, menu, properties = _paths()
    _write(menu, _menu_text(_read(menu), "", add=False))
    _write(properties, _properties_text(_read(properties), add=False))
    _patch_skin(xml_folder, source, add=False)


def repair():
    """After an update of the skin or of this add-on: True when the skin was patched again."""
    if not supported() or not installed():
        return False
    xml_folder, source = _paths()[:2]
    target = os.path.join(xml_folder, INCLUDES)
    if os.path.isfile(target) and _read(target) == _read(source) \
            and all(line in _read(os.path.join(xml_folder, name)) for name, _, line in LINES):
        return False
    _patch_skin(xml_folder, source)
    return True
