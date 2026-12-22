#!/usr/bin/python
# -*- coding: utf-8 -*-

from Components.Language import language
from Tools.Directories import resolveFilename, SCOPE_PLUGINS
import gettext
import os

from .version import PLUGIN_VERSION, __version__


SYSTEM_DIR = os.path.dirname(os.path.abspath(__file__))

DEBUG = False
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
    'Accept-Language': 'en-US,en;q=0.5',
    'Accept-Encoding': 'gzip, deflate',
    'Connection': 'keep-alive',
}

PluginLanguageDomain = 'Aglare'
PluginLanguagePath = 'Extensions/Aglare/locale'

isDreamOS = False
if os.path.exists("/var/lib/dpkg/status"):
    isDreamOS = True


def localeInit():
    locale_dir = resolveFilename(SCOPE_PLUGINS, PluginLanguagePath)
    if not locale_dir or not os.path.isdir(locale_dir):
        locale_dir = os.path.join(SYSTEM_DIR, "locale")
    if isDreamOS or not os.environ.get("LANGUAGE"):
        try:
            lang = language.getLanguage()
        except Exception:
            lang = ""
        if lang:
            short = lang.split("_")[0]
            os.environ["LANGUAGE"] = "%s:%s" % (lang, short) if "_" in lang else short
    gettext.bindtextdomain(PluginLanguageDomain, locale_dir)


def _(txt):
    if not txt:
        return ""
    t = gettext.dgettext(PluginLanguageDomain, txt)
    if t == txt:
        t = gettext.gettext(txt)
    return t


localeInit()
try:
    language.addCallback(localeInit)
except Exception:
    pass
