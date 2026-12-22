#!/usr/bin/python
# -*- coding: utf-8 -*-
from __future__ import absolute_import, print_function
import json
import os
import time

from enigma import (  # type: ignore
    RT_HALIGN_CENTER,
    RT_HALIGN_LEFT,
    RT_VALIGN_CENTER,
    eListboxPythonMultiContent,
    eTimer,
    gFont,
)
from Screens.Screen import Screen
from Components.ActionMap import ActionMap
from Components.Label import Label
from Components.MenuList import MenuList

try:
    from enigma import getDesktop  # type: ignore
except ImportError:
    getDesktop = None

try:
    from Tools.LoadPixmap import LoadPixmap
except ImportError:
    LoadPixmap = None

try:
    from . import _
except (ImportError, ValueError):
    def _(txt):
        return txt

SCALE_FACTOR = 4.0 / 3.0


def is_wqhd():
    """Return True when running at WQHD (2560px+ desktop or WQHD config fallback)."""
    try:
        if getDesktop is not None:
            desk = getDesktop(0)
            if desk:
                return desk.size().width() >= 2560
    except Exception:
        pass
    try:
        from Components.config import config
        return getattr(config.plugins.Aglare.Resolution, "value", "FHD") == "WQHD"
    except Exception:
        return False


def scale_coord(val):
    """Scale an FHD coordinate or dimension by 4/3 when in WQHD mode."""
    return int(round(val * (SCALE_FACTOR if is_wqhd() else 1.0)))


def get_adapted_skin(xml_content):
    """Return XML skin scaled for WQHD via resolution_converter, or FHD unchanged."""
    if not xml_content or not is_wqhd():
        return xml_content
    try:
        from .resolution_converter import convert_xml_to_wqhd
    except (ImportError, ValueError):
        from resolution_converter import convert_xml_to_wqhd
    return convert_xml_to_wqhd(xml_content)


def get_theme_color_hex():
    """Return configured Aglare selection accent color as 24-bit RGB integer."""
    try:
        from Components.config import config
        aglare_cfg = getattr(config.plugins, "Aglare", None)
        aglare_cfg = getattr(config.plugins, "Aglare", None)
        opt = (
            getattr(aglare_cfg, "ChannForegroundColorSelected", None)
            or getattr(aglare_cfg, "ChannForegroundColorSelected", None)
        )
        c = getattr(opt, "value", "") if opt is not None else ""
        if c and c.startswith("#") and len(c) >= 7:
            return int(c[-6:], 16)
    except Exception:
        pass
    return 0xFF6D00  # Default Aglare warm orange accent


# ==============================================================================
# Persistent Recent History (Last 10 Items)
# ==============================================================================
HISTORY_FILE = "/etc/enigma2/aglare_keyboard_history.json"
HISTORY_FILE_FALLBACK = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "aglare_keyboard_history.json"
)
HISTORY_FILE_TMP = "/tmp/aglare_keyboard_history.json"


def _get_history_file_path():
    try:
        if os.path.exists("/etc/enigma2") and os.access("/etc/enigma2", os.W_OK):
            return HISTORY_FILE
    except Exception:
        pass
    try:
        base_dir = os.path.dirname(os.path.abspath(__file__))
        if os.access(base_dir, os.W_OK):
            return HISTORY_FILE_FALLBACK
    except Exception:
        pass
    return HISTORY_FILE_TMP


def load_search_history():
    """Load up to 10 recent keyboard entries from persistent JSON storage."""
    for path in (HISTORY_FILE, HISTORY_FILE_FALLBACK, HISTORY_FILE_TMP):
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, list):
                    return [str(x).strip() for x in data if str(x).strip()][:10]
            except Exception:
                pass
    return []


def save_search_history(history):
    """Persist up to 10 recent keyboard entries to JSON storage."""
    clean = [str(x).strip() for x in history if str(x).strip()][:10]
    path = _get_history_file_path()
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(clean, f, ensure_ascii=False, indent=2)
    except Exception:
        try:
            with open(HISTORY_FILE_TMP, "w", encoding="utf-8") as f:
                json.dump(clean, f, ensure_ascii=False, indent=2)
        except Exception:
            pass


def add_search_history(query):
    """Prepend a unique non-empty query to persistent keyboard history (max 10)."""
    if not query or not str(query).strip():
        return
    q = str(query).strip()
    history = load_search_history()
    history = [x for x in history if x.lower() != q.lower()]
    history.insert(0, q)
    save_search_history(history[:10])


def remove_search_history_item(index):
    """Delete an entry at index from persistent keyboard history."""
    history = load_search_history()
    if 0 <= index < len(history):
        history.pop(index)
        save_search_history(history)


# ==============================================================================
# Keyboard Character Matrices
# ==============================================================================
KEYS_NORMAL = [
    "1", "2", "3", "4", "5", "6", "7", "8", "9", "0", "-", "=",
    "q", "w", "e", "r", "t", "y", "u", "i", "o", "p", "[", "]",
    "a", "s", "d", "f", "g", "h", "j", "k", "l", ";", "'", "\\",
    "`", "z", "x", "c", "v", "b", "n", "m", ",", ".", "/", "@",
    "SHIFT", "SPACE", "CLEAR", "BACK", "EXIT", "OK"
]

KEYS_SHIFT = [
    "!", "@", "#", "$", "%", "^", "&", "*", "(", ")", "_", "+",
    "Q", "W", "E", "R", "T", "Y", "U", "I", "O", "P", "{", "}",
    "A", "S", "D", "F", "G", "H", "J", "K", "L", ":", '"', "|",
    "~", "Z", "X", "C", "V", "B", "N", "M", "<", ">", "?", "@",
    "SHIFT", "SPACE", "CLEAR", "BACK", "EXIT", "OK"
]

KEYS_ARABIC = [
    "1", "2", "3", "4", "5", "6", "7", "8", "9", "0", "-", "=",
    "ض", "ص", "ث", "ق", "ف", "غ", "ع", "ه", "خ", "ح", "ج", "د",
    "ش", "س", "ي", "ب", "ل", "ا", "ت", "ن", "م", "ك", "ط", "ذ",
    "ئ", "ء", "ؤ", "ر", "لا", "ى", "ة", "و", "ز", "ظ", ",", ".",
    "SHIFT", "SPACE", "CLEAR", "BACK", "EXIT", "OK"
]

KEYCAP_PIXMAPS = {}


def get_keycap_pixmap(name):
    """Load and cache a 3D keycap PNG (keyboard_3d for FHD, on-demand keyboard_3d_wqhd for WQHD)."""
    if not LoadPixmap:
        return None
    wqhd = is_wqhd()
    cache_key = (wqhd, name)
    if cache_key in KEYCAP_PIXMAPS:
        return KEYCAP_PIXMAPS[cache_key]

    base_dir = os.path.dirname(os.path.abspath(__file__))
    candidates = []
    if wqhd:
        local_wqhd = os.path.join(base_dir, "keyboard_3d_wqhd", name)
        if not os.path.exists(local_wqhd):
            try:
                from .resolution_converter import ensure_2k_keyboard_3d
                ensure_2k_keyboard_3d()
            except Exception:
                pass
        candidates.extend([
            local_wqhd,
            "/usr/lib/enigma2/python/Plugins/Extensions/Aglare/keyboard_3d_wqhd/" + name,
        ])
    candidates.extend([
        os.path.join(base_dir, "keyboard_3d", name),
        "/usr/lib/enigma2/python/Plugins/Extensions/Aglare/keyboard_3d/" + name,
    ])

    for path in candidates:
        if os.path.exists(path):
            try:
                px = LoadPixmap(path)
                KEYCAP_PIXMAPS[cache_key] = px
                return px
            except Exception:
                pass

    KEYCAP_PIXMAPS[cache_key] = None
    return None


def build_kbd_row(keys_slice, row_start_idx, selected_key, is_focused, theme_hex, shift_mode):
    """Build one multi-content row of 3D keycaps for the keyboard grid."""
    res = [keys_slice]
    x = 0
    h = scale_coord(76)
    wqhd = is_wqhd()

    for i, key in enumerate(keys_slice):
        idx = row_start_idx + i
        is_selected = (idx == selected_key) and is_focused
        is_wide = key in ("SHIFT", "SPACE", "CLEAR", "BACK", "EXIT", "OK")
        w = scale_coord(180 if is_wide else 90)

        disp = "" if key == "SPACE" else key
        if key == "BACK":
            disp = "Del"
        elif key == "CLEAR":
            disp = "Clr"
        elif key == "SHIFT":
            if shift_mode == 0:
                disp = "ABC"
            elif shift_mode == 1:
                disp = "عربي"
            else:
                disp = "abc"

        fg = 0xFFFFFF if is_selected else 0xE0E0E0
        if is_selected:
            png_name = "key_wide_selected.png" if is_wide else "key_selected.png"
        elif key == "SHIFT":
            png_name = "key_wide_blue.png"
            fg = 0xFFFFFF
        elif key == "BACK":
            png_name = "key_wide_yellow.png"
            fg = 0xFFFFFF
        elif key == "OK":
            png_name = "key_wide_green.png"
            fg = 0xFFFFFF
        elif key == "EXIT":
            png_name = "key_wide_red.png"
            fg = 0xFFFFFF
        elif is_wide:
            png_name = "key_wide_normal.png"
        else:
            png_name = "key_normal.png"

        pixmap = get_keycap_pixmap(png_name)
        pad = scale_coord(2)
        pad4 = scale_coord(4)
        pad6 = scale_coord(6)
        pad8 = scale_coord(8)
        if pixmap and not wqhd:
            res.append((
                eListboxPythonMultiContent.TYPE_PIXMAP_ALPHABLEND,
                x + pad, pad, w - pad4, h - pad4, pixmap,
            ))
            res.append((
                eListboxPythonMultiContent.TYPE_TEXT,
                x + pad, pad, w - pad4, h - pad8, 0,
                RT_HALIGN_CENTER | RT_VALIGN_CENTER, disp, fg, fg, 0, 0,
            ))
        else:
            # Multi-layer 3D elevation fallback if PNGs missing or in WQHD
            radius = scale_coord(10)
            res.append((
                eListboxPythonMultiContent.TYPE_RECT,
                x + scale_coord(3), scale_coord(5), w - pad6, h - pad6,
                0x000000, 0x000000, 0, None, None, radius, 15,
            ))
            bevel_col = 0x141A22 if not is_selected else 0xB55400
            res.append((
                eListboxPythonMultiContent.TYPE_RECT,
                x + pad, scale_coord(3), w - pad4, h - scale_coord(5),
                bevel_col, bevel_col, 0, None, None, radius, 15,
            ))
            bg = theme_hex if is_selected else (0x222C38 if not is_wide else 0x344254)
            res.append((
                eListboxPythonMultiContent.TYPE_RECT,
                x + pad, pad, w - pad4, h - scale_coord(7),
                bg, bg, 0, None, None, radius, 15,
            ))
            res.append((
                eListboxPythonMultiContent.TYPE_TEXT,
                x + pad, pad, w - pad4, h - pad8, 0,
                RT_HALIGN_CENTER | RT_VALIGN_CENTER, disp, fg, fg, 0, 0,
            ))

        x += w

    return res


def build_history_entry(text, is_selected, is_focused, theme_hex, index):
    """Build one multi-content card entry for the recent history panel."""
    res = [text]
    w = scale_coord(405)
    h = scale_coord(56)
    pad = scale_coord(2)
    pad4 = scale_coord(4)
    radius10 = scale_coord(10)
    radius8 = scale_coord(8)

    if is_selected and is_focused:
        bg = theme_hex
        border = 0xFFD54F
        fg = 0xFFFFFF
        badge_bg = 0x000000
        badge_fg = 0xFFD54F
    elif is_selected:
        bg = 0x242F3D
        border = 0x37474F
        fg = 0xE0E0E0
        badge_bg = 0x18202A
        badge_fg = 0x90A4AE
    else:
        bg = 0x18202A
        border = 0x222C38
        fg = 0xB0BEC5
        badge_bg = 0x10151C
        badge_fg = 0x546E7A

    # Outer rounded card
    res.append((
        eListboxPythonMultiContent.TYPE_RECT,
        pad, pad, w - pad4, h - pad4,
        bg, bg, 0, None, None, radius10, 15,
    ))
    if is_selected:
        res.append((
            eListboxPythonMultiContent.TYPE_RECT,
            pad, pad, w - pad4, h - pad4,
            0, border, scale_coord(2), None, None, radius10, 15,
        ))

    # Number badge (1..10)
    badge_x = scale_coord(8)
    badge_y = scale_coord(9)
    badge_sz = scale_coord(38)
    res.append((
        eListboxPythonMultiContent.TYPE_RECT,
        badge_x, badge_y, badge_sz, badge_sz,
        badge_bg, badge_bg, 0, None, None, radius8, 15,
    ))
    res.append((
        eListboxPythonMultiContent.TYPE_TEXT,
        badge_x, badge_y, badge_sz, badge_sz, 1,
        RT_HALIGN_CENTER | RT_VALIGN_CENTER, str(index + 1), badge_fg, badge_fg, 0, 0,
    ))

    # History Query text
    res.append((
        eListboxPythonMultiContent.TYPE_TEXT,
        scale_coord(56), pad4, w - scale_coord(64), h - scale_coord(8), 0,
        RT_HALIGN_LEFT | RT_VALIGN_CENTER, text, fg, fg, 0, 0,
    ))

    return res


def _connect_timer(timer, callback):
    """Connect an eTimer callback across OpenATV, OpenBH, OpenViX, OpenPLi, and DreamOS."""
    if hasattr(timer, "callback"):
        timer.callback.append(callback)
        return None
    return timer.timeout.connect(callback)


SKIN_KEYBOARD = """
<screen name="AglareTVKeyboard" position="center,center" size="1660,880" flags="wfNoBorder" backgroundColor="transparent">
    <!-- Elevated Dark 3D Background Card -->
    <eLabel position="0,0" size="1660,880" backgroundColor="#100D1117" cornerRadius="28" zPosition="-99" />
    <eLabel position="0,0" size="1660,880" borderWidth="2" borderColor="#2E3B4E" cornerRadius="28" zPosition="-98" />

    <!-- Title Header -->
    <widget name="header" position="40,24" size="1080,48" font="Regular;34" halign="left" valign="center" foregroundColor="#ECEFF1" transparent="1" />
    <widget name="clock" position="1150,24" size="470,44" font="Regular;28" halign="right" valign="center" transparent="1" foregroundColor="#90A4AE" />

    <!-- Left Side: Input Bar -->
    <eLabel position="40,84" size="1090,68" backgroundColor="#1A222C" cornerRadius="16" zPosition="1" />
    <eLabel position="40,84" size="1090,68" borderWidth="2" borderColor="#37474F" cornerRadius="16" zPosition="2" />
    <widget name="text" position="55,86" size="1060,64" font="Regular;36" halign="left" valign="center" foregroundColor="#FFD54F" backgroundColor="#1A222C" transparent="1" zPosition="3" />

    <!-- Left Side: 3D Keycap Grid -->
    <widget name="list" position="40,165" size="1090,480" selectionDisabled="1" transparent="1" scrollbarMode="showNever" zPosition="4" />

    <!-- Left Side: Action Pill Buttons in Aglare Style -->
    <eLabel position="40,665" size="260,52" backgroundColor="#1a222c" cornerRadius="8" zPosition="2" />
    <eLabel position="40,711" size="260,6" backgroundColor="#e53935" cornerRadius="3" zPosition="3" />
    <widget name="key_red" position="40,665" zPosition="4" size="260,46" font="Regular;22" halign="center" valign="center" foregroundColor="#FFFFFF" transparent="1" />

    <eLabel position="315,665" size="260,52" backgroundColor="#1a222c" cornerRadius="8" zPosition="2" />
    <eLabel position="315,711" size="260,6" backgroundColor="#43a047" cornerRadius="3" zPosition="3" />
    <widget name="key_green" position="315,665" zPosition="4" size="260,46" font="Regular;22" halign="center" valign="center" foregroundColor="#FFFFFF" transparent="1" />

    <eLabel position="590,665" size="260,52" backgroundColor="#1a222c" cornerRadius="8" zPosition="2" />
    <eLabel position="590,711" size="260,6" backgroundColor="#fdd835" cornerRadius="3" zPosition="3" />
    <widget name="key_yellow" position="590,665" zPosition="4" size="260,46" font="Regular;22" halign="center" valign="center" foregroundColor="#FFFFFF" transparent="1" />

    <eLabel position="865,665" size="265,52" backgroundColor="#1a222c" cornerRadius="8" zPosition="2" />
    <eLabel position="865,711" size="265,6" backgroundColor="#1e88e5" cornerRadius="3" zPosition="3" />
    <widget name="key_blue" position="865,665" zPosition="4" size="265,46" font="Regular;22" halign="center" valign="center" foregroundColor="#FFFFFF" transparent="1" />

    <!-- Navigation Bar Info -->
    <widget name="nav_hint" position="40,735" size="1090,36" font="Regular;20" foregroundColor="#78909C" halign="center" transparent="1" zPosition="3" />

    <!-- Right Side: Recent History Panel -->
    <eLabel position="1150,84" size="470,750" backgroundColor="#131720" cornerRadius="20" zPosition="1" />
    <eLabel position="1150,84" size="470,750" borderWidth="2" borderColor="#2A3444" cornerRadius="20" zPosition="2" />
    <widget name="history_title" position="1170,100" size="430,40" font="Regular;26" halign="left" valign="center" foregroundColor="#FFD54F" transparent="1" zPosition="3" />

    <widget name="history_list" position="1165,150" size="440,610" selectionDisabled="1" transparent="1" scrollbarMode="showNever" zPosition="4" />
    <widget name="history_empty" position="1170,300" size="430,120" font="Regular;22" halign="center" foregroundColor="#546E7A" transparent="1" zPosition="4" />
    <widget name="history_hint" position="1170,780" size="430,40" font="Regular;20" halign="center" valign="center" foregroundColor="#90A4AE" transparent="1" zPosition="3" />
</screen>
"""


class AglareTVKeyboard(Screen):
    """Dual-pane 3D virtual keyboard with persistent recent history and FHD/WQHD scaling."""

    skin = get_adapted_skin(SKIN_KEYBOARD)
    skinName = ["AglareTVKeyboard", "AglareTVKeyboard"]

    def __init__(self, session, title=None, text="", **kwargs):
        self.skin = get_adapted_skin(SKIN_KEYBOARD)
        Screen.__init__(self, session)
        self.session = session
        self.text = text or ""
        self.title_text = str(title) if title else _("Virtual Keyboard")
        self.shift_mode = 0  # 0=Lowercase, 1=Uppercase, 2=Arabic
        self.selected_key = 0

        # Focus state: "keyboard" or "history"
        self.focus_mode = "keyboard"
        self.history = load_search_history()
        self.history_index = 0

        self["header"] = Label(self.title_text)
        self["text"] = Label(self.text + " |")
        self["clock"] = Label("")
        self["nav_hint"] = Label("")

        # Action Legends
        self["key_red"] = Label(_("Cancel (Red)"))
        self["key_green"] = Label(_("OK / Confirm (Green)"))
        self["key_yellow"] = Label(_("Delete (Yellow)"))
        self["key_blue"] = Label(_("Language (Blue)"))

        # History UI components
        self["history_title"] = Label(_("Recent History"))
        self["history_empty"] = Label(
            _("No previous entries yet\nType and confirm to save"))
        self["history_hint"] = Label(_("OK: Select | YELLOW: Delete"))

        # 3D Keycap Grid MenuList
        self["list"] = MenuList(
            [], enableWrapAround=False, content=eListboxPythonMultiContent)
        self["list"].l.setFont(0, gFont("Regular", scale_coord(34)))
        self["list"].l.setItemHeight(scale_coord(78))

        # History MenuList
        self["history_list"] = MenuList(
            [], enableWrapAround=False, content=eListboxPythonMultiContent)
        self["history_list"].l.setFont(0, gFont("Regular", scale_coord(26)))
        self["history_list"].l.setFont(1, gFont("Regular", scale_coord(22)))
        self["history_list"].l.setItemHeight(scale_coord(58))

        # Remote Control Key Mappings
        self["actions"] = ActionMap([
            "SetupActions",
            "ColorActions",
            "DirectionActions",
            "NumberActions",
            "ChannelSelectBaseActions",
        ], {
            "ok": self.on_ok_pressed,
            "cancel": self.close_cancel,
            "left": self.on_left_pressed,
            "right": self.on_right_pressed,
            "up": self.on_up_pressed,
            "down": self.on_down_pressed,
            "nextBouquet": self.toggle_focus_mode,
            "prevBouquet": self.toggle_focus_mode,
            "channelUp": self.toggle_focus_mode,
            "channelDown": self.toggle_focus_mode,
            "red": self.close_cancel,
            "green": self.on_green_pressed,
            "yellow": self.on_yellow_pressed,
            "blue": self.on_blue_pressed,
            "0": lambda: self.key_num("0"),
            "1": lambda: self.key_num("1"),
            "2": lambda: self.key_num("2"),
            "3": lambda: self.key_num("3"),
            "4": lambda: self.key_num("4"),
            "5": lambda: self.key_num("5"),
            "6": lambda: self.key_num("6"),
            "7": lambda: self.key_num("7"),
            "8": lambda: self.key_num("8"),
            "9": lambda: self.key_num("9"),
        }, -1)

        # Blinking Cursor Timer
        self.cursor_timer = eTimer()
        self.cursor_timer_conn = _connect_timer(self.cursor_timer, self.blink_cursor)
        self.cursor_timer.start(500, False)
        self.show_cursor = True

        # Clock timer
        self.clock_timer = eTimer()
        self.clock_timer_conn = _connect_timer(self.clock_timer, self.update_clock)
        self.clock_timer.start(1000, False)

        self.onLayoutFinish.extend((self.update_all_ui, self.update_clock))

    def update_clock(self):
        try:
            self["clock"].setText(time.strftime("%a %d.%m | %H:%M:%S"))
        except Exception:
            pass

    def update_all_ui(self):
        self.update_list()
        self.update_history_list()
        self.update_action_legends()

    def update_action_legends(self):
        if self.focus_mode == "history":
            self["key_red"].setText(_("Cancel (Red)"))
            self["key_green"].setText(_("Use Selected (Green)"))
            self["key_yellow"].setText(_("Remove (Yellow)"))
            self["key_blue"].setText(_("Keys (Blue)"))
            self["nav_hint"].setText(
                _("UP/DOWN: Select Item   |   OK / GREEN: Confirm   |   YELLOW: Delete   |   LEFT: Back to Keys"))
        else:
            self["key_red"].setText(_("Cancel (Red)"))
            self["key_green"].setText(_("OK / Confirm (Green)"))
            self["key_yellow"].setText(_("Delete (Yellow)"))
            if self.shift_mode == 0:
                self["key_blue"].setText(_("Language: abc (Blue)"))
            elif self.shift_mode == 1:
                self["key_blue"].setText(_("Language: ABC (Blue)"))
            else:
                self["key_blue"].setText(_("Language: عربي (Blue)"))
            hist_hint = _("RIGHT: History   |   ") if self.history else ""
            self["nav_hint"].setText(
                _("Arrows: Navigate   |   {hist}0-9: Digits   |   OK: Select").format(hist=hist_hint))

    def key_num(self, n):
        if self.focus_mode != "keyboard":
            self.focus_mode = "keyboard"
        self.text += str(n)
        self.update_text()
        self.update_all_ui()

    def blink_cursor(self):
        self.show_cursor = not self.show_cursor
        self.update_text()

    def update_text(self):
        cursor = " |" if self.show_cursor else "  "
        self["text"].setText(self.text + cursor)

    def update_list(self):
        theme_hex = get_theme_color_hex()

        if self.shift_mode == 0:
            keys = KEYS_NORMAL
        elif self.shift_mode == 1:
            keys = KEYS_SHIFT
        else:
            keys = KEYS_ARABIC

        is_kbd_focused = (self.focus_mode == "keyboard")
        list_data = []
        for start_idx in (0, 12, 24, 36):
            list_data.append(build_kbd_row(
                keys[start_idx:start_idx + 12],
                start_idx,
                self.selected_key,
                is_kbd_focused,
                theme_hex,
                self.shift_mode,
            ))

        # Bottom row (action keys)
        list_data.append(build_kbd_row(
            keys[48:54],
            48,
            self.selected_key,
            is_kbd_focused,
            theme_hex,
            self.shift_mode,
        ))

        self["list"].setList(list_data)

    def update_history_list(self):
        theme_hex = get_theme_color_hex()
        is_hist_focused = (self.focus_mode == "history")
        count = len(self.history)

        self["history_title"].setText(
            _("Recent History ({count}/10)").format(count=count) if count else _("Recent History"))

        if not self.history:
            self["history_empty"].show()
            self["history_list"].setList([])
            self["history_hint"].setText(_("No history yet"))
            return

        self["history_empty"].hide()
        self["history_hint"].setText(_("OK / GREEN: Select | YELLOW: Delete"))

        entries = []
        for idx, item in enumerate(self.history):
            is_sel = (idx == self.history_index)
            entries.append(build_history_entry(
                item, is_sel, is_hist_focused, theme_hex, idx))

        self["history_list"].setList(entries)

    def toggle_focus_mode(self):
        if not self.history:
            return
        self.focus_mode = "history" if self.focus_mode == "keyboard" else "keyboard"
        self.update_all_ui()

    # --- Navigation Handlers ---
    def on_left_pressed(self):
        if self.focus_mode == "history":
            self.focus_mode = "keyboard"
            self.update_all_ui()
            return
        self.selected_key = 53 if self.selected_key == 0 else self.selected_key - 1
        self.update_list()

    def on_right_pressed(self):
        if self.focus_mode == "history":
            return
        # If at the right edge of rows 0..3 (column 11) or at OK pill (53):
        col = (self.selected_key % 12) if self.selected_key < 48 else (
            self.selected_key - 48)
        is_rightmost = (col == 11 and self.selected_key < 48) or (self.selected_key == 53)
        if is_rightmost and self.history:
            self.focus_mode = "history"
            self.update_all_ui()
            return

        self.selected_key = 0 if self.selected_key == 53 else self.selected_key + 1
        self.update_list()

    def on_up_pressed(self):
        if self.focus_mode == "history":
            if self.history:
                self.history_index = max(0, self.history_index - 1)
                self.update_history_list()
            return

        if self.selected_key >= 48:
            col = self.selected_key - 48
            self.selected_key = 36 + (col * 2)
        elif self.selected_key >= 12:
            self.selected_key -= 12
        else:
            col = self.selected_key // 2
            self.selected_key = 48 + col
        self.update_list()

    def on_down_pressed(self):
        if self.focus_mode == "history":
            if self.history:
                self.history_index = min(
                    len(self.history) - 1, self.history_index + 1)
                self.update_history_list()
            return

        if self.selected_key < 36:
            self.selected_key += 12
        elif self.selected_key < 48:
            col = self.selected_key - 36
            self.selected_key = 48 + (col // 2)
        else:
            col = self.selected_key - 48
            self.selected_key = col * 2
        self.update_list()

    # --- Actions ---
    def toggle_shift(self):
        self.shift_mode = (self.shift_mode + 1) % 3
        self.update_action_legends()
        self.update_list()

    def backspace(self):
        if len(self.text) > 0:
            self.text = self.text[:-1]
            self.update_text()

    def on_ok_pressed(self):
        if self.focus_mode == "history":
            if 0 <= self.history_index < len(self.history):
                self.text = self.history[self.history_index]
                self.save()
            return
        self.ok_clicked()

    def on_green_pressed(self):
        if self.focus_mode == "history":
            if 0 <= self.history_index < len(self.history):
                self.text = self.history[self.history_index]
        self.save()

    def on_yellow_pressed(self):
        if self.focus_mode == "history":
            if self.history and 0 <= self.history_index < len(self.history):
                remove_search_history_item(self.history_index)
                self.history = load_search_history()
                if self.history_index >= len(self.history):
                    self.history_index = max(0, len(self.history) - 1)
                if not self.history:
                    self.focus_mode = "keyboard"
                self.update_all_ui()
            return
        self.backspace()

    def on_blue_pressed(self):
        if self.focus_mode == "history":
            self.focus_mode = "keyboard"
            self.update_all_ui()
            return
        self.toggle_shift()

    def _stop_timers(self):
        for timer_name in ("cursor_timer", "clock_timer"):
            timer = getattr(self, timer_name, None)
            if timer is not None:
                try:
                    timer.stop()
                except Exception:
                    pass

    def save(self):
        clean_text = self.text.strip()
        if clean_text:
            add_search_history(clean_text)
        self._stop_timers()
        self.close(clean_text)

    def close_cancel(self):
        self._stop_timers()
        self.close(None)

    def ok_clicked(self):
        if self.shift_mode == 0:
            keys = KEYS_NORMAL
        elif self.shift_mode == 1:
            keys = KEYS_SHIFT
        else:
            keys = KEYS_ARABIC

        key = keys[self.selected_key]

        if key == "EXIT":
            self.close_cancel()
        elif key == "OK":
            self.save()
        elif key == "BACK":
            self.backspace()
        elif key == "CLEAR":
            self.text = ""
            self.update_text()
        elif key == "SHIFT":
            self.toggle_shift()
        elif key == "SPACE":
            self.text += " "
            self.update_text()
        else:
            self.text += key
            self.update_text()


# Compatibility aliases
VirtualKeyBoard = AglareTVKeyboard
VirtualKeyboard = AglareTVKeyboard
AglareTVKeyboard = AglareTVKeyboard
CssTVKeyboard = AglareTVKeyboard
