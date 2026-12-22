# -*- coding: utf-8 -*-
# AglareMenuIcon.py - Menu Icon Renderer with Automatic Fallback & WQHD Support

import os
from Components.Renderer.Renderer import Renderer
from enigma import ePixmap
from Tools.LoadPixmap import LoadPixmap
from Components.config import config


class AglareMenuIcon(Renderer):
    GUI_WIDGET = ePixmap

    def __init__(self):
        Renderer.__init__(self)
        self.icon_folder = "mainmenu"
        self.default_icon = "missing.png"
        self._last_path = ""
        self._index = 0

    def _get_index(self):
        return self._index

    def _set_index(self, value):
        self._index = value if isinstance(value, int) else 0
        self.changed((self.CHANGED_ALL,))

    index = property(_get_index, _set_index)

    def applySkin(self, desktop, parent):
        attribs = []
        for attrib, value in self.skinAttributes:
            if attrib == "iconFolder":
                self.icon_folder = value.strip()
            elif attrib == "defaultIcon":
                self.default_icon = value.strip()
            else:
                attribs.append((attrib, value))
        self.skinAttributes = attribs
        res = Renderer.applySkin(self, desktop, parent)
        if self.instance:
            try:
                self.instance.setScale(1)
            except Exception:
                pass
            self._last_path = ""
            self.changed((self.CHANGED_ALL,))
        return res

    def onShow(self):
        self.changed((self.CHANGED_ALL,))

    def _resolve_icon_path(self, entry_id):
        is_wqhd = False
        try:
            is_wqhd = config.plugins.Aglare.Resolution.value == "WQHD"
        except Exception:
            pass

        folder = f"{self.icon_folder}_wqhd" if is_wqhd else self.icon_folder
        base_dir = os.path.join("/usr/share/enigma2/Aglare", folder)
        if not os.path.isdir(base_dir):
            base_dir = os.path.join("/usr/share/enigma2/Aglare", self.icon_folder)

        if entry_id:
            candidates = [
                f"{entry_id}.png",
                f"{entry_id}.svg",
                f"{entry_id.replace('menu_', '')}.png",
            ]
            for c in candidates:
                p = os.path.join(base_dir, c)
                if os.path.exists(p):
                    return p

        fallback = os.path.join(base_dir, self.default_icon)
        return fallback if os.path.exists(fallback) else ""

    def changed(self, what):
        if not self.instance:
            return
        if what[0] == self.CHANGED_CLEAR:
            self.instance.hide()
            return

        entry_id = ""
        pixmap_ptr = None
        try:
            current = None
            src_list = getattr(self.source, "list", None)
            if src_list and 0 <= self._index < len(src_list):
                current = src_list[self._index]
            elif getattr(self.source, "master", None) and hasattr(self.source.master, "current"):
                current = self.source.master.current
            if current is None:
                current = self.source.getCurrent() if hasattr(self.source, "getCurrent") else self.source.current
            if current:
                if len(current) >= 3 and isinstance(current[2], str) and current[2]:
                    entry_id = current[2]
                elif len(current) >= 6 and isinstance(current[5], str) and current[5]:
                    entry_id = current[5]
                elif len(current) >= 1 and isinstance(current[0], str) and current[0]:
                    entry_id = current[0].lower().replace(" ", "_")
                if len(current) >= 6 and current[5] and not isinstance(current[5], str):
                    pixmap_ptr = current[5]
                elif len(current) >= 2 and current[1] and not callable(current[1]):
                    pixmap_ptr = current[1]
        except Exception:
            pass

        icon_path = self._resolve_icon_path(entry_id)
        if icon_path and os.path.exists(icon_path):
            if icon_path != self._last_path:
                self._last_path = icon_path
                ptr = LoadPixmap(icon_path)
                if ptr:
                    self.instance.setPixmap(ptr)
            self.instance.show()
        elif pixmap_ptr:
            self._last_path = ""
            self.instance.setPixmap(pixmap_ptr)
            self.instance.show()
        else:
            self._last_path = ""
            self.instance.hide()
