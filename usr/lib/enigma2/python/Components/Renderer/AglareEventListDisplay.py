# -*- coding: utf-8 -*-

from time import localtime, strftime, time

from Components.Renderer.Renderer import Renderer
from Components.VariableText import VariableText
from enigma import eEPGCache, eLabel, eServiceReference
from skin import parseColor


def _parse_bool(value):
    return str(value).strip().lower() in ("1", "yes", "true", "on")


def _color_code(value):
    try:
        return "\\c%08x" % parseColor(value).argb()
    except Exception:
        return ""


class AglareEventListDisplay(Renderer, VariableText):
    GUI_WIDGET = eLabel

    def __init__(self):
        Renderer.__init__(self)
        VariableText.__init__(self)
        self.epgcache = eEPGCache.getInstance()
        self.timecolor = "\\c00ffff00"
        self.titlecolor = "\\c00ffffff"
        self.durationcolor = "\\c00aaaaaa"
        self.primetimecolor = ""
        self.labelcolor = ""
        self.headerText = ""
        self.hideLabel = 1
        self.numOfSpaces = 2
        self.separator = None
        self.showDuration = False
        self.maxEvents = 4
        self.minEvent = 1
        self._transparent = True

    def _parseColumnFallback(self, value):
        parts = [p.strip() for p in value.split(",")]
        color_name = parts[2] if len(parts) > 2 else ""
        font_name = parts[3] if len(parts) > 3 else ""
        font_height = None
        if len(parts) > 4:
            try:
                font_height = int(parts[4])
            except ValueError:
                font_height = None
        return color_name, font_name, font_height

    def applySkin(self, desktop, parent):
        attribs = []
        has_time_color = False
        has_title_color = False
        has_duration_color = False
        has_transparent = False
        has_bg = False
        has_font = False
        has_nowrap = False
        explicit_transparent = None
        fallback_font_name = "Regular"
        fallback_font_size = 28

        for attrib, value in self.skinAttributes:
            if attrib == "timeColor":
                c = _color_code(value)
                if c:
                    self.timecolor = c
                    has_time_color = True
            elif attrib == "titleColor":
                c = _color_code(value)
                if c:
                    self.titlecolor = c
                    has_title_color = True
            elif attrib == "foregroundColor":
                c = _color_code(value)
                if c and not has_title_color:
                    self.titlecolor = c
            elif attrib == "durationColor":
                c = _color_code(value)
                if c:
                    self.durationcolor = c
                    has_duration_color = True
            elif attrib == "primetimeColor":
                c = _color_code(value)
                if c:
                    self.primetimecolor = c
            elif attrib == "labelColor":
                c = _color_code(value)
                if c:
                    self.labelcolor = c
            elif attrib == "headerText":
                self.headerText = value
                if value:
                    self.hideLabel = 0
            elif attrib == "noLabel":
                try:
                    self.hideLabel = int(value)
                except ValueError:
                    self.hideLabel = 1 if _parse_bool(value) else 0
            elif attrib == "numOfSpaces":
                try:
                    self.numOfSpaces = max(0, int(value))
                except ValueError:
                    pass
            elif attrib == "separator":
                self.separator = value
            elif attrib == "showDuration":
                self.showDuration = _parse_bool(value)
            elif attrib in ("NumberOfItems", "maxEvents"):
                try:
                    self.maxEvents = max(1, int(value))
                except ValueError:
                    pass
            elif attrib == "minEvent":
                try:
                    self.minEvent = max(1, int(value))
                except ValueError:
                    pass
            elif attrib == "column0":
                col_c, col_fn, col_fh = self._parseColumnFallback(value)
                if not has_time_color and col_c:
                    c = _color_code(col_c)
                    if c:
                        self.timecolor = c
                if col_fn:
                    fallback_font_name = col_fn
                if col_fh:
                    fallback_font_size = col_fh
            elif attrib == "column1":
                col_c, col_fn, col_fh = self._parseColumnFallback(value)
                if not has_title_color and col_c:
                    c = _color_code(col_c)
                    if c:
                        self.titlecolor = c
                if col_fn:
                    fallback_font_name = col_fn
                if col_fh:
                    fallback_font_size = col_fh
            elif attrib == "column2":
                col_c, _col_fn, _col_fh = self._parseColumnFallback(value)
                if not has_duration_color and col_c:
                    c = _color_code(col_c)
                    if c:
                        self.durationcolor = c
                self.showDuration = True
            elif attrib in ("rowHeight", "primetimeoffset"):
                pass
            elif attrib == "transparent":
                has_transparent = True
                explicit_transparent = _parse_bool(value)
                attribs.append((attrib, value))
            elif attrib == "backgroundColor":
                has_bg = True
                attribs.append((attrib, value))
            elif attrib == "font":
                has_font = True
                attribs.append((attrib, value))
            elif attrib == "noWrap":
                has_nowrap = True
                attribs.append((attrib, value))
            else:
                attribs.append((attrib, value))

        if not has_transparent:
            self._transparent = True
            attribs.append(("transparent", "1"))
        else:
            self._transparent = bool(explicit_transparent)

        if self._transparent:
            attribs = [(k, "transparent" if k == "backgroundColor" else v) for k, v in attribs]
            if not has_bg:
                attribs.append(("backgroundColor", "transparent"))

        if not has_nowrap:
            attribs.append(("noWrap", "1"))

        if not has_font:
            attribs.append(("font", "%s;%d" % (fallback_font_name, fallback_font_size)))

        if not self.labelcolor:
            self.labelcolor = self.timecolor

        self.skinAttributes = attribs
        res = Renderer.applySkin(self, desktop, parent)
        if self.instance and self._transparent:
            try:
                self.instance.setTransparent(1)
            except Exception:
                pass
        return res

    def _queryStandalone(self):
        content = []
        if not self.epgcache or self.source is None:
            return content

        ref = getattr(self.source, "service", None)
        if ref is None and hasattr(self.source, "getCurrentService"):
            try:
                ref = self.source.getCurrentService()
            except Exception:
                ref = None
        if not ref:
            return content

        ref_str = ref.toString() if hasattr(ref, "toString") else str(ref)
        if not ref_str:
            return content

        now = int(time())
        current_event = None
        if hasattr(self.source, "getCurrentEvent"):
            try:
                current_event = self.source.getCurrentEvent()
            except Exception:
                current_event = None
        if current_event is None:
            current_event = getattr(self.source, "event", None)

        current_begin = None
        current_end = now
        if current_event:
            try:
                cb = current_event.getBeginTime()
                cd = current_event.getDuration()
                if cb is not None:
                    current_begin = cb
                    if cd is not None:
                        current_end = cb + cd
            except Exception:
                pass

        seen_begins = set()
        skip_upcoming = max(0, self.minEvent - 1)
        raw_events = None
        try:
            raw_events = self.epgcache.lookupEvent(["IBDT", (ref_str, 0, -1, -1)])
        except Exception:
            raw_events = None

        if raw_events:
            for item in raw_events:
                if not item or len(item) < 4:
                    continue
                _ev_id, begin, dur, title = item[0], item[1], item[2], item[3]
                if begin is None or dur is None or not title:
                    continue
                if begin in seen_begins:
                    continue
                if begin <= now or (current_begin is not None and begin <= current_begin):
                    continue
                if skip_upcoming > 0:
                    skip_upcoming -= 1
                    continue
                content.append((strftime("%H:%M", localtime(begin)), title, "%d min" % int((dur or 0) / 60)))
                seen_begins.add(begin)
                if len(content) >= self.maxEvents:
                    break

        if not content:
            query_start = current_end if current_end > now else now
            try:
                res = self.epgcache.startTimeQuery(eServiceReference(ref_str), query_start)
            except Exception:
                res = -1
            if not res:
                for _ in range(self.maxEvents + 5):
                    event = self.epgcache.getNextTimeEntry()
                    if not event:
                        break
                    begin = event.getBeginTime()
                    dur = event.getDuration()
                    title = event.getEventName() or ""
                    if begin is None or dur is None or not title:
                        continue
                    if begin in seen_begins:
                        continue
                    if current_begin is not None and begin <= current_begin:
                        continue
                    if skip_upcoming > 0:
                        skip_upcoming -= 1
                        continue
                    content.append((strftime("%H:%M", localtime(begin)), title, "%d min" % int((dur or 0) / 60)))
                    seen_begins.add(begin)
                    if len(content) >= self.maxEvents:
                        break

        return content

    def changed(self, what):
        if what and what[0] == self.CHANGED_CLEAR:
            self.text = ""
            return

        if hasattr(self.source, "getContent"):
            try:
                content = self.source.getContent() or []
            except Exception:
                content = []
            pt_idx = getattr(self.source, "primetime_index", -1)
            show_dur = self.showDuration or bool(getattr(self.source, "showDuration", False))
        else:
            content = self._queryStandalone()
            pt_idx = -1
            show_dur = self.showDuration

        sep = self.separator if self.separator is not None else (" " * self.numOfSpaces)
        lines = []
        for idx, item in enumerate(content):
            if not item or len(item) < 2:
                continue
            ev_time = item[0] or ""
            ev_title = item[1] or ""
            ev_dur = item[2] if len(item) > 2 else ""
            if not ev_title:
                continue
            t_col = self.primetimecolor if (idx == pt_idx and self.primetimecolor) else self.timecolor
            line = "%s%s%s%s%s" % (t_col, ev_time, sep, self.titlecolor, ev_title)
            if show_dur and ev_dur:
                line += " %s(%s)" % (self.durationcolor, ev_dur)
            lines.append(line)

        if lines and not self.hideLabel:
            header = self.headerText
            if not header:
                try:
                    header = pgettext("now/next: 'next' event label", "Next")
                except Exception:
                    header = _("Next") if "_" in globals() else "Next"
            if header:
                lines.insert(0, "%s%s" % (self.labelcolor, header))

        self.text = "\n".join(lines)
