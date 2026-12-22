# -*- coding: utf-8 -*-
#!/usr/bin/python

from errno import ENOENT
import gettext
import os
import shutil

from Components.ActionMap import ActionMap
from Components.Label import Label
from Components.MenuList import MenuList

try:
    from enigma import eLabel, getDesktop
except ImportError:
    eLabel = None
    getDesktop = None

try:
    from Screens.Screen import Screen
except ImportError:
    Screen = object

from Tools.Directories import fileExists

try:
    from ..version import PLUGIN_VERSION
except (ImportError, ValueError):
    import sys as _sys
    _parent = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if _parent not in _sys.path:
        _sys.path.insert(0, _parent)
    from version import PLUGIN_VERSION

try:
    from ..compiler import detect_image
except Exception:
    def detect_image():
        return "openatv"

try:
    from .. import _
except Exception:
    _ = gettext.gettext

DEFAULT_MODULE_NAME = __name__.split(".")[-1]

# by lululla

pname = _("File Commander - Addon")
pdesc = _("play/show Files")
pversion = "1.0-r3"


def _is_wqhd_screen():
    try:
        if getDesktop is not None:
            w = getDesktop(0).size().width()
            if w:
                return w >= 2560
    except Exception:
        pass
    try:
        from ..api_config import cfg
        return bool(cfg and getattr(cfg.Resolution, "value", "FHD") == "WQHD")
    except Exception:
        return False


def _get_scrollbar_attrs():
    try:
        if detect_image() in ("openpli", "openbh", "openvix"):
            return 'scrollbarSliderForegroundColor="#FF6D00" scrollbarSliderBorderColor="#1a222c" scrollbarSliderBorderWidth="1"'
    except Exception:
        pass
    return 'scrollbarForegroundColor="#FF6D00" scrollbarBorderColor="#1a222c" scrollbarBorderWidth="1"'


def _get_padding_attr(x, y):
    try:
        if detect_image() in ("openpli", "openbh", "openvix"):
            return 'textOffset="%d,%d"' % (x, y)
    except Exception:
        pass
    return 'padding="%d,%d"' % (x, y)


def _render_pill_button(widget_name, x, y, w, bar_color, is_wqhd=False):
    h = 64 if is_wqhd else 48
    bar_h = 8 if is_wqhd else 6
    text_h = h - bar_h - 2
    pill_rad = 10 if is_wqhd else 8
    bar_rad = 4 if is_wqhd else 3
    fsize = 28 if is_wqhd else 22
    bar_y = y + h - bar_h
    return (
        '<eLabel position="%d,%d" size="%d,%d" backgroundColor="#1A222C" cornerRadius="%d" zPosition="1" />\n'
        '<eLabel position="%d,%d" size="%d,%d" backgroundColor="%s" cornerRadius="%d" zPosition="2" />\n'
        '<widget name="%s" position="%d,%d" size="%d,%d" font="Regular;%d" halign="center" valign="center" foregroundColor="#FFFFFF" transparent="1" zPosition="3" />'
        % (
            x, y, w, h, pill_rad,
            x, bar_y, w, bar_h, bar_color, bar_rad,
            widget_name, x, y, w, text_h, fsize,
        )
    )


def get_file_commander_skin(is_wqhd=False):
    if is_wqhd:
        return """
<screen name="File_Commander" position="center,center" size="2400,1227" title="Aglare File Commander v%(version)s" backgroundColor="#0e141c" flags="wfNoBorder">
    <eLabel position="0,0" size="2400,7" backgroundColor="#FF6D00" zPosition="10" />
    <eLabel position="35,35" size="2330,1157" backgroundColor="#131922" cornerRadius="16" zPosition="1" />
    <widget name="list_head" position="60,55" size="2280,55" font="Regular;34" foregroundColor="#FF6D00" transparent="1" valign="center" zPosition="2" />
    <widget name="filedata" position="60,125" size="2280,960" itemHeight="56" font="Regular;32" %(padding)s enableWrapAround="1" scrollbarMode="showOnDemand" %(scrollbar)s scrollbarWidth="13" transparent="1" zPosition="2" />
    <eLabel position="60,1100" size="2280,2" backgroundColor="#222b35" zPosition="2" />
    %(btn_red)s
    %(btn_green)s
    %(btn_yellow)s
    %(btn_blue)s
</screen>""" % {
            "version": PLUGIN_VERSION,
            "padding": _get_padding_attr(16, 6),
            "scrollbar": _get_scrollbar_attrs(),
            "btn_red": _render_pill_button("key_red", 60, 1118, 360, "#E53935", True),
            "btn_green": _render_pill_button("key_green", 460, 1118, 360, "#43A047", True),
            "btn_yellow": _render_pill_button("key_yellow", 860, 1118, 360, "#FDD835", True),
            "btn_blue": _render_pill_button("key_blue", 1260, 1118, 360, "#1E88E5", True),
        }

    return """
<screen name="File_Commander" position="center,center" size="1800,920" title="Aglare File Commander v%(version)s" backgroundColor="#0e141c" flags="wfNoBorder">
    <eLabel position="0,0" size="1800,5" backgroundColor="#FF6D00" zPosition="10" />
    <eLabel position="25,25" size="1750,870" backgroundColor="#131922" cornerRadius="12" zPosition="1" />
    <widget name="list_head" position="45,42" size="1710,42" font="Regular;26" foregroundColor="#FF6D00" transparent="1" valign="center" zPosition="2" />
    <widget name="filedata" position="45,94" size="1710,720" itemHeight="42" font="Regular;24" %(padding)s enableWrapAround="1" scrollbarMode="showOnDemand" %(scrollbar)s scrollbarWidth="10" transparent="1" zPosition="2" />
    <eLabel position="45,825" size="1710,2" backgroundColor="#222b35" zPosition="2" />
    %(btn_red)s
    %(btn_green)s
    %(btn_yellow)s
    %(btn_blue)s
</screen>""" % {
        "version": PLUGIN_VERSION,
        "padding": _get_padding_attr(12, 4),
        "scrollbar": _get_scrollbar_attrs(),
        "btn_red": _render_pill_button("key_red", 45, 838, 270, "#E53935", False),
        "btn_green": _render_pill_button("key_green", 345, 838, 270, "#43A047", False),
        "btn_yellow": _render_pill_button("key_yellow", 645, 838, 270, "#FDD835", False),
        "btn_blue": _render_pill_button("key_blue", 945, 838, 270, "#1E88E5", False),
    }


def getTextBoundarySize(instance, font, targetSize, text):
    if eLabel is not None:
        return eLabel.calculateTextSize(font, text, targetSize)
    return targetSize


def fileReadLines(filename, default=None, source=DEFAULT_MODULE_NAME, debug=False):
    lines = None
    try:
        with open(filename, "r", encoding="utf-8", errors="ignore") as fd:
            lines = fd.read().splitlines()
    except OSError as err:
        if err.errno != ENOENT:
            print(
                "[%s] Error %d: Unable to read lines from file '%s'! (%s)"
                % (source, err.errno, filename, err.strerror)
            )
        lines = default
    return lines


class File_Commander(Screen):
    skin = get_file_commander_skin(False)

    def __init__(self, session, file):
        self._is_wqhd = _is_wqhd_screen()
        self.skin = get_file_commander_skin(self._is_wqhd)
        Screen.__init__(self, session)
        self.session = session
        self.file_name = file
        self.newtitle = "Aglare File Commander v%s" % PLUGIN_VERSION
        self.list = []
        self["filedata"] = MenuList(self.list)
        self["actions"] = ActionMap(
            ["WizardActions", "SetupActions", "ColorActions", "DirectionActions"],
            {
                "ok": self.edit_Line,
                "green": self.SaveFile,
                "back": self.exitEditor,
                "cancel": self.exitEditor,
                "red": self.exitEditor,
                "yellow": self.del_Line,
                "blue": self.ins_Line,
            },
            -1,
        )
        self["list_head"] = Label(self.file_name or "")
        self["key_red"] = Label(_("Exit"))
        self["key_green"] = Label(_("Save"))
        self["key_yellow"] = Label(_("Del Line"))
        self["key_blue"] = Label(_("Ins Line"))
        self.selLine = None
        self.oldLine = None
        self.isChanged = False
        self.GetFileData(file)
        if hasattr(self, "setTitle"):
            self.setTitle(self.newtitle)

    def exitEditor(self):
        self.close()

    def GetFileData(self, fx):
        self.list = []
        lines = fileReadLines(fx) if fx else None
        if lines:
            for idx, line in enumerate(lines):
                self.list.append("%s: %s" % (str(idx + 1).zfill(4), line))
        self["filedata"].setList(self.list)
        self["list_head"].setText(fx or "")

    def posStart(self):
        if self.list:
            self.selLine = 0
            self["filedata"].moveToIndex(0)

    def posEnd(self):
        if self.list:
            self.selLine = len(self.list) - 1
            self["filedata"].moveToIndex(self.selLine)

    def edit_Line(self):
        self.selLine = self["filedata"].getSelectionIndex()
        if self.selLine is not None and 0 <= self.selLine < len(self.list):
            raw = self.list[self.selLine]
            if isinstance(raw, tuple):
                raw = raw[0]
            current_line = str(raw).partition(": ")[2]
            try:
                from ..AglareTVKeyboard import AglareTVKeyboard as VirtualKeyBoard
            except ImportError:
                from Screens.VirtualKeyBoard import VirtualKeyBoard

            self.session.openWithCallback(
                self.VirtualKeyBoardCallback,
                VirtualKeyBoard,
                title=_("Edit Line"),
                text=current_line,
            )

    def VirtualKeyBoardCallback(self, callback=None):
        if callback is not None and self.selLine is not None and 0 <= self.selLine < len(self.list):
            self.list[self.selLine] = "%s: %s" % (str(self.selLine + 1).zfill(4), callback)
            self.isChanged = True
            self.refreshList(keep_index=self.selLine)

    def del_Line(self):
        self.selLine = self["filedata"].getSelectionIndex()
        if self.selLine is not None and 0 <= self.selLine < len(self.list):
            del self.list[self.selLine]
            self.isChanged = True
            next_idx = min(self.selLine, len(self.list) - 1) if self.list else 0
            self.refreshList(keep_index=next_idx)

    def ins_Line(self):
        idx = self["filedata"].getSelectionIndex()
        if idx is None or idx < 0 or idx > len(self.list):
            idx = 0
        self.selLine = idx
        self.list.insert(idx, "0000: ")
        self.isChanged = True
        self.refreshList(keep_index=idx)

    def refreshList(self, keep_index=None):
        new_list = []
        for idx, entry in enumerate(self.list):
            if isinstance(entry, tuple):
                entry = entry[0]
            body = str(entry).partition(": ")[2].rstrip("\r\n")
            new_list.append("%s: %s" % (str(idx + 1).zfill(4), body))
        self.list = new_list
        self["filedata"].setList(self.list)
        if keep_index is not None and self.list and hasattr(self["filedata"], "moveToIndex"):
            clamped = max(0, min(keep_index, len(self.list) - 1))
            self["filedata"].moveToIndex(clamped)

    def SaveFile(self):
        try:
            if self.file_name and fileExists(self.file_name):
                shutil.copy2(self.file_name, self.file_name + ".bak")

            if self.file_name:
                parent_dir = os.path.dirname(self.file_name)
                if parent_dir and not os.path.exists(parent_dir):
                    os.makedirs(parent_dir, exist_ok=True)
                with open(self.file_name, "w", encoding="utf-8") as eFile:
                    for x in self.list:
                        if isinstance(x, tuple):
                            x = x[0]
                        body = str(x).partition(": ")[2]
                        eFile.write(body + "\n")
        except OSError as e:
            print("[File_Commander] Error saving file: %s" % e)
        self.close()
