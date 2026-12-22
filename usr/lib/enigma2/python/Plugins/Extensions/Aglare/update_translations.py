#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
##############################################################################
Generic Translation Management Script for Enigma2 Plugins
Created by: Lululla
Pure-Python gettext AST extractor, PO merger, GNU .mo compiler,
and optional Google Translate auto-translation for missing strings.
##############################################################################
"""
import argparse
import ast
import gzip
import hashlib
import json
import re
import socket
import struct
import time
from json import loads
from os import listdir, makedirs, walk
from os.path import abspath, basename, dirname, exists, isdir, join, relpath
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET

# ============================================================
# PLUGIN CONFIGURATION (auto-detected from folder name or __init__.py)
# ============================================================
PLUGIN_DIR = dirname(abspath(__file__))
PLUGIN_NAME = basename(PLUGIN_DIR)

init_file = join(PLUGIN_DIR, "__init__.py")
if exists(init_file):
    try:
        with open(init_file, "r", encoding="utf-8-sig") as f:
            _init_content = f.read()
        _match = re.search(
            r'^PluginLanguageDomain\s*=\s*["\']([^"\']+)["\']',
            _init_content,
            re.MULTILINE,
        )
        if _match:
            PLUGIN_NAME = _match.group(1)
            print("Detected PluginLanguageDomain = '{}' from __init__.py".format(PLUGIN_NAME))
        else:
            print("PluginLanguageDomain not found in __init__.py, using folder name: {}".format(PLUGIN_NAME))
    except Exception as exc:
        print("Warning: could not read __init__.py: {}, using folder name: {}".format(exc, PLUGIN_NAME))
else:
    print("__init__.py not found, using folder name: {}".format(PLUGIN_NAME))

LOCALE_DIR = join(PLUGIN_DIR, "locale")
POT_FILE = join(LOCALE_DIR, "{}.pot".format(PLUGIN_NAME))

# ============================================================
# GOOGLE TRANSLATE MODULE CONFIGURATION
# ============================================================
TRANSLATE_API_URL = "https://translate.googleapis.com/translate_a/single"
REQUEST_TIMEOUT = 8
MAX_CHARS_PER_REQUEST = 2000
CACHE_FILE = join(PLUGIN_DIR, "translation_cache.json")
ENABLE_LOGGING = True
DEBUG = False

# Omit compressed Accept-Encoding so urllib returns plain UTF-8 JSON directly.
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "application/json,text/html,application/xhtml+xml,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
    "Connection": "keep-alive",
}

GOOGLE_LANG_MAP = {
    "en": None,
    "en_gb": None,
    "en_us": None,
    "zh": "zh-CN",
    "zh_cn": "zh-CN",
    "zh_sg": "zh-CN",
    "zh_tw": "zh-TW",
    "zh_hk": "zh-TW",
    "pt_br": "pt-BR",
    "pt_pt": "pt",
    "sr_latn": "sr",
    "sq_al": "sq",
    "he": "iw",
    "nb": "no",
    "fil": "tl",
}

_PLACEHOLDER_RE = re.compile(
    r"(%\([A-Za-z0-9_]+\)[#0\- +]*\d*(?:\.\d+)?[diouxXeEfFgGcrs%]"
    r"|%[#0\- +]*\d*(?:\.\d+)?[diouxXeEfFgGcrs%]"
    r"|\{[A-Za-z0-9_.:!-]*\}"
    r"|[\r\n\t]+)"
)

STANDARD_LANGUAGES = [
    "af", "am", "ar", "az", "be", "bg", "bn", "bs", "ca", "cs", "cy", "da",
    "de", "el", "en", "en_GB", "eo", "es", "et", "eu", "fa", "fi", "fr", "fy",
    "ga", "gd", "gl", "gu", "he", "hi", "hr", "hu", "hy", "id", "is", "it",
    "ja", "ka", "kk", "km", "kn", "ko", "ku", "ky", "lt", "lv", "mk", "ml",
    "mn", "mr", "ms", "mt", "my", "nb", "ne", "nl", "no", "oc", "or", "pa",
    "pl", "ps", "pt", "pt_BR", "pt_PT", "ro", "ru", "si", "sk", "sl", "sq",
    "sq_AL", "sr", "sr_Latn", "sv", "sw", "ta", "te", "tg", "th", "tk", "tl",
    "tr", "tt", "ug", "uk", "ur", "uz", "vi", "yi", "zh", "zh_CN", "zh_HK",
    "zh_SG", "zh_TW",
]

# ============================================================
# TRANSLATION CACHE
# ============================================================
_translation_cache = {}
_cache_hits = 0
_cache_misses = 0
_cache_dirty = False


def _log(message):
    if ENABLE_LOGGING and DEBUG:
        print("[Translate][{:.2f}] {}".format(time.time(), message))


def _normalize_google_lang(target_lang):
    """Map Enigma2/POSIX locale codes to Google Translate codes (None = skip)."""
    if not target_lang:
        return "en"
    key = target_lang.strip().lower().replace("-", "_")
    if key in GOOGLE_LANG_MAP:
        return GOOGLE_LANG_MAP[key]
    return key.replace("_", "-")


def _protect_placeholders(text):
    """Replace printf/brace format tokens and linebreaks with stable tokens."""
    tokens = []

    def _sub(match):
        idx = len(tokens)
        tokens.append(match.group(0))
        return "[[PH_{}]]".format(idx)

    protected = _PLACEHOLDER_RE.sub(_sub, text)
    return protected, tokens


def _restore_placeholders(text, tokens):
    """Restore placeholder tokens in translated text cleanly."""
    restored = text
    for idx, original in enumerate(tokens):
        token = "[[PH_{}]]".format(idx)
        if token in restored:
            restored = restored.replace(token, original, 1)
        else:
            pattern = re.compile(r"\[\[\s*PH_{}\s*\]\]".format(idx), re.IGNORECASE)
            restored = pattern.sub(lambda _m, orig=original: orig, restored, count=1)
    return restored


def _get_system_language():
    """Return current system language code."""
    try:
        from Components.config import config
        lang = config.misc.language.value
        return lang or "en"
    except Exception:
        from os import environ
        return environ.get("LANG", "en_US.UTF-8").split(".")[0] or "en"


def _to_unicode(text):
    if text is None:
        return ""
    if isinstance(text, str):
        return text
    if isinstance(text, bytes):
        return text.decode("utf-8", errors="ignore")
    return str(text)


def _is_arabic_char(char):
    code = ord(char)
    return (
        0x0600 <= code <= 0x06FF
        or 0x0750 <= code <= 0x077F
        or 0x08A0 <= code <= 0x08FF
        or 0xFB50 <= code <= 0xFDFF
        or 0xFE70 <= code <= 0xFEFF
    )


def _is_text_arabic(text):
    text_unicode = _to_unicode(text)
    if not text_unicode:
        return False
    total_letters = 0
    arabic_letters = 0
    for char in text_unicode:
        if char.isalpha():
            total_letters += 1
            if _is_arabic_char(char):
                arabic_letters += 1
    if total_letters == 0:
        return False
    return (float(arabic_letters) / float(total_letters)) >= 0.6


def _get_cache_key(text, target_lang):
    key_string = "{}:{}".format(target_lang, text).encode("utf-8")
    return hashlib.md5(key_string).hexdigest()


def _cache_translation(text, target_lang, translated):
    global _cache_dirty
    cache_key = _get_cache_key(text, target_lang)
    _translation_cache[cache_key] = translated
    _cache_dirty = True
    return translated


def _get_cached_translation(text, target_lang):
    global _cache_hits, _cache_misses
    cache_key = _get_cache_key(text, target_lang)
    if cache_key in _translation_cache:
        _cache_hits += 1
        return _translation_cache[cache_key]
    _cache_misses += 1
    return None


def save_cache_to_disk():
    global _cache_dirty
    if not _cache_dirty:
        return
    try:
        cache_dir = dirname(CACHE_FILE)
        if not exists(cache_dir):
            makedirs(cache_dir, exist_ok=True)
        with open(CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(_translation_cache, f, ensure_ascii=False, indent=2)
        _log("Cache saved ({} entries)".format(len(_translation_cache)))
        _cache_dirty = False
    except Exception as exc:
        _log("Error saving cache: {}".format(exc))


def load_cache_from_disk():
    global _translation_cache
    if exists(CACHE_FILE):
        try:
            with open(CACHE_FILE, "r", encoding="utf-8-sig") as f:
                _translation_cache = json.load(f)
            _log("Cache loaded ({} entries)".format(len(_translation_cache)))
        except Exception as exc:
            _log("Error loading cache: {}".format(exc))
            _translation_cache = {}
    else:
        _translation_cache = {}


def translate_text(text, target_lang=None, use_cache=True):
    """Translate text via Google Translate while preserving placeholders and whitespace."""
    if not text:
        return ""
    text_unicode = _to_unicode(text)
    if target_lang is None:
        target_lang = _get_system_language()
    api_lang = _normalize_google_lang(target_lang)
    if api_lang is None:
        return text_unicode
    if _is_text_arabic(text_unicode):
        return text_unicode

    if use_cache:
        cached = _get_cached_translation(text_unicode, api_lang)
        if cached is not None:
            return cached

    lead_ws = text_unicode[: len(text_unicode) - len(text_unicode.lstrip(" "))]
    trail_ws = text_unicode[len(text_unicode.rstrip(" ")) :]
    core = text_unicode.strip(" ")
    if not core:
        return text_unicode

    protected, tokens = _protect_placeholders(core)
    if len(protected) > MAX_CHARS_PER_REQUEST:
        protected = protected[:MAX_CHARS_PER_REQUEST]

    params = {
        "client": "gtx",
        "sl": "auto",
        "tl": api_lang,
        "dt": "t",
        "q": protected,
    }
    try:
        url = "{}?{}".format(TRANSLATE_API_URL, urlencode(params))
        req = Request(url)
        for key, value in HEADERS.items():
            req.add_header(key, value)
        socket.setdefaulttimeout(REQUEST_TIMEOUT)
        response = urlopen(req, timeout=REQUEST_TIMEOUT)
        raw_data = response.read()
        encoding = (response.headers.get("Content-Encoding") or "").lower()
        if "gzip" in encoding:
            raw_data = gzip.decompress(raw_data)
        if isinstance(raw_data, bytes):
            raw_data = raw_data.decode("utf-8")
        data = loads(raw_data)
        translated_parts = []
        if isinstance(data, list) and data and isinstance(data[0], list):
            for item in data[0]:
                if item and isinstance(item, list) and item[0]:
                    translated_parts.append(item[0])
        translated_core = "".join(translated_parts)
        if not translated_core:
            return text_unicode
        restored = _restore_placeholders(translated_core, tokens).strip(" ")
        final_text = "{}{}{}".format(lead_ws, restored, trail_ws)
        if use_cache:
            _cache_translation(text_unicode, api_lang, final_text)
        return final_text
    except Exception as exc:
        _log("Translation error ({}): {}".format(api_lang, exc))
        return text_unicode
    finally:
        socket.setdefaulttimeout(None)


# ============================================================
# PURE-PYTHON PO / POT / MO SERIALIZATION
# ============================================================

def _po_escape(text):
    """Escape a Python string for double-quoted PO syntax."""
    return (
        text.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\t", "\\t")
        .replace("\r", "\\r")
        .replace("\n", "\\n")
    )


def _po_unescape(text):
    """Unescape a double-quoted PO string body into a Python string."""
    out = []
    i = 0
    length = len(text)
    while i < length:
        ch = text[i]
        if ch == "\\" and i + 1 < length:
            nxt = text[i + 1]
            if nxt == "n":
                out.append("\n")
            elif nxt == "t":
                out.append("\t")
            elif nxt == "r":
                out.append("\r")
            elif nxt == '"':
                out.append('"')
            elif nxt == "\\":
                out.append("\\")
            else:
                out.append(nxt)
            i += 2
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def _format_po_field(keyword, value):
    """Format msgid/msgstr using GNU gettext multiline splitting when appropriate."""
    if not value:
        return '{} ""\n'.format(keyword)
    if "\n" not in value:
        return '{} "{}"\n'.format(keyword, _po_escape(value))
    lines = ['{} ""\n'.format(keyword)]
    parts = value.split("\n")
    for idx, part in enumerate(parts):
        suffix = "\n" if idx < len(parts) - 1 else ""
        segment = part + suffix
        if segment:
            lines.append('"{}"\n'.format(_po_escape(segment)))
    return "".join(lines)


def _default_header_text(plugin_name, lang_code=None, is_pot=False):
    lang_line = "" if is_pot or not lang_code else lang_code
    team = "ekekaz@gmail.com [lululla]" if is_pot else "{} <ekekaz@gmail.com>".format(lang_code)
    return (
        "Project-Id-Version: {}\n"
        "Report-Msgid-Bugs-To: \n"
        "POT-Creation-Date: \n"
        "PO-Revision-Date: \n"
        "Last-Translator: \n"
        "Language-Team: {}\n"
        "Language: {}\n"
        "MIME-Version: 1.0\n"
        "Content-Type: text/plain; charset=UTF-8\n"
        "Content-Transfer-Encoding: 8bit\n"
    ).format(plugin_name, team, lang_line)


def normalize_po_header(header_text, plugin_name, lang_code=None, is_pot=False):
    """Guarantee a valid UTF-8 PO/POT header without ASCII or empty charset."""
    if not header_text or "MIME-Version:" not in header_text:
        return _default_header_text(plugin_name, lang_code=lang_code, is_pot=is_pot)

    lines = header_text.splitlines()
    has_content_type = False
    has_mime = False
    has_cte = False
    has_lang = False
    new_lines = []

    for line in lines:
        lower = line.lower()
        if lower.startswith("content-type:"):
            has_content_type = True
            new_lines.append("Content-Type: text/plain; charset=UTF-8")
        elif lower.startswith("content-transfer-encoding:"):
            has_cte = True
            new_lines.append("Content-Transfer-Encoding: 8bit")
        elif lower.startswith("mime-version:"):
            has_mime = True
            new_lines.append("MIME-Version: 1.0")
        elif lower.startswith("language:"):
            has_lang = True
            if is_pot:
                new_lines.append("Language: ")
            elif lang_code and not line.split(":", 1)[1].strip():
                new_lines.append("Language: {}".format(lang_code))
            else:
                new_lines.append(line)
        else:
            new_lines.append(line)

    if not has_lang and lang_code and not is_pot:
        new_lines.append("Language: {}".format(lang_code))
    if not has_mime:
        new_lines.append("MIME-Version: 1.0")
    if not has_content_type:
        new_lines.append("Content-Type: text/plain; charset=UTF-8")
    if not has_cte:
        new_lines.append("Content-Transfer-Encoding: 8bit")

    return "\n".join(new_lines) + "\n"


def parse_po_file(po_file):
    """Parse a .po/.pot file into (header_text, entries_dict).

    entries_dict maps exact msgid -> {'msgstr': str, 'fuzzy': bool, 'refs': list[str]}.
    Duplicate header blocks produced by older scripts are ignored cleanly.
    """
    header_text = ""
    entries = {}
    if not exists(po_file):
        return header_text, entries

    with open(po_file, "r", encoding="utf-8-sig", errors="replace") as f:
        lines = f.readlines()

    state = None
    cur_id = []
    cur_str = []
    cur_fuzzy = False
    cur_refs = []

    def _flush():
        nonlocal header_text, state, cur_id, cur_str, cur_fuzzy, cur_refs
        if state is None:
            return
        mid = "".join(cur_id)
        mstr = "".join(cur_str)
        if mid == "":
            if mstr and "MIME-Version:" in mstr and not header_text:
                header_text = mstr
            elif mstr and not header_text:
                header_text = mstr
        else:
            existing = entries.get(mid)
            # Keep the first non-empty translation if duplicates exist.
            if existing is None or (not existing["msgstr"] and mstr):
                entries[mid] = {
                    "msgstr": mstr,
                    "fuzzy": cur_fuzzy,
                    "refs": list(cur_refs),
                }
        state = None
        cur_id = []
        cur_str = []
        cur_fuzzy = False
        cur_refs = []

    for raw in lines:
        line = raw.strip()
        if not line:
            _flush()
            continue
        if line.startswith("#:"):
            if state == "msgstr":
                _flush()
            refs_part = line[2:].strip()
            if refs_part:
                cur_refs.extend(refs_part.split())
            continue
        if line.startswith("#,"):
            if state == "msgstr":
                _flush()
            flags = [flg.strip() for flg in line[2:].split(",")]
            if "fuzzy" in flags:
                cur_fuzzy = True
            continue
        if line.startswith("#"):
            if state == "msgstr":
                _flush()
            continue
        if line.startswith("msgid "):
            if state == "msgstr":
                _flush()
            state = "msgid"
            m = re.match(r'^msgid\s+"(.*)"$', line)
            if m:
                cur_id.append(_po_unescape(m.group(1)))
            continue
        if line.startswith("msgstr "):
            state = "msgstr"
            m = re.match(r'^msgstr\s+"(.*)"$', line)
            if m:
                cur_str.append(_po_unescape(m.group(1)))
            continue
        if line.startswith('"') and line.endswith('"') and len(line) >= 2:
            piece = _po_unescape(line[1:-1])
            if state == "msgid":
                cur_id.append(piece)
            elif state == "msgstr":
                cur_str.append(piece)

    _flush()
    return header_text, entries


def _write_po_or_pot(file_path, header_text, ordered_items, is_pot=False):
    """Write a normalized UTF-8 .pot or .po file cleanly."""
    parent = dirname(file_path)
    if parent:
        makedirs(parent, exist_ok=True)

    with open(file_path, "w", encoding="utf-8", newline="\n") as f:
        f.write("# {} translations\n".format(PLUGIN_NAME))
        f.write("# Copyright (C) 2025-2026 Lululla Team\n")
        f.write("# This file is distributed under the same license as the {} package.\n".format(PLUGIN_NAME))
        f.write("#\n")
        f.write(_format_po_field("msgid", ""))
        f.write(_format_po_field("msgstr", header_text))
        f.write("\n")

        for item in ordered_items:
            msgid = item["msgid"]
            msgstr = "" if is_pot else item.get("msgstr", "")
            refs = item.get("refs") or []
            fuzzy = False if is_pot else bool(item.get("fuzzy", False))

            if refs:
                f.write("#: {}\n".format(" ".join(refs)))
            if fuzzy and msgstr:
                f.write("#, fuzzy\n")
            f.write(_format_po_field("msgid", msgid))
            f.write(_format_po_field("msgstr", msgstr))
            f.write("\n")


# ============================================================
# SOURCE EXTRACTION (AST PYTHON + OPTIONAL XML)
# ============================================================

def _extract_const_str(node):
    """Return string literal or '+'-concatenated string literals from AST node."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left = _extract_const_str(node.left)
        right = _extract_const_str(node.right)
        if left is not None and right is not None:
            return left + right
    return None


def extract_python_strings():
    """Extract all static translatable strings from Python files via AST."""
    extracted = {}
    skip_dirs = {"locale", "__pycache__", ".git", ".venv", "venv"}
    skip_files = {"update_translations.py", "translate_utils.py"}

    py_files = []
    for root_dir, dirs, files in walk(PLUGIN_DIR):
        dirs[:] = sorted(d for d in dirs if d not in skip_dirs)
        for fname in sorted(files):
            if (
                fname.endswith(".py")
                and not fname.startswith("test_")
                and fname not in skip_files
            ):
                py_files.append(join(root_dir, fname))

    if not py_files:
        print("No .py files found in {}".format(PLUGIN_DIR))
        return extracted

    for py_path in py_files:
        rel_path = relpath(py_path, PLUGIN_DIR).replace("\\", "/")
        try:
            with open(py_path, "r", encoding="utf-8-sig") as f:
                source = f.read()
            tree = ast.parse(source, filename=rel_path)
        except Exception as exc:
            print("WARNING: failed to parse {}: {}".format(rel_path, exc))
            continue

        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            func_name = None
            if isinstance(node.func, ast.Name):
                func_name = node.func.id
            elif isinstance(node.func, ast.Attribute):
                func_name = node.func.attr

            if func_name in ("_", "gettext", "ugettext"):
                arg_indices = (0,)
            elif func_name in ("dgettext", "pgettext"):
                arg_indices = (1,)
            elif func_name == "ngettext":
                arg_indices = (0, 1)
            else:
                continue

            for idx in arg_indices:
                if idx < len(node.args):
                    text = _extract_const_str(node.args[idx])
                    if text:
                        ref = "{}:{}".format(rel_path, getattr(node, "lineno", 1))
                        refs = extracted.setdefault(text, [])
                        if ref not in refs:
                            refs.append(ref)

    print("Python AST: found {} unique strings across {} files".format(len(extracted), len(py_files)))
    return extracted


def extract_xml_strings():
    """Extract translatable attributes from setup.xml if present."""
    extracted = {}
    xml_file = join(PLUGIN_DIR, "setup.xml")
    if not exists(xml_file):
        return extracted

    try:
        tree = ET.parse(xml_file)
        root = tree.getroot()
        for attr in ("text", "description", "title"):
            for elem in root.findall(".//*[@{}]".format(attr)):
                val = (elem.get(attr) or "").strip()
                if not val or re.match(r"^#[0-9a-fA-F]{6,8}$", val):
                    continue
                if re.match(r"^[0-9\s\W]+$", val):
                    continue
                refs = extracted.setdefault(val, [])
                if "setup.xml" not in refs:
                    refs.append("setup.xml")
    except Exception as exc:
        print("ERROR parsing XML {}: {}".format(xml_file, exc))
        return {}

    print("XML: found {} unique strings".format(len(extracted)))
    return extracted


def collect_source_strings():
    """Combine Python AST and XML translatable strings, preserving exact whitespace."""
    combined = {}
    for source_map in (extract_xml_strings(), extract_python_strings()):
        for msgid, refs in source_map.items():
            target_refs = combined.setdefault(msgid, [])
            for ref in refs:
                if ref not in target_refs:
                    target_refs.append(ref)
    return combined


# ============================================================
# POT / PO / MO OPERATIONS
# ============================================================

def update_pot_file(extracted_map):
    """Write a clean UTF-8 .pot catalog containing all original strings with empty msgstr."""
    makedirs(LOCALE_DIR, exist_ok=True)
    header_text = normalize_po_header("", PLUGIN_NAME, is_pot=True)
    items = [
        {"msgid": msgid, "msgstr": "", "refs": extracted_map[msgid], "fuzzy": False}
        for msgid in sorted(extracted_map.keys())
    ]
    _write_po_or_pot(POT_FILE, header_text, items, is_pot=True)
    print("Updated .pot file: {} ({} strings)".format(POT_FILE, len(items)))
    return len(items)


def ensure_directory_structure(lang_code):
    lc_messages_dir = join(LOCALE_DIR, lang_code, "LC_MESSAGES")
    try:
        if not exists(lc_messages_dir):
            makedirs(lc_messages_dir, exist_ok=True)
        return lc_messages_dir
    except Exception as exc:
        print("  ERROR creating directories for {}: {}".format(lang_code, exc))
        return None


def merge_po_with_pot(po_file, extracted_map, lang_code):
    """Merge extracted source strings into an existing/new .po without losing translations."""
    old_header, old_entries = parse_po_file(po_file)
    header_text = normalize_po_header(old_header, PLUGIN_NAME, lang_code=lang_code, is_pot=False)

    items = []
    seen = set()
    for msgid in sorted(extracted_map.keys()):
        seen.add(msgid)
        prev = old_entries.get(msgid)
        items.append(
            {
                "msgid": msgid,
                "msgstr": prev["msgstr"] if prev else "",
                "fuzzy": prev["fuzzy"] if prev else False,
                "refs": extracted_map[msgid],
            }
        )

    # Preserve existing non-empty translated entries even if formatting changed previously.
    for msgid in sorted(old_entries.keys()):
        if msgid in seen:
            continue
        prev = old_entries[msgid]
        if prev["msgstr"].strip():
            items.append(
                {
                    "msgid": msgid,
                    "msgstr": prev["msgstr"],
                    "fuzzy": prev["fuzzy"],
                    "refs": [],
                }
            )

    _write_po_or_pot(po_file, header_text, items, is_pot=False)
    return len(items)


def auto_translate_po_file(po_file, target_lang):
    """Translate only empty msgstr entries in a .po file using Google Translate."""
    if _normalize_google_lang(target_lang) is None:
        return 0

    header_text, entries = parse_po_file(po_file)
    header_text = normalize_po_header(header_text, PLUGIN_NAME, lang_code=target_lang, is_pot=False)

    translated_count = 0
    items = []
    for msgid, data in entries.items():
        msgstr = data["msgstr"]
        fuzzy = data["fuzzy"]
        if not msgstr.strip():
            candidate = translate_text(msgid, target_lang)
            if candidate and candidate != msgid:
                msgstr = candidate
                fuzzy = False
                translated_count += 1
        items.append(
            {
                "msgid": msgid,
                "msgstr": msgstr,
                "fuzzy": fuzzy,
                "refs": data["refs"],
            }
        )

    if translated_count > 0:
        _write_po_or_pot(po_file, header_text, items, is_pot=False)
        save_cache_to_disk()
    return translated_count


def compile_mo_file(po_file, mo_file, lang_code=None):
    """Compile a .po file into GNU binary .mo format (pure Python, UTF-8)."""
    header_text, entries = parse_po_file(po_file)
    header_text = normalize_po_header(header_text, PLUGIN_NAME, lang_code=lang_code, is_pot=False)

    catalog = {b"": header_text.encode("utf-8")}
    for msgid, data in entries.items():
        if not msgid or data["fuzzy"]:
            continue
        msgstr = data["msgstr"]
        if not msgstr or not msgstr.strip():
            continue
        catalog[msgid.encode("utf-8")] = msgstr.encode("utf-8")

    keys = sorted(catalog.keys())
    offsets = []
    ids_buf = bytearray()
    strs_buf = bytearray()

    for key in keys:
        val = catalog[key]
        offsets.append((len(key), len(ids_buf), len(val), len(strs_buf)))
        ids_buf.extend(key + b"\x00")
        strs_buf.extend(val + b"\x00")

    count = len(keys)
    header_size = 7 * 4
    keystart = header_size
    valuestart = keystart + 8 * count
    k_data_start = valuestart + 8 * count
    v_data_start = k_data_start + len(ids_buf)

    kindex = bytearray()
    vindex = bytearray()
    for klen, koff, vlen, voff in offsets:
        kindex.extend(struct.pack("<II", klen, k_data_start + koff))
        vindex.extend(struct.pack("<II", vlen, v_data_start + voff))

    binary = (
        struct.pack(
            "<7I",
            0x950412DE,  # GNU gettext little-endian magic
            0,           # file format revision
            count,       # number of strings
            keystart,    # offset of original string table
            valuestart,  # offset of translated string table
            0,           # hash table size (0 = omit)
            0,           # hash table offset
        )
        + bytes(kindex)
        + bytes(vindex)
        + bytes(ids_buf)
        + bytes(strs_buf)
    )

    makedirs(dirname(mo_file), exist_ok=True)
    with open(mo_file, "wb") as f:
        f.write(binary)
    return max(0, count - 1)


def _discover_languages(selected_langs=None, init_missing=False):
    existing = []
    if exists(LOCALE_DIR):
        for item in sorted(listdir(LOCALE_DIR)):
            item_path = join(LOCALE_DIR, item)
            if isdir(item_path) and item != "templates":
                po_file = join(item_path, "LC_MESSAGES", "{}.po".format(PLUGIN_NAME))
                if exists(po_file):
                    existing.append(item)

    if init_missing:
        langs = sorted(set(existing) | set(STANDARD_LANGUAGES))
    else:
        langs = existing if existing else sorted(STANDARD_LANGUAGES)

    if selected_langs:
        wanted = set(selected_langs)
        langs = [lang for lang in langs if lang in wanted]
    return langs


def update_po_and_mo_files(extracted_map, do_translate=False, selected_langs=None, init_missing=False):
    """Merge .pot into .po files, optionally translate empties, and compile all .mo files."""
    if not exists(POT_FILE):
        print("ERROR: .pot file not found at {}".format(POT_FILE))
        return

    languages = _discover_languages(selected_langs=selected_langs, init_missing=init_missing)
    print("Processing {} languages{}".format(
        len(languages), " (auto-translate ON)" if do_translate else " (no-translate mode)"
    ))

    compiled_total = 0
    for lang_code in languages:
        lc_dir = ensure_directory_structure(lang_code)
        if not lc_dir:
            continue
        po_file = join(lc_dir, "{}.po".format(PLUGIN_NAME))
        mo_file = join(lc_dir, "{}.mo".format(PLUGIN_NAME))

        merge_po_with_pot(po_file, extracted_map, lang_code)
        added_tr = 0
        if do_translate:
            added_tr = auto_translate_po_file(po_file, lang_code)
        mo_entries = compile_mo_file(po_file, mo_file, lang_code=lang_code)
        compiled_total += 1
        extra = ", +{} translated".format(added_tr) if added_tr else ""
        print("  [{}] {} ({} active .mo entries{})".format(lang_code, basename(mo_file), mo_entries, extra))

    print("Compiled {} .mo catalogs".format(compiled_total))


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="Update {} .pot/.po/.mo translation catalogs cleanly.".format(PLUGIN_NAME)
    )
    parser.add_argument(
        "--pot-only",
        action="store_true",
        help="Only extract source strings and regenerate {}.pot.".format(PLUGIN_NAME),
    )
    parser.add_argument(
        "--no-translate",
        action="store_true",
        help="Update .pot, merge .po files preserving existing translations, and compile .mo files without Google Translate (default).",
    )
    parser.add_argument(
        "--translate",
        action="store_true",
        help="Also call Google Translate for empty msgstr entries.",
    )
    parser.add_argument(
        "--langs",
        type=str,
        default="",
        help="Comma-separated subset of language codes to process (e.g. ar,it,de).",
    )
    parser.add_argument(
        "--init-missing",
        action="store_true",
        help="Also create catalogs for STANDARD_LANGUAGES not yet present in locale/.",
    )
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    do_translate = bool(args.translate) and not bool(args.no_translate)
    selected_langs = [x.strip() for x in args.langs.split(",") if x.strip()] if args.langs else None

    print("=" * 60)
    print("UPDATING TRANSLATIONS: {}".format(PLUGIN_NAME))
    print("=" * 60)

    if do_translate:
        load_cache_from_disk()

    extracted_map = collect_source_strings()
    if not extracted_map:
        print("No translatable strings found! Nothing to update.")
        return 1

    total = update_pot_file(extracted_map)
    if total == 0:
        print("ERROR: Failed to create .pot file")
        return 1

    if not args.pot_only:
        update_po_and_mo_files(
            extracted_map,
            do_translate=do_translate,
            selected_langs=selected_langs,
            init_missing=args.init_missing,
        )

    if do_translate:
        save_cache_to_disk()

    print("=" * 60)
    print("COMPLETED: {} strings in {}.pot".format(total, PLUGIN_NAME))
    print("=" * 60)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
