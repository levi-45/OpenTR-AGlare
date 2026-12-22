# -*- coding: utf-8 -*-
# AglareMenuList.py - Universal Menu List Converter with Automatic Icon Resolution & WQHD Scaling

import os
from Components.Converter.StringList import StringList
from Components.MultiContent import MultiContentEntryText, MultiContentEntryPixmapAlphaBlend
from Tools.Directories import resolveFilename, SCOPE_CURRENT_SKIN
from Tools.LoadPixmap import LoadPixmap
from enigma import (
    eListboxPythonMultiContent,
    gFont,
    getDesktop,
    RT_HALIGN_LEFT,
    RT_VALIGN_CENTER,
)

try:
    from enigma import BT_SCALE, BT_KEEP_ASPECT_RATIO
except ImportError:
    BT_SCALE = 0
    BT_KEEP_ASPECT_RATIO = 0

try:
    from skin import menuicons, menus
except ImportError:
    menuicons = {}
    menus = {}


class AglareMenuList(StringList):
    """Renders menu entries with resolved icons safely for OpenATV, OpenBH, OpenViX, and OpenPLi."""

    _icon_cache = {}
    _dir_index_cache = {}

    KEY_ALIASES = {
        "standby_restart_list": ("shutdown", "standby"),
        "timer": ("timermenu", "timer_edit"),
        "timers": ("timermenu", "timer_edit"),
        "plugins": ("plugin_selection",),
        "info": ("information",),
        "audio": ("audio_menu", "audio_setup"),
        "av": ("video", "video_menu", "av_menu"),
        "video": ("video", "video_menu", "av_menu"),
        "recording": ("recording_setup", "record_menu", "rec"),
        "timeshift": ("timshift_setup",),
        "subtitles": ("subtitle_setup",),
        "osd": ("osd_menu", "gui_menu", "user_interface"),
        "gui": ("osd_menu", "gui_menu", "user_interface"),
        "software": ("software_manager", "software_setup"),
        "ci": ("ci_setup", "ciselection"),
        "parental": ("parental_setup",),
        "tuner": ("scan", "tuner_setup"),
        "service_searching": ("scan", "tuner_setup"),
        "vix": ("vix_menu",),
        "obh": ("blackhole_extra",),
        "blackhole": ("blackhole_extra",),
        "softcam": ("softcam_setup", "cam"),
        "cam": ("softcam_setup", "cam"),
        "harddisk_selection": ("harddisk", "harddisk_setup"),
        "storage": ("harddisk", "harddisk_setup"),
        "network_setup": ("network",),
        "system_setup": ("system",),
        "epg_menu": ("epg", "epg_setup"),
        "dvd": ("dvd_player",),
        "mediaplayer": ("media_player",),
        "movielist": ("movie_selection",),
        "movies": ("movie_selection",),
    }

    def __init__(self, args=""):
        StringList.__init__(self, args)
        self.base_item_height = 70
        self.base_icon_size = 48
        self.font_name = "Regular"
        self.base_font_size = 34
        self.base_list_width = 890

        parts = [p.strip() for p in (args or "").split(",") if p.strip()]
        try:
            if len(parts) >= 1:
                self.base_item_height = int(parts[0])
            if len(parts) >= 2:
                self.base_icon_size = int(parts[1])
            if len(parts) >= 3:
                self.font_name = parts[2]
            if len(parts) >= 4:
                self.base_font_size = int(parts[3])
            if len(parts) >= 5:
                self.base_list_width = int(parts[4])
        except ValueError:
            pass

        try:
            desk_w = getDesktop(0).size().width()
        except Exception:
            desk_w = 1920

        self.scale = (desk_w / 1920.0) if desk_w > 1920 else 1.0
        self.is_wqhd = self.scale > 1.1
        self.item_height = max(24, int(round(self.base_item_height * self.scale)))
        self.icon_size = max(16, int(round(self.base_icon_size * self.scale)))
        self.font_size = max(14, int(round(self.base_font_size * self.scale)))
        self.icon_x = int(round(20 * self.scale))
        self.icon_y = max(0, (self.item_height - self.icon_size) // 2)
        self.text_x = self.icon_x + self.icon_size + int(round(20 * self.scale))
        self.text_w = max(100, int(round(self.base_list_width * self.scale)) - self.text_x - int(round(16 * self.scale)))

    @classmethod
    def _get_dir_index(cls, folder_path):
        if folder_path in cls._dir_index_cache:
            return cls._dir_index_cache[folder_path]
        idx = {}
        if os.path.isdir(folder_path):
            try:
                for fn in os.listdir(folder_path):
                    if fn.lower().endswith(".png"):
                        stem = os.path.splitext(fn)[0].lower()
                        idx[stem] = fn
            except Exception:
                pass
        cls._dir_index_cache[folder_path] = idx
        return idx

    @classmethod
    def _lookup_in_folder(cls, folder_path, key_candidates):
        if not os.path.isdir(folder_path):
            return ""
        idx = cls._get_dir_index(folder_path)
        for cand in key_candidates:
            if not cand:
                continue
            low = cand.lower()
            if low in idx:
                return os.path.join(folder_path, idx[low])
            direct = os.path.join(folder_path, f"{cand}.png")
            if os.path.isfile(direct):
                return direct
        return ""

    @classmethod
    def _resolve_icon_file(cls, rel_or_key, is_wqhd):
        skin_root = "/usr/share/enigma2/Aglare"
        wqhd_dir = os.path.join(skin_root, "mainmenu_wqhd")
        fhd_dir = os.path.join(skin_root, "mainmenu")
        search_dirs = [wqhd_dir, fhd_dir] if (is_wqhd and os.path.isdir(wqhd_dir)) else [fhd_dir]

        candidates = []
        if rel_or_key:
            clean_key = str(rel_or_key).strip()
            mapped = menuicons.get(clean_key) or menus.get(clean_key)
            if mapped:
                if is_wqhd and mapped.startswith("mainmenu/") and os.path.isdir(wqhd_dir):
                    candidates.append(os.path.join(skin_root, "mainmenu_wqhd/" + mapped[len("mainmenu/"):]))
                candidates.append(os.path.join(skin_root, mapped))
                try:
                    resolved = resolveFilename(SCOPE_CURRENT_SKIN, mapped)
                    if resolved:
                        candidates.append(resolved)
                except Exception:
                    pass

            for p in candidates:
                if p and os.path.isfile(p):
                    return p

            key_variants = [clean_key]
            low_key = clean_key.lower()
            if low_key != clean_key:
                key_variants.append(low_key)
            if low_key.startswith("menu_"):
                key_variants.append(low_key[5:])
            no_spaces = low_key.replace(" ", "_")
            if no_spaces not in key_variants:
                key_variants.append(no_spaces)

            for base_k in list(key_variants):
                if base_k in cls.KEY_ALIASES:
                    for alias in cls.KEY_ALIASES[base_k]:
                        if alias not in key_variants:
                            key_variants.append(alias)

            for sdir in search_dirs:
                found = cls._lookup_in_folder(sdir, key_variants)
                if found:
                    return found

        for sdir in search_dirs:
            found = cls._lookup_in_folder(sdir, ("missing", "setup", "default"))
            if found:
                return found

        return ""

    def _load_icon(self, key):
        cache_key = (key or "default", self.is_wqhd)
        if cache_key in self._icon_cache:
            return self._icon_cache[cache_key]

        ptr = None
        path = self._resolve_icon_file(key, self.is_wqhd)
        if path:
            try:
                ptr = LoadPixmap(path, cached=True)
            except Exception:
                ptr = None
        self._icon_cache[cache_key] = ptr
        return ptr

    @staticmethod
    def _is_pixmap(obj):
        if obj is None or callable(obj):
            return False
        return not isinstance(obj, (str, bytes, int, float, bool, tuple, list, dict))

    def _build_entry(self, *args):
        if len(args) == 1 and isinstance(args[0], (tuple, list)):
            args = tuple(args[0])

        title = ""
        key = ""
        pixmap = None
        try:
            if len(args) >= 6 and callable(args[1]):
                # OpenPLi / OpenBH / OpenViX tuple: (text, callback, key, weight, description, pixmap)
                title = str(args[0]) if args[0] is not None else ""
                key = str(args[2]) if args[2] is not None else ""
                if self._is_pixmap(args[5]):
                    pixmap = args[5]
            elif len(args) >= 6 and not callable(args[1]):
                # OpenATV tuple: (number_text, pixmap, number, text, description, key, weight, module)
                title = str(args[3] if args[3] is not None else (args[0] or ""))
                key = str(args[5]) if args[5] is not None else ""
                if self._is_pixmap(args[1]):
                    pixmap = args[1]
            else:
                title = str(args[0]) if len(args) > 0 and args[0] is not None else ""
                key = str(args[2]) if len(args) > 2 and args[2] is not None else ""

            if pixmap is None:
                pixmap = self._load_icon(key or title)

            res = [None]
            if pixmap is not None:
                res.append(
                    MultiContentEntryPixmapAlphaBlend(
                        pos=(self.icon_x, self.icon_y),
                        size=(self.icon_size, self.icon_size),
                        png=pixmap,
                        flags=BT_SCALE | BT_KEEP_ASPECT_RATIO,
                    )
                )
            res.append(
                MultiContentEntryText(
                    pos=(self.text_x, 0),
                    size=(self.text_w, self.item_height),
                    font=0,
                    flags=RT_HALIGN_LEFT | RT_VALIGN_CENTER,
                    text=title,
                )
            )
            return res
        except Exception:
            return [
                None,
                MultiContentEntryText(
                    pos=(self.text_x, 0),
                    size=(self.text_w, self.item_height),
                    font=0,
                    flags=RT_HALIGN_LEFT | RT_VALIGN_CENTER,
                    text=title,
                ),
            ]

    def changed(self, what):
        if not self.content:
            self.content = eListboxPythonMultiContent()
            self.content.setBuildFunc(self._build_entry)
            self.content.setFont(0, gFont(self.font_name, self.font_size))
            self.content.setItemHeight(self.item_height)

        if self.source and getattr(self.source, "list", None) is not None:
            self.content.setList(self.source.list)
        self.downstream_elements.changed(what)
