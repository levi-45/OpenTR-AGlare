# -*- coding: utf-8 -*-

from datetime import datetime, timedelta
from time import localtime, mktime, strftime, time

from Components.Converter.Converter import Converter
from Components.Element import cached
from enigma import eEPGCache, eServiceReference


def _parse_bool(value):
    return str(value).strip().lower() in ("1", "yes", "true", "on")


class AglareEventList(Converter, object):
    def __init__(self, type):
        Converter.__init__(self, type)
        self.epgcache = eEPGCache.getInstance()
        self.primetime = 0
        self.primetimeHour = 20
        self.primetimeMinute = 15
        self.primetime_index = -1
        self.eventcount = 4
        self.beginOnly = False
        self.includeCurrent = False
        self.minEvent = 1
        self.showDuration = False
        self.timeFormat = "%H:%M"
        self.durationFormat = "%d min"

        if type:
            for token in str(type).split(","):
                token = token.strip()
                if not token or "=" not in token:
                    continue
                key, val = token.split("=", 1)
                k = key.strip().lower()
                v = val.strip()
                if k in ("eventcount", "count", "maxevents", "numberofitems"):
                    try:
                        self.eventcount = max(1, int(v))
                    except ValueError:
                        pass
                elif k == "primetime":
                    self.primetime = 1 if _parse_bool(v) else 0
                elif k == "primetimetime":
                    if ":" in v:
                        try:
                            hh, mm = v.split(":", 1)
                            h = int(hh.strip())
                            m = int(mm.strip())
                            if 0 <= h <= 23 and 0 <= m <= 59:
                                self.primetimeHour = h
                                self.primetimeMinute = m
                        except ValueError:
                            pass
                elif k == "beginonly":
                    self.beginOnly = _parse_bool(v)
                elif k == "includecurrent":
                    self.includeCurrent = _parse_bool(v)
                elif k == "skipcurrent":
                    self.includeCurrent = not _parse_bool(v)
                elif k == "minevent":
                    try:
                        self.minEvent = max(1, int(v))
                    except ValueError:
                        pass
                elif k == "showduration":
                    self.showDuration = _parse_bool(v)
                elif k == "timeformat":
                    if v:
                        self.timeFormat = v
                elif k == "durationformat":
                    if v:
                        self.durationFormat = v

    def _getServiceRef(self):
        ref = getattr(self.source, "service", None)
        if ref is None and hasattr(self.source, "getCurrentService"):
            try:
                ref = self.source.getCurrentService()
            except Exception:
                ref = None
        return ref

    def _getCurrentEvent(self):
        event = None
        if hasattr(self.source, "getCurrentEvent"):
            try:
                event = self.source.getCurrentEvent()
            except Exception:
                event = None
        if event is None:
            event = getattr(self.source, "event", None)
        return event

    def _formatDuration(self, dur):
        mins = int((dur or 0) / 60)
        try:
            return self.durationFormat % mins
        except Exception:
            return "%d min" % mins

    def _formatTuple(self, begin, dur, title):
        if begin is None or dur is None:
            return ("", "", "")
        if self.beginOnly:
            event_time = strftime(self.timeFormat, localtime(begin))
        else:
            end = begin + dur
            event_time = "%s - %s" % (
                strftime(self.timeFormat, localtime(begin)),
                strftime(self.timeFormat, localtime(end)),
            )
        return (event_time, title or "", self._formatDuration(dur))

    def _getEventTuple(self, event):
        try:
            return self._formatTuple(
                event.getBeginTime(),
                event.getDuration(),
                event.getEventName() or "",
            )
        except Exception:
            return ("", "", "")

    @cached
    def getContent(self):
        self.primetime_index = -1
        contentList = []
        seen_begins = set()
        seen_begins_order = []

        ref = self._getServiceRef()
        if ref is None or not self.epgcache:
            return contentList

        ref_str = ref.toString() if hasattr(ref, "toString") else str(ref)
        if not ref_str:
            return contentList

        now = int(time())
        current_event = self._getCurrentEvent()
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

        # Primary lookup: universal IBDT table query (works across OpenATV/OpenPLi/OpenBH/OpenViX)
        raw_events = None
        try:
            raw_events = self.epgcache.lookupEvent(["IBDT", (ref_str, 0, -1, -1)])
        except Exception:
            raw_events = None

        skip_upcoming = max(0, self.minEvent - 1) if not self.includeCurrent else 0
        if raw_events:
            for item in raw_events:
                if not item or len(item) < 4:
                    continue
                _ev_id, begin, dur, title = item[0], item[1], item[2], item[3]
                if begin is None or dur is None or not title:
                    continue
                if begin in seen_begins:
                    continue
                if not self.includeCurrent:
                    if begin <= now or (current_begin is not None and begin <= current_begin):
                        continue
                    if skip_upcoming > 0:
                        skip_upcoming -= 1
                        continue
                else:
                    if begin + dur <= now:
                        continue
                contentList.append(self._formatTuple(begin, dur, title))
                seen_begins.add(begin)
                seen_begins_order.append(begin)
                if len(contentList) >= self.eventcount:
                    break

        # Fallback lookup: OpenPLi NextEpgInfo style startTimeQuery
        if not contentList:
            query_start = current_end if (not self.includeCurrent and current_end > now) else now
            try:
                res = self.epgcache.startTimeQuery(eServiceReference(ref_str), query_start)
            except Exception:
                res = -1
            if not res:
                for _ in range(self.eventcount + 5):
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
                    if not self.includeCurrent and current_begin is not None and begin <= current_begin:
                        continue
                    if not self.includeCurrent and skip_upcoming > 0:
                        skip_upcoming -= 1
                        continue
                    contentList.append(self._formatTuple(begin, dur, title))
                    seen_begins.add(begin)
                    seen_begins_order.append(begin)
                    if len(contentList) >= self.eventcount:
                        break

        # Primetime lookup
        if self.primetime == 1:
            now_tm = localtime(now)
            dt = datetime(
                now_tm.tm_year,
                now_tm.tm_mon,
                now_tm.tm_mday,
                self.primetimeHour,
                self.primetimeMinute,
            )
            if now > mktime(dt.timetuple()):
                dt += timedelta(days=1)
            primeTime = int(mktime(dt.timetuple()))

            try:
                pt_event = self.epgcache.lookupEventTime(eServiceReference(ref_str), primeTime)
            except Exception:
                pt_event = None

            if pt_event:
                bt = pt_event.getBeginTime()
                if bt is not None:
                    if bt in seen_begins:
                        self.primetime_index = seen_begins_order.index(bt)
                    else:
                        pt_tuple = self._getEventTuple(pt_event)
                        if pt_tuple[1]:
                            if len(contentList) >= self.eventcount and self.eventcount > 1:
                                contentList[-1] = pt_tuple
                            else:
                                contentList.append(pt_tuple)
                            self.primetime_index = len(contentList) - 1

        return contentList

    content = property(getContent)

    @cached
    def getText(self):
        lines = []
        for item in self.getContent():
            if not item or not item[1]:
                continue
            if self.showDuration and item[2]:
                lines.append("%s  %s (%s)" % (item[0], item[1], item[2]))
            else:
                lines.append("%s  %s" % (item[0], item[1]))
        return "\n".join(lines)

    text = property(getText)

    def changed(self, what):
        if what[0] != self.CHANGED_SPECIFIC:
            Converter.changed(self, what)
