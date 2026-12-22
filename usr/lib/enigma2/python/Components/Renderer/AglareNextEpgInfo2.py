# -*- coding: utf-8 -*-
# <widget source="ServiceEvent" render="AglareNextEpgInfo2" position="970,670" size="920,280" zPosition="3" font="Regular; 26" transparent="1" backgroundColor="background" NumberOfItems="12" timeColor="yellow" />

try:
    import builtins
except ImportError:
    import __builtin__ as builtins  # type: ignore

from time import localtime, strftime, time

from Components.Renderer.Renderer import Renderer
from Components.VariableText import VariableText
from enigma import eEPGCache, eLabel, eServiceReference
from skin import parseColor


def _next_label():
    pgettext_fn = getattr(builtins, "pgettext", None)
    if callable(pgettext_fn):
        try:
            return pgettext_fn("now/next: 'next' event label", "Next")
        except Exception:
            pass
    tr_fn = getattr(builtins, "_", None)
    if callable(tr_fn):
        try:
            return tr_fn("Next")
        except Exception:
            pass
    return "Next"


def _color_code(value):
    try:
        return r"\c%08x" % parseColor(value).argb()
    except Exception:
        return ""


def _parse_bool_int(value):
    s = str(value).strip().lower()
    if s in ("1", "yes", "true", "on"):
        return 1
    if s in ("0", "no", "false", "off"):
        return 0
    try:
        return 1 if int(s) else 0
    except ValueError:
        return 0


class AglareNextEpgInfo2(Renderer, VariableText):
    GUI_WIDGET = eLabel

    def __init__(self):
        Renderer.__init__(self)
        VariableText.__init__(self)
        self.epgcache = eEPGCache.getInstance()
        self.numberOfItems = 1
        self.hideLabel = 0
        self.timecolor = ""
        self.labelcolor = ""
        self.foregroundColor = r"\c00f0f0f0"
        self.numOfSpaces = 1

    def _fetchUpcomingEvents(self, ref_str, current_event):
        events = []
        if not self.epgcache or not ref_str:
            return events

        now = int(time())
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

        # 1. Primary: universal IBDT table query (OpenATV + OpenPLi + OpenBH + OpenViX)
        raw_events = None
        try:
            raw_events = self.epgcache.lookupEvent(["IBDT", (ref_str, 0, -1, -1)])
        except Exception:
            raw_events = None

        if raw_events:
            for item in raw_events:
                if not item or len(item) < 4:
                    continue
                _ev_id, begin, _dur, title = item[0], item[1], item[2], item[3]
                if begin is None or not title:
                    continue
                if begin in seen_begins:
                    continue
                if begin <= now or (current_begin is not None and begin <= current_begin):
                    continue
                events.append((begin, title))
                seen_begins.add(begin)
                if len(events) >= self.numberOfItems:
                    return events

        # 2. Fallback 1: OpenPLi / OpenBH NextEpgInfo startTimeQuery
        query_start = current_end if current_end > now else now
        try:
            res = self.epgcache.startTimeQuery(eServiceReference(ref_str), query_start)
        except Exception:
            res = -1

        if not res:
            for _ in range(self.numberOfItems + 5):
                event = self.epgcache.getNextTimeEntry()
                if event is None:
                    break
                try:
                    begin = event.getBeginTime()
                    title = event.getEventName() or ""
                except Exception:
                    continue
                if begin is None or not title:
                    continue
                if begin in seen_begins:
                    continue
                if current_begin is not None and begin <= current_begin:
                    continue
                events.append((begin, title))
                seen_begins.add(begin)
                if len(events) >= self.numberOfItems:
                    return events

        # 3. Fallback 2: OpenATV NextEpgInfo single-next lookup (query type 1 = next event)
        if not events:
            try:
                next_raw = self.epgcache.lookupEvent(["IBDT", (ref_str, 1, -1)])
                if next_raw:
                    for item in next_raw:
                        if not item or len(item) < 4:
                            continue
                        begin, title = item[1], item[3]
                        if begin is not None and title:
                            events.append((begin, title))
                            if len(events) >= self.numberOfItems:
                                break
            except Exception:
                pass

        return events

    def changed(self, what):
        if what and what[0] == self.CHANGED_CLEAR:
            self.text = ""
            return

        self.text = ""
        if not self.source or not self.epgcache:
            return

        reference = getattr(self.source, "service", None)
        if reference is None and hasattr(self.source, "getCurrentService"):
            try:
                reference = self.source.getCurrentService()
            except Exception:
                reference = None
        if not reference:
            return

        ref_str = reference.toString() if hasattr(reference, "toString") else str(reference)
        if not ref_str:
            return

        current_event = None
        if hasattr(self.source, "getCurrentEvent"):
            try:
                current_event = self.source.getCurrentEvent()
            except Exception:
                current_event = None
        if current_event is None:
            current_event = getattr(self.source, "event", None)

        events = self._fetchUpcomingEvents(ref_str, current_event)
        if not events:
            return

        spaces = " " * self.numOfSpaces
        t_col = self.timecolor or self.foregroundColor
        l_col = self.labelcolor or self.foregroundColor
        f_col = self.foregroundColor

        if self.numberOfItems == 1:
            begin, title = events[0]
            if self.hideLabel:
                self.text = "%s%s%s%s%s" % (
                    t_col,
                    strftime("%H:%M", localtime(begin)),
                    spaces,
                    f_col,
                    title,
                )
            else:
                self.text = "%s%s:%s%s%s" % (
                    l_col,
                    _next_label(),
                    spaces,
                    f_col,
                    title,
                )
        else:
            lines = []
            for begin, title in events:
                lines.append(
                    "%s%s%s%s%s"
                    % (
                        t_col,
                        strftime("%H:%M", localtime(begin)),
                        spaces,
                        f_col,
                        title,
                    )
                )
            if lines and not self.hideLabel:
                lines.insert(0, "%s%s:" % (l_col, _next_label()))
            self.text = "\n".join(lines)

    def applySkin(self, desktop, parent):
        attribs = []
        has_nowrap = False
        for attrib, value in self.skinAttributes:
            if attrib in ("NumberOfItems", "maxEvents"):
                try:
                    self.numberOfItems = max(1, int(value))
                except ValueError:
                    pass
            elif attrib == "noLabel":
                self.hideLabel = _parse_bool_int(value)
            elif attrib == "numOfSpaces":
                try:
                    self.numOfSpaces = max(0, int(value))
                except ValueError:
                    pass
            elif attrib == "timeColor":
                c = _color_code(value)
                if c:
                    self.timecolor = c
            elif attrib == "labelColor":
                c = _color_code(value)
                if c:
                    self.labelcolor = c
            elif attrib in ("foregroundColor", "titleColor"):
                c = _color_code(value)
                if c:
                    self.foregroundColor = c
            elif attrib == "noWrap":
                has_nowrap = True
                attribs.append((attrib, value))
            else:
                attribs.append((attrib, value))

        if self.numberOfItems > 1 and not has_nowrap:
            attribs.append(("noWrap", "1"))

        if not self.timecolor:
            self.timecolor = self.foregroundColor
        if not self.labelcolor:
            self.labelcolor = self.foregroundColor

        self.skinAttributes = attribs
        return Renderer.applySkin(self, desktop, parent)

    def hex2strColor(self, rgb):
        return "%08x" % rgb

    def formatColorString(self, color):
        if color:
            return r"\c%s" % color
        return self.foregroundColor
