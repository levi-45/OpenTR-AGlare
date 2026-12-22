# -*- coding: utf-8 -*-
#!/usr/bin/python

import gettext
import ssl
import threading
from xml.etree.ElementTree import fromstring as cet_fromstring

try:
    from urllib.parse import quote as urllib_quote
    from urllib.request import Request, urlopen
except ImportError:
    from urllib import quote as urllib_quote  # type: ignore
    from urllib2 import Request, urlopen  # type: ignore

try:
    from twisted.internet import reactor  # type: ignore
except ImportError:
    reactor = None

from Components.ActionMap import ActionMap
from Components.config import (
    ConfigInteger,
    ConfigSelection,
    ConfigSubList,
    ConfigSubsection,
    ConfigText,
    config,
    configfile,
    getConfigListEntry,
)
from Components.ConfigList import ConfigListScreen
from Components.MenuList import MenuList
from Components.Sources.StaticText import StaticText

try:
    from enigma import (
        RT_HALIGN_LEFT,
        RT_VALIGN_CENTER,
        eListboxPythonMultiContent,
        getDesktop,
        gFont,
    )
except ImportError:
    RT_HALIGN_LEFT = 0
    RT_VALIGN_CENTER = 0
    eListboxPythonMultiContent = None
    getDesktop = None
    gFont = None

from Screens.MessageBox import MessageBox

try:
    from Screens.Screen import Screen
except ImportError:
    Screen = object

try:
    from skin import parameters as skinparameter
except ImportError:
    skinparameter = {}

try:
    from ..compiler import detect_image
except Exception:
    def detect_image():
        return "openatv"

try:
    from .. import _
except Exception:
    _ = gettext.gettext


def _get_desktop_width():
    try:
        if getDesktop is not None:
            w = getDesktop(0).size().width()
            if w:
                return w
    except Exception:
        pass
    try:
        from ..api_config import cfg
        if cfg and getattr(cfg.Resolution, "value", "FHD") == "WQHD":
            return 2560
    except Exception:
        pass
    return 1920


def _is_wqhd_screen():
    return _get_desktop_width() >= 2560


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


def _render_pill_button_source(source_name, x, y, w, bar_color, is_wqhd=False):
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
        '<widget source="%s" render="Label" position="%d,%d" size="%d,%d" font="Regular;%d" halign="center" valign="center" foregroundColor="#FFFFFF" transparent="1" zPosition="3" />'
        % (
            x, y, w, h, pill_rad,
            x, bar_y, w, bar_h, bar_color, bar_rad,
            source_name, x, y, w, text_h, fsize,
        )
    )


def _safe_call_from_thread(func, *args, **kwargs):
    if reactor and hasattr(reactor, "callFromThread"):
        reactor.callFromThread(func, *args, **kwargs)
    else:
        func(*args, **kwargs)


def _ensure_weather_config():
    if not hasattr(config, "plugins"):
        config.plugins = ConfigSubsection()
    if not hasattr(config.plugins, "WeatherPlugin"):
        config.plugins.WeatherPlugin = ConfigSubsection()
    wp = config.plugins.WeatherPlugin
    if not hasattr(wp, "entrycount"):
        wp.entrycount = ConfigInteger(0)
    if not hasattr(wp, "Entry"):
        wp.Entry = ConfigSubList()
    return wp


def _get_entries_list_skin(is_wqhd=False):
    if is_wqhd:
        return """
<screen name="MSNWeatherPluginEntriesListConfigScreen" position="center,center" size="1467,933" title="WeatherPlugin: List of Entries" backgroundColor="#0e141c" flags="wfNoBorder">
    <eLabel position="0,0" size="1467,7" backgroundColor="#FF6D00" zPosition="10" />
    <eLabel position="32,32" size="1403,869" backgroundColor="#131922" cornerRadius="16" zPosition="1" />
    <widget source="city" render="Label" position="53,53" size="933,53" font="Regular;34" foregroundColor="#FF6D00" halign="left" valign="center" transparent="1" zPosition="2" />
    <widget source="degreetype" render="Label" position="1000,53" size="413,53" font="Regular;34" foregroundColor="#FF6D00" halign="left" valign="center" transparent="1" zPosition="2" />
    <widget name="entrylist" position="53,120" size="1360,670" %(padding)s enableWrapAround="1" scrollbarMode="showOnDemand" %(scrollbar)s scrollbarWidth="13" transparent="1" zPosition="2" />
    <eLabel position="53,805" size="1360,2" backgroundColor="#222b35" zPosition="2" />
    %(btn_red)s
    %(btn_green)s
    %(btn_yellow)s
    %(btn_blue)s
</screen>""" % {
            "padding": _get_padding_attr(13, 6),
            "scrollbar": _get_scrollbar_attrs(),
            "btn_red": _render_pill_button_source("key_red", 53, 824, 310, "#E53935", True),
            "btn_green": _render_pill_button_source("key_green", 403, 824, 310, "#43A047", True),
            "btn_yellow": _render_pill_button_source("key_yellow", 753, 824, 310, "#FDD835", True),
            "btn_blue": _render_pill_button_source("key_blue", 1103, 824, 310, "#1E88E5", True),
        }

    return """
<screen name="MSNWeatherPluginEntriesListConfigScreen" position="center,center" size="1100,700" title="WeatherPlugin: List of Entries" backgroundColor="#0e141c" flags="wfNoBorder">
    <eLabel position="0,0" size="1100,5" backgroundColor="#FF6D00" zPosition="10" />
    <eLabel position="24,24" size="1052,652" backgroundColor="#131922" cornerRadius="12" zPosition="1" />
    <widget source="city" render="Label" position="40,40" size="700,40" font="Regular;26" foregroundColor="#FF6D00" halign="left" valign="center" transparent="1" zPosition="2" />
    <widget source="degreetype" render="Label" position="750,40" size="310,40" font="Regular;26" foregroundColor="#FF6D00" halign="left" valign="center" transparent="1" zPosition="2" />
    <widget name="entrylist" position="40,90" size="1020,502" %(padding)s enableWrapAround="1" scrollbarMode="showOnDemand" %(scrollbar)s scrollbarWidth="10" transparent="1" zPosition="2" />
    <eLabel position="40,604" size="1020,2" backgroundColor="#222b35" zPosition="2" />
    %(btn_red)s
    %(btn_green)s
    %(btn_yellow)s
    %(btn_blue)s
</screen>""" % {
        "padding": _get_padding_attr(10, 4),
        "scrollbar": _get_scrollbar_attrs(),
        "btn_red": _render_pill_button_source("key_red", 40, 618, 232, "#E53935", False),
        "btn_green": _render_pill_button_source("key_green", 302, 618, 232, "#43A047", False),
        "btn_yellow": _render_pill_button_source("key_yellow", 564, 618, 232, "#FDD835", False),
        "btn_blue": _render_pill_button_source("key_blue", 828, 618, 232, "#1E88E5", False),
    }


def _get_entry_config_skin(is_wqhd=False):
    if is_wqhd:
        return """
<screen name="MSNWeatherPluginEntryConfigScreen" position="center,center" size="1467,933" title="WeatherPlugin: Edit Entry" backgroundColor="#0e141c" flags="wfNoBorder">
    <eLabel position="0,0" size="1467,7" backgroundColor="#FF6D00" zPosition="10" />
    <eLabel position="32,32" size="1403,869" backgroundColor="#131922" cornerRadius="16" zPosition="1" />
    <widget name="config" position="53,60" size="1360,720" itemHeight="60" font="Regular;34" %(padding)s scrollbarMode="showOnDemand" %(scrollbar)s scrollbarWidth="13" transparent="1" zPosition="2" />
    <widget name="HelpWindow" position="53,770" size="1,1" zPosition="1" transparent="1" />
    <eLabel position="53,805" size="1360,2" backgroundColor="#222b35" zPosition="2" />
    %(btn_red)s
    %(btn_green)s
    %(btn_yellow)s
    %(btn_blue)s
</screen>""" % {
            "padding": _get_padding_attr(16, 0),
            "scrollbar": _get_scrollbar_attrs(),
            "btn_red": _render_pill_button_source("key_red", 53, 824, 310, "#E53935", True),
            "btn_green": _render_pill_button_source("key_green", 403, 824, 310, "#43A047", True),
            "btn_yellow": _render_pill_button_source("key_yellow", 753, 824, 310, "#FDD835", True),
            "btn_blue": _render_pill_button_source("key_blue", 1103, 824, 310, "#1E88E5", True),
        }

    return """
<screen name="MSNWeatherPluginEntryConfigScreen" position="center,center" size="1100,700" title="WeatherPlugin: Edit Entry" backgroundColor="#0e141c" flags="wfNoBorder">
    <eLabel position="0,0" size="1100,5" backgroundColor="#FF6D00" zPosition="10" />
    <eLabel position="24,24" size="1052,652" backgroundColor="#131922" cornerRadius="12" zPosition="1" />
    <widget name="config" position="40,45" size="1020,540" itemHeight="45" font="Regular;26" %(padding)s scrollbarMode="showOnDemand" %(scrollbar)s scrollbarWidth="10" transparent="1" zPosition="2" />
    <widget name="HelpWindow" position="40,580" size="1,1" zPosition="1" transparent="1" />
    <eLabel position="40,604" size="1020,2" backgroundColor="#222b35" zPosition="2" />
    %(btn_red)s
    %(btn_green)s
    %(btn_yellow)s
    %(btn_blue)s
</screen>""" % {
        "padding": _get_padding_attr(12, 0),
        "scrollbar": _get_scrollbar_attrs(),
        "btn_red": _render_pill_button_source("key_red", 40, 618, 232, "#E53935", False),
        "btn_green": _render_pill_button_source("key_green", 302, 618, 232, "#43A047", False),
        "btn_yellow": _render_pill_button_source("key_yellow", 564, 618, 232, "#FDD835", False),
        "btn_blue": _render_pill_button_source("key_blue", 828, 618, 232, "#1E88E5", False),
    }


def _get_search_screen_skin(is_wqhd=False):
    if is_wqhd:
        return """
<screen name="MSNWeatherPluginSearch" position="center,center" size="1467,933" title="MSN location search result" backgroundColor="#0e141c" flags="wfNoBorder">
    <eLabel position="0,0" size="1467,7" backgroundColor="#FF6D00" zPosition="10" />
    <eLabel position="32,32" size="1403,869" backgroundColor="#131922" cornerRadius="16" zPosition="1" />
    <widget name="entrylist" position="53,60" size="1360,720" %(padding)s enableWrapAround="1" scrollbarMode="showOnDemand" %(scrollbar)s scrollbarWidth="13" transparent="1" zPosition="2" />
    <eLabel position="53,805" size="1360,2" backgroundColor="#222b35" zPosition="2" />
    %(btn_red)s
    %(btn_green)s
</screen>""" % {
            "padding": _get_padding_attr(13, 6),
            "scrollbar": _get_scrollbar_attrs(),
            "btn_red": _render_pill_button_source("key_red", 53, 824, 310, "#E53935", True),
            "btn_green": _render_pill_button_source("key_green", 403, 824, 310, "#43A047", True),
        }

    return """
<screen name="MSNWeatherPluginSearch" position="center,center" size="1100,700" title="MSN location search result" backgroundColor="#0e141c" flags="wfNoBorder">
    <eLabel position="0,0" size="1100,5" backgroundColor="#FF6D00" zPosition="10" />
    <eLabel position="24,24" size="1052,652" backgroundColor="#131922" cornerRadius="12" zPosition="1" />
    <widget name="entrylist" position="40,45" size="1020,540" %(padding)s enableWrapAround="1" scrollbarMode="showOnDemand" %(scrollbar)s scrollbarWidth="10" transparent="1" zPosition="2" />
    <eLabel position="40,604" size="1020,2" backgroundColor="#222b35" zPosition="2" />
    %(btn_red)s
    %(btn_green)s
</screen>""" % {
        "padding": _get_padding_attr(10, 4),
        "scrollbar": _get_scrollbar_attrs(),
        "btn_red": _render_pill_button_source("key_red", 40, 618, 232, "#E53935", False),
        "btn_green": _render_pill_button_source("key_green", 302, 618, 232, "#43A047", False),
    }


def initWeatherPluginEntryConfig():
    wp = _ensure_weather_config()
    s = ConfigSubsection()
    s.city = ConfigText(default="Heidelberg", visible_width=100, fixed_size=False)
    s.degreetype = ConfigSelection(
        choices=[("C", _("metric system")), ("F", _("imperial system"))], default="C"
    )
    s.weatherlocationcode = ConfigText(default="", visible_width=100, fixed_size=False)
    wp.Entry.append(s)
    return s


def initConfig():
    wp = _ensure_weather_config()
    count = wp.entrycount.value
    if count > 0:
        for _idx in range(count):
            initWeatherPluginEntryConfig()


class MSNWeatherPluginEntriesListConfigScreen(Screen):
    skin = _get_entries_list_skin(False)

    def __init__(self, session):
        self.skin = _get_entries_list_skin(_is_wqhd_screen())
        Screen.__init__(self, session)
        self.session = session
        self.title = _("WeatherPlugin: List of Entries")
        self["city"] = StaticText(_("City"))
        self["degreetype"] = StaticText(_("System"))
        self["key_red"] = StaticText(_("Back"))
        self["key_green"] = StaticText(_("Add"))
        self["key_yellow"] = StaticText(_("Edit"))
        self["key_blue"] = StaticText(_("Delete"))
        self["entrylist"] = WeatherPluginEntryList([])
        self["actions"] = ActionMap(
            ["WizardActions", "MenuActions", "ShortcutActions"],
            {
                "ok": self.keyOK,
                "back": self.keyClose,
                "red": self.keyClose,
                "green": self.keyGreen,
                "yellow": self.keyYellow,
                "blue": self.keyDelete,
            },
            -1,
        )
        self.updateList()

    def updateList(self):
        self["entrylist"].buildList()

    def keyClose(self):
        self.close(-1, None)

    def keyGreen(self):
        self.session.openWithCallback(
            self.updateList, MSNWeatherPluginEntryConfigScreen, None
        )

    def keyOK(self):
        try:
            sel = self["entrylist"].l.getCurrentSelection()[0]
        except Exception:
            sel = None

        self.close(self["entrylist"].getCurrentIndex(), sel)

    def keyYellow(self):
        try:
            sel = self["entrylist"].l.getCurrentSelection()[0]
        except Exception:
            sel = None

        if sel is not None:
            self.session.openWithCallback(
                self.updateList, MSNWeatherPluginEntryConfigScreen, sel
            )

    def keyDelete(self):
        try:
            sel = self["entrylist"].l.getCurrentSelection()[0]
        except Exception:
            sel = None

        if sel is not None:
            self.session.openWithCallback(
                self.deleteConfirm,
                MessageBox,
                _("Really delete this WeatherPlugin Entry?"),
            )

    def deleteConfirm(self, result):
        if not result:
            return
        wp = _ensure_weather_config()
        sel = self["entrylist"].l.getCurrentSelection()[0]
        if wp.entrycount.value > 0:
            wp.entrycount.value -= 1
            wp.entrycount.save()
        if sel in wp.Entry:
            wp.Entry.remove(sel)
        wp.Entry.save()
        wp.save()
        configfile.save()
        self.updateList()


class WeatherPluginEntryList(MenuList):
    def __init__(self, entries_list, enableWrapAround=True):
        MenuList.__init__(self, entries_list, enableWrapAround, eListboxPythonMultiContent)
        w = _get_desktop_width()
        fs1 = 20 if w < 1920 else (40 if w >= 2560 else 30)
        fs2 = 18 if w < 1920 else (37 if w >= 2560 else 28)
        font1, size1 = skinparameter.get(
            "WeatherPluginEntryListFont1", ("Regular", fs1)
        )
        font2, size2 = skinparameter.get(
            "WeatherPluginEntryListFont2", ("Regular", fs2)
        )
        if gFont is not None and getattr(self, "l", None) is not None:
            self.l.setFont(0, gFont(font1, size1))
            self.l.setFont(1, gFont(font2, size2))

    def postWidgetCreate(self, instance):
        MenuList.postWidgetCreate(self, instance)
        w = _get_desktop_width()
        item_h = 67 if w >= 2560 else (50 if w >= 1920 else 30)
        instance.setItemHeight(item_h)

    def getCurrentIndex(self):
        return self.instance.getCurrentIndex()

    def buildList(self):
        wp = _ensure_weather_config()
        entries = []
        w = _get_desktop_width()
        if w < 1920:
            x1, y1, w1, h1 = skinparameter.get("WeatherPluginCity", (5, 0, 400, 30))
            x2, y2, w2, h2 = skinparameter.get("WeatherPluginDegreetype", (410, 0, 80, 30))
        elif w >= 2560:
            x1, y1, w1, h1 = skinparameter.get("WeatherPluginCity", (13, 0, 933, 67))
            x2, y2, w2, h2 = skinparameter.get("WeatherPluginDegreetype", (960, 0, 133, 67))
        else:
            x1, y1, w1, h1 = skinparameter.get("WeatherPluginCity", (10, 0, 700, 50))
            x2, y2, w2, h2 = skinparameter.get("WeatherPluginDegreetype", (770, 0, 100, 50))

        text_type = getattr(eListboxPythonMultiContent, "TYPE_TEXT", 0)
        for c in wp.Entry:
            res = [
                c,
                (
                    text_type,
                    x1,
                    y1,
                    w1,
                    h1,
                    1,
                    RT_HALIGN_LEFT | RT_VALIGN_CENTER,
                    str(c.city.value),
                ),
                (
                    text_type,
                    x2,
                    y2,
                    w2,
                    h2,
                    1,
                    RT_HALIGN_LEFT | RT_VALIGN_CENTER,
                    str(c.degreetype.value),
                ),
            ]
            entries.append(res)

        self.list = entries
        self.l.setList(entries)
        self.moveToIndex(0)


class MSNWeatherPluginEntryConfigScreen(ConfigListScreen, Screen):
    skin = _get_entry_config_skin(False)

    def __init__(self, session, entry):
        self.skin = _get_entry_config_skin(_is_wqhd_screen())
        Screen.__init__(self, session)
        self.session = session
        self.title = _("WeatherPlugin: Edit Entry")
        self["actions"] = ActionMap(
            ["SetupActions", "ColorActions"],
            {
                "green": self.keySave,
                "red": self.keyCancel,
                "blue": self.keyDelete,
                "yellow": self.searchLocation,
                "cancel": self.keyCancel,
                "ok": self.keyOK,
            },
            -2,
        )
        self["key_red"] = StaticText(_("Cancel"))
        self["key_green"] = StaticText(_("OK"))
        self["key_blue"] = StaticText(_("Delete"))
        self["key_yellow"] = StaticText(_("Search Code"))
        if entry is None:
            self.newmode = 1
            self.current = initWeatherPluginEntryConfig()
        else:
            self.newmode = 0
            self.current = entry
        cfglist = [
            getConfigListEntry(_("City"), self.current.city),
            getConfigListEntry(_("Location code"), self.current.weatherlocationcode),
            getConfigListEntry(_("System"), self.current.degreetype),
        ]
        ConfigListScreen.__init__(self, cfglist, session)

    def searchLocation(self):
        city = (self.current.city.value or "").strip()
        if not city:
            self.session.open(
                MessageBox,
                _("You need to enter a valid city name before you can search for the location code."),
                MessageBox.TYPE_ERROR,
            )
            return

        language = config.osd.language.value.replace("_", "-")
        if language == "en-EN":
            language = "en-US"
        elif language == "no-NO":
            language = "nn-NO"
        url = (
            "https://weather.service.msn.com/find.aspx?src=windows&outputview=search&weasearchstr=%s&culture=%s"
            % (urllib_quote(city), urllib_quote(language))
        )

        def _fetch():
            try:
                ctx = None
                try:
                    ctx = ssl.create_default_context()
                    ctx.check_hostname = False
                    ctx.verify_mode = ssl.CERT_NONE
                except Exception:
                    pass
                req = Request(
                    url,
                    headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
                )
                resp = urlopen(req, timeout=10, context=ctx) if ctx is not None else urlopen(req, timeout=10)
                body = resp.read().decode("utf-8", errors="ignore")
                _safe_call_from_thread(self.xmlCallback, body)
            except Exception as err:
                _safe_call_from_thread(self.error, err)

        threading.Thread(target=_fetch, daemon=True).start()

    def keySave(self):
        wp = _ensure_weather_config()
        if self.current.city.value != "" and self.current.weatherlocationcode.value != "":
            if self.newmode == 1:
                wp.entrycount.value = wp.entrycount.value + 1
                wp.entrycount.save()
            ConfigListScreen.keySave(self)
            wp.save()
            configfile.save()
            self.close()
        elif self.current.city.value == "":
            self.session.open(
                MessageBox, _("Please enter a valid city name."), MessageBox.TYPE_ERROR
            )
        else:
            self.session.open(
                MessageBox,
                _("Please enter a valid location code for the city."),
                MessageBox.TYPE_ERROR,
            )

    def keyCancel(self):
        wp = _ensure_weather_config()
        if self.newmode == 1 and self.current in wp.Entry:
            wp.Entry.remove(self.current)
        ConfigListScreen.cancelConfirm(self, True)

    def keyOK(self):
        cur = self["config"].getCurrent()
        if not cur:
            return
        text = cur[1].value
        try:
            from ..AglareTVKeyboard import AglareTVKeyboard as VirtualKeyBoard
        except ImportError:
            from Screens.VirtualKeyBoard import VirtualKeyBoard

        if cur[1] is self.current.city:
            title = _("Please enter a valid city name.")
            self.session.openWithCallback(
                self.VirtualKeyBoardCallBack, VirtualKeyBoard, title=title, text=text
            )
        elif cur[1] is self.current.weatherlocationcode:
            title = _("Please enter a valid location code for the city.")
            self.session.openWithCallback(
                self.VirtualKeyBoardCallBack, VirtualKeyBoard, title=title, text=text
            )

    def VirtualKeyBoardCallBack(self, callback):
        try:
            if callback is not None:
                self["config"].getCurrent()[1].value = callback
        except Exception:
            pass

    def keyDelete(self):
        if self.newmode == 1:
            self.keyCancel()
        else:
            self.session.openWithCallback(
                self.deleteConfirm,
                MessageBox,
                _("Really delete this WeatherPlugin Entry?"),
            )

    def deleteConfirm(self, result):
        if not result:
            return
        wp = _ensure_weather_config()
        if wp.entrycount.value > 0:
            wp.entrycount.value = wp.entrycount.value - 1
            wp.entrycount.save()
        if self.current in wp.Entry:
            wp.Entry.remove(self.current)
        wp.Entry.save()
        wp.save()
        configfile.save()
        self.close()

    def xmlCallback(self, xmlstring):
        if xmlstring:
            errormessage = ""
            try:
                root = cet_fromstring(xmlstring)
            except Exception as err:
                self.session.open(MessageBox, str(err), MessageBox.TYPE_ERROR)
                return
            for childs in root:
                if childs.tag == "weather" and "errormessage" in childs.attrib:
                    errormessage = str(childs.attrib.get("errormessage") or "")
                    break

            if errormessage:
                self.session.open(MessageBox, errormessage, MessageBox.TYPE_ERROR)
            else:
                self.session.openWithCallback(
                    self.searchCallback, MSNWeatherPluginSearch, xmlstring
                )

    def error(self, error=None):
        if error is not None:
            print("[WeatherSearch] Error: %s" % error)

    def searchCallback(self, result):
        if result:
            self.current.weatherlocationcode.value = result[0]
            self.current.city.value = result[1]


class MSNWeatherPluginSearch(Screen):
    skin = _get_search_screen_skin(False)

    def __init__(self, session, xmlstring):
        self.skin = _get_search_screen_skin(_is_wqhd_screen())
        Screen.__init__(self, session)
        self.session = session
        self.title = _("MSN location search result")
        self["key_red"] = StaticText(_("Back"))
        self["key_green"] = StaticText(_("OK"))
        self["entrylist"] = MSNWeatherPluginSearchResultList([])
        self["actions"] = ActionMap(
            ["WizardActions", "MenuActions", "ShortcutActions"],
            {
                "ok": self.keyOK,
                "green": self.keyOK,
                "back": self.keyClose,
                "red": self.keyClose,
            },
            -1,
        )
        self.updateList(xmlstring)

    def updateList(self, xmlstring):
        self["entrylist"].buildList(xmlstring)

    def keyClose(self):
        self.close(None)

    def keyOK(self):
        try:
            sel = self["entrylist"].l.getCurrentSelection()[0]
        except Exception:
            sel = None

        self.close(sel)


class MSNWeatherPluginSearchResultList(MenuList):
    def __init__(self, entries_list, enableWrapAround=True):
        MenuList.__init__(self, entries_list, enableWrapAround, eListboxPythonMultiContent)
        w = _get_desktop_width()
        fs1 = 20 if w < 1920 else (40 if w >= 2560 else 30)
        fs2 = 18 if w < 1920 else (37 if w >= 2560 else 28)
        font1, size1 = skinparameter.get(
            "WeatherPluginSearchResultListFont1", ("Regular", fs1)
        )
        font2, size2 = skinparameter.get(
            "WeatherPluginSearchResultListFont2", ("Regular", fs2)
        )
        if gFont is not None and getattr(self, "l", None) is not None:
            self.l.setFont(0, gFont(font1, size1))
            self.l.setFont(1, gFont(font2, size2))

    def postWidgetCreate(self, instance):
        MenuList.postWidgetCreate(self, instance)
        w = _get_desktop_width()
        item_h = 80 if w >= 2560 else (60 if w >= 1920 else 45)
        instance.setItemHeight(item_h)

    def getCurrentIndex(self):
        return self.instance.getCurrentIndex()

    def buildList(self, xml):
        root = cet_fromstring(xml)
        entries = []
        w = _get_desktop_width()
        if w < 1920:
            x1, y1, w1, h1 = skinparameter.get("WeatherPluginSearchlocation", (5, 0, 500, 22))
            x2, y2, w2, h2 = skinparameter.get("WeatherPluginSearchresult", (5, 22, 500, 22))
        elif w >= 2560:
            x1, y1, w1, h1 = skinparameter.get("WeatherPluginSearchlocation", (13, 0, 640, 80))
            x2, y2, w2, h2 = skinparameter.get("WeatherPluginSearchresult", (667, 0, 680, 80))
        else:
            x1, y1, w1, h1 = skinparameter.get("WeatherPluginSearchlocation", (10, 0, 480, 60))
            x2, y2, w2, h2 = skinparameter.get("WeatherPluginSearchresult", (500, 0, 510, 60))

        text_type = getattr(eListboxPythonMultiContent, "TYPE_TEXT", 0)
        for childs in root:
            if childs.tag == "weather":
                searchlocation = str(childs.attrib.get("weatherlocationname") or "")
                searchresult = str(childs.attrib.get("weatherfullname") or "")
                weatherlocationcode = str(childs.attrib.get("weatherlocationcode") or "")
                res = [
                    (weatherlocationcode, searchlocation),
                    (
                        text_type,
                        x1,
                        y1,
                        w1,
                        h1,
                        1,
                        RT_HALIGN_LEFT | RT_VALIGN_CENTER,
                        searchlocation,
                    ),
                    (
                        text_type,
                        x2,
                        y2,
                        w2,
                        h2,
                        1,
                        RT_HALIGN_LEFT | RT_VALIGN_CENTER,
                        searchresult,
                    ),
                ]
                entries.append(res)

        self.list = entries
        self.l.setList(entries)
        self.moveToIndex(0)
