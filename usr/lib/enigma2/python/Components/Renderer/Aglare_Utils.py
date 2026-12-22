#!/usr/bin/python
# -*- coding: utf-8 -*-
###################################
# # __author__ = "Lululla"      # #
# # __copyright__ = "AGP Team"  # #
# # __modified_by__ = "MNASR"   # #
###################################
from __future__ import absolute_import, print_function

# ========================
# SYSTEM IMPORTS
# ========================
from sys import version_info
import os
from os import (
    makedirs,
    listdir,
    remove,
    access,
    W_OK,
    system,
    stat,
    chmod,
)
from os.path import (
    join,
    exists,
    isfile,
    getsize,
    getmtime,
    basename,
    isdir,
    dirname,
)
from pathlib import Path
import tempfile
import time
from time import ctime
from datetime import datetime
from unicodedata import normalize
from re import sub, S, I, search
from threading import Lock as threading_Lock

# ========================
# ENIGMA SPECIFIC IMPORTS
# ========================
from Components.config import config

# Check Python version
PY3 = version_info[0] >= 3

# =========================================================
# CLEAN LOGS ON GUI RESTART / STARTUP
# =========================================================
try:
    log_dir = "/tmp/aglarelog"
    if exists(log_dir):
        for f in listdir(log_dir):
            if f.endswith(".log") or ".log." in f:
                remove(join(log_dir, f))
    else:
        makedirs(log_dir)
except Exception:
    pass

# =========================================================
# CONFIGURABLE DEBUG FLAG FOR AGLARE UTILS
# Set to True to enable logging. Log file: /tmp/aglarelog/AglareUtils.log
# =========================================================
DEBUG = True


def safe_log(msg, level="INFO"):
    """Dedicated lightweight logger that writes directly to /tmp/aglarelog/AglareUtils.log"""
    if DEBUG or level in ["ERROR", "WARNING", "CRITICAL"]:
        try:
            log_dir = "/tmp/aglarelog"
            if not exists(log_dir):
                makedirs(log_dir)
            with open(join(log_dir, "AglareUtils.log"), "a") as f:
                f.write("{} [{}] {}\n".format(datetime.now().strftime(
                    "%Y-%m-%d %H:%M:%S"), level.upper(), msg))
        except Exception:
            pass


safe_log("AGLARE Utils initialized & old logs cleared", "INFO")

# ================ START GUI CONFIGURATION ===============

# Initialize skin paths
cur_skin = join(config.skin.primary_skin.value,
                "skin.xml").replace('/skin.xml', '')
noposter = join("/usr/share/enigma2", cur_skin, "noposter.jpg")
nobackdrop = join("/usr/share/enigma2", cur_skin, "nobackdrop.png")

# Active services configuration
ACTIVE_SERVICES = [
    '_search_tmdb',  # Main service
]

lng = "en"
try:
    lng = config.osd.language.value[:-3]
except BaseException:
    lng = "en"

# ================ START TEXT MANAGER ===============


def clean_epg_text(text):
    """Centralized text cleaning for EPG data"""
    if not text:
        return ""
    text = str(text).replace('\xc2\x86', '').replace('\xc2\x87', '')
    return text.encode('utf-8', 'ignore') if not PY3 else text


def clean_filename(title):
    """Sanitize title for use as filename."""
    if not title:
        return "no_title"

    if not isinstance(title, (str, bytes)):
        try:
            title = str(title)
        except Exception:
            return "no_title"

    try:
        if isinstance(title, bytes):
            title = title.decode('utf-8', errors='ignore')

        original_title = title

        try:
            title = normalize('NFKD', title)
            title = title.encode('ascii', 'ignore').decode('ascii')
            if not title.strip():
                title = original_title
        except Exception:
            title = original_title

        title = sub(r'[^\w\s-]', '_', title)
        title = sub(r'[\s-]+', '_', title)
        title = sub(r'_+', '_', title)
        title = title.strip('_')
        clean_title = title.lower()[:100]

        return clean_title if clean_title else "no_title"
    except Exception:
        return "no_title"


CHAR_REPLACEMENTS = {
    "$": "s", "@": "at", "€": "", "&": "", "£": "", "¢": "", "¥": "",
    "©": "", "®": "", "™": "", "°": "", "¡": "", "¿": "", "§": "",
    "¶": "", "•": "", "–": "", "—": "", "“": "", "”": "", "‘": "",
    "’": "", "«": "", "»": "", "/": "", ":": " ", "*": "", "?": "",
    "!": "", "#": "", "~": "", "^": "", "=": "", "(": "", ")": "",
    "[": "", "]": "", '"': "", "live:": "", "Х/Ф": "", "М/Ф": "",
    "Х/ф": "", "18+": "", "16+": "", "12+": "", "7+": "", "6+": "",
    "0+": "", "+": "", "المسلسل العربي": "", "مسلسل": "", "برنامج": "",
    "فيلم وثائقى": "", "حفل": ""
}


def cleanText(text):
    cutlist = [
        '720p', '1080p', '1080i', 'PAL', 'HDTV', 'HDTVRiP', 'HDRiP', 'Web-DL', 'WEBHDTV', 'WebHD', 'WEBHDTVRiP',
        'WEBHDRiP', 'WEBRiP', 'ITUNESHD', 'DVDR', 'DVDR5', 'DVDR9', 'DVDRiP', 'BDRiP', 'BLURAY',
        'x264', 'h264', 'AVC', 'AC3', 'AC3D', 'AC3MD', 'DTS', 'DTSD', 'DD51', 'XViD', 'DIVX',
        'UNRATED', 'RETAIL', 'COMPLETE', 'INTERNAL', 'REPACK', 'SYNC',
        'GERMAN', 'ENGLiSH', 'DUBBED', 'LINE.DUBBED',
        'WS', 'LD', 'MiC', 'MD', 'TS', 'DVDSCR', 'UNCUT', 'ANiME', 'DL'
    ]

    text = text.replace('.wmv', '').replace('.flv', '').replace('.ts', '').replace('.m2ts', '').replace(
        '.mkv', '').replace('.avi', '').replace('.mpeg', '').replace('.mpg', '').replace('.iso', '').replace('.mp4', '')

    for word in cutlist:
        text = sub(r'(\_|\-|\.|\+)' + word +
                   r'(\_|\-|\.|\+)', '+', text, flags=I)

    text = text.replace('.', ' ').replace('-', ' ').replace('_', ' ').replace('+', '').replace(" Director's Cut", "").replace(" director's cut", "").replace(
        "[Uncut]", "").replace("Uncut", "").replace("Elokuva: ", "").replace("Uusi Kino: ", "").replace("Kino Klassikko: ", "").replace("Kino Suomi: ", "").replace("Kino: ", "")

    text_split = text.split()
    if text_split and text_split[0].lower() in ("new:", "live:"):
        text_split.pop(0)
    text = " ".join(text_split)

    if search(r'[Ss][\d]+[Ee][\d]+', text):
        text = sub(r'[Ss][\d]+[Ee][\d]+.*[\w]+', '', text, flags=S | I)

    text = sub(r'\(.*\)', '', text).rstrip()
    return text


# ================ START MEDIASTORAGE CONFIGURATION ===============

def check_disk_space(path, min_space_mb, media_type=None, purge_strategy="oldest_first"):
    try:
        if not exists(path):
            path = "/tmp"

        statvfs_fn = getattr(os, "statvfs", None)
        if statvfs_fn is None:
            return True
        st = statvfs_fn(path)
        free_mb = (st.f_bavail * st.f_frsize) / (1024 * 1024.0)

        if free_mb >= min_space_mb:
            return True

        safe_log("check_disk_space Low space in {}: {:.1f}MB < {}MB".format(
            path, free_mb, min_space_mb), "WARNING")

        if media_type:
            return free_up_space(
                path=path,
                min_space_mb=min_space_mb,
                media_type=media_type,
                strategy=purge_strategy
            )
        return False

    except Exception as e:
        safe_log("check_disk_space Space check failed: {}".format(str(e)), "ERROR")
        return False


def free_up_space(path, min_space_mb, media_type, strategy="oldest_first"):
    try:
        files = []
        for f in listdir(path):
            filepath = join(path, f)
            if isfile(filepath):
                files.append({
                    "path": filepath,
                    "size": getsize(filepath),
                    "mtime": getmtime(filepath)
                })

        if strategy == "oldest_first":
            files.sort(key=lambda x: x["mtime"])
        else:
            files.sort(key=lambda x: x["size"], reverse=True)

        freed_mb = 0
        for file_info in files:
            if check_disk_space(path, min_space_mb, media_type=None):
                break

            try:
                file_mb = file_info["size"] / (1024 * 1024.0)
                remove(file_info["path"])
                freed_mb += file_mb
                safe_log("free_up_space Purged {}: {} ({:.1f}MB, {})".format(media_type, basename(
                    file_info['path']), file_mb, ctime(file_info['mtime'])), "INFO")
            except Exception as e:
                safe_log("free_up_space Purge failed for {}: {}".format(
                    file_info['path'], str(e)), "ERROR")

        success = check_disk_space(path, min_space_mb, media_type=None)
        safe_log("free_up_space Freed {:.1f}MB for {}. Success: {}".format(
            freed_mb, media_type, success), "INFO")
        return success

    except Exception as e:
        safe_log("free_up_space Space purge failed: {}".format(str(e)), "ERROR")
        return False


def validate_media_path(path, media_type, min_space_mb=None):
    try:
        if not exists(path):
            makedirs(path)

        if not access(path, W_OK):
            raise PermissionError("Path not writable: {}".format(path))

        if min_space_mb is not None:
            statvfs_fn = getattr(os, "statvfs", None)
            if statvfs_fn is not None:
                st = statvfs_fn(path)
                free_mb = (st.f_bavail * st.f_frsize) / (1024 * 1024.0)
                if free_mb < min_space_mb:
                    raise OSError("Insufficient space: {}MB < {}MB".format(
                        free_mb, min_space_mb))

        return path

    except Exception as e:
        safe_log("validate_media_path Validation failed: {}".format(
            str(e)), "ERROR")
        fallback = "/tmp/{}".format(media_type)
        if not exists(fallback):
            makedirs(fallback)
        return fallback


_SETTINGS_PATH = "/etc/enigma2/settings"


def normalize_data_path(raw_path):
    """Normalize user-configured base data folder (supports shorthands like 'hdd/myfolder')."""
    if raw_path is None:
        return ""
    val = str(raw_path).strip()
    if os.name == "nt" and os.path.isabs(val):
        return val.rstrip("/\\")
    val = val.replace("\\", "/").rstrip("/")
    if not val or val.lower() == "auto":
        return ""
    if not val.startswith("/"):
        head = val.split("/", 1)[0].lower()
        if head in ("hdd", "usb", "mmc", "nas"):
            val = "/media/" + val
        else:
            val = "/" + val
    return val if val != "/" else ""


def get_configured_data_path(settings_path=None):
    """Read customized data_path from live config or /etc/enigma2/settings fallback."""
    try:
        plugins = getattr(config, "plugins", None)
        aglare_cfg = getattr(plugins, "Aglare", None) if plugins is not None else None
        entry = getattr(aglare_cfg, "data_path", None) if aglare_cfg is not None else None
        if entry is not None:
            return normalize_data_path(getattr(entry, "value", ""))
    except Exception:
        pass

    spath = settings_path or _SETTINGS_PATH
    prefix = "config.plugins.Aglare.data_path="
    try:
        if isfile(spath):
            with open(spath, "r") as f:
                for line in f:
                    s = line.strip()
                    if s.startswith(prefix):
                        return normalize_data_path(s[len(prefix):])
    except Exception:
        pass
    return ""


class MediaStorage:
    def __init__(self):
        self._last_raw_cfg = None
        self.base_path = "/media/hdd"
        self.poster_folder = ""
        self.backdrop_folder = ""
        self.imovie_folder = ""
        self.logo_folder = ""
        self.company_folder = ""
        self.cast_folder = ""
        self.refresh(force=True)

    def _is_valid_custom_base(self, custom_base):
        if not custom_base or custom_base == "/":
            return False
        try:
            if custom_base.startswith("/media/"):
                parts = [p for p in custom_base.split("/") if p]
                if len(parts) < 2:
                    return False
                mount_root = "/" + parts[0] + "/" + parts[1]
                if not exists(mount_root) or not access(mount_root, W_OK):
                    return False

            probe = custom_base
            while probe and not exists(probe):
                parent = dirname(probe)
                if parent == probe:
                    break
                probe = parent
            if not probe or not exists(probe) or not access(probe, W_OK):
                return False
            if not self._check_disk_space(probe, min_space=10):
                return False
            if not exists(custom_base):
                makedirs(custom_base, exist_ok=True)
            return isdir(custom_base) and access(custom_base, W_OK)
        except Exception as e:
            safe_log("MediaStorage Invalid custom base '{}': {}".format(custom_base, str(e)), "WARNING")
            return False

    def _get_mount_points(self, media_type, custom_base=None):
        mounts = []
        if custom_base and self._is_valid_custom_base(custom_base):
            mounts.append((custom_base, join(custom_base, media_type)))
        mounts.extend([
            ("/media/hdd", "/media/hdd/{}".format(media_type)),
            ("/media/usb", "/media/usb/{}".format(media_type)),
            ("/media/mmc", "/media/mmc/{}".format(media_type)),
            ("/media/nas", "/media/nas/{}".format(media_type)),
            ("/mnt/media", "/mnt/media/{}".format(media_type)),
            ("/media/network", "/media/net/{}".format(media_type)),
            ("/tmp", "/tmp/{}".format(media_type)),
            ("/var/tmp", "/var/tmp/{}".format(media_type))
        ])
        return mounts

    def _check_disk_space(self, path, min_space=50):
        try:
            statvfs_fn = getattr(os, "statvfs", None)
            if statvfs_fn is None:
                return True
            st = statvfs_fn(path)
            return (st.f_bavail * st.f_frsize) / (1024 * 1024.0) > min_space
        except BaseException:
            return False

    def _init_storage(self, media_type, custom_base=None):
        for base_path, folder in self._get_mount_points(media_type, custom_base=custom_base):
            if exists(base_path) and access(base_path, W_OK):
                if self._check_disk_space(base_path):
                    try:
                        if not exists(folder):
                            makedirs(folder, exist_ok=True)
                        safe_log("MediaStorage Using {} storage: {}".format(
                            media_type, folder), "INFO")
                        return folder
                    except OSError as e:
                        safe_log("MediaStorage Create folder failed: {}".format(
                            str(e)), "WARNING")

        fallback = "/tmp/{}".format(media_type)
        try:
            if not exists(fallback):
                makedirs(fallback, exist_ok=True)
            safe_log("MediaStorage Using fallback storage: {}".format(
                fallback), "WARNING")
            return fallback
        except OSError as e:
            safe_log("MediaStorage All storage options failed: {}".format(
                str(e)), "CRITICAL")
            raise RuntimeError(
                "MediaStorage No valid {} storage available".format(media_type))

    def refresh(self, force=False):
        cur_cfg = get_configured_data_path()
        if not force and cur_cfg == self._last_raw_cfg:
            return
        self._last_raw_cfg = cur_cfg
        custom_base = cur_cfg if (cur_cfg and self._is_valid_custom_base(cur_cfg)) else None
        self.poster_folder = self._init_storage('poster', custom_base=custom_base)
        self.backdrop_folder = self._init_storage('backdrop', custom_base=custom_base)
        self.imovie_folder = self._init_storage('imovie', custom_base=custom_base)
        self.logo_folder = self._init_storage('logo', custom_base=custom_base)
        self.company_folder = self._init_storage('company', custom_base=custom_base)
        self.cast_folder = self._init_storage('cast', custom_base=custom_base)
        self.base_path = dirname(self.poster_folder.rstrip("/\\")) or "/media/hdd"
        globals().update({
            "POSTER_FOLDER": self.poster_folder,
            "BACKDROP_FOLDER": self.backdrop_folder,
            "IMOVIE_FOLDER": self.imovie_folder,
            "LOGO_FOLDER": self.logo_folder,
            "COMPANY_FOLDER": self.company_folder,
            "CAST_FOLDER": self.cast_folder,
        })


# MediaStorage Configuration
try:
    media_config = MediaStorage()
    POSTER_FOLDER = media_config.poster_folder
    BACKDROP_FOLDER = media_config.backdrop_folder
    IMOVIE_FOLDER = media_config.imovie_folder
    LOGO_FOLDER = media_config.logo_folder
    COMPANY_FOLDER = media_config.company_folder
    CAST_FOLDER = media_config.cast_folder
except Exception as e:
    safe_log("MediaStorage initialization failed: {}".format(str(e)), "CRITICAL")
    raise


def refresh_media_paths():
    media_config.refresh(force=True)
    return {
        "base": media_config.base_path,
        "poster": media_config.poster_folder,
        "backdrop": media_config.backdrop_folder,
        "imovie": media_config.imovie_folder,
        "logo": media_config.logo_folder,
        "company": media_config.company_folder,
        "cast": media_config.cast_folder,
    }


def get_data_base_path():
    media_config.refresh()
    return media_config.base_path


def get_media_folder(media_type, trailing_slash=False):
    media_config.refresh()
    mtype = str(media_type or "").strip().lower()
    mapping = {
        "poster": media_config.poster_folder,
        "posters": media_config.poster_folder,
        "backdrop": media_config.backdrop_folder,
        "backdrops": media_config.backdrop_folder,
        "imovie": media_config.imovie_folder,
        "info": media_config.imovie_folder,
        "logo": media_config.logo_folder,
        "logos": media_config.logo_folder,
        "company": media_config.company_folder,
        "cast": media_config.cast_folder,
    }
    path = mapping.get(mtype)
    if not path:
        path = join(media_config.base_path, str(media_type or "poster"))
    if trailing_slash and path and not path.endswith(("/", "\\")):
        path += "/"
    return path


def get_poster_folder(trailing_slash=False):
    return get_media_folder("poster", trailing_slash=trailing_slash)


def get_backdrop_folder(trailing_slash=False):
    return get_media_folder("backdrop", trailing_slash=trailing_slash)


def get_imovie_folder(trailing_slash=False):
    return get_media_folder("imovie", trailing_slash=trailing_slash)


def get_logo_folder(trailing_slash=False):
    return get_media_folder("logo", trailing_slash=trailing_slash)


def get_company_folder(trailing_slash=False):
    return get_media_folder("company", trailing_slash=trailing_slash)


def get_cast_folder(trailing_slash=False):
    return get_media_folder("cast", trailing_slash=trailing_slash)


def delete_old_files_if_low_disk_space(MEDIA_FOLDER, min_free_space_mb=50, max_age_days=30):
    try:
        from shutil import disk_usage
        total, used, free = disk_usage(MEDIA_FOLDER)
        free_space_mb = free / (1024 ** 2)

        if free_space_mb < min_free_space_mb:
            safe_log("{}: Low disk space: {:.2f} MB available. Deleting old files...".format(
                MEDIA_FOLDER, free_space_mb), "WARNING")

            current_time = time.time()
            age_limit = max_age_days * 86400

            for filename in listdir(MEDIA_FOLDER):
                file_path = join(MEDIA_FOLDER, filename)

                if isfile(file_path):
                    file_age = current_time - getmtime(file_path)

                    if file_age > age_limit:
                        remove(file_path)
                        safe_log("{}: Deleted {}, it was {:.2f} days old.".format(
                            MEDIA_FOLDER, filename, file_age / 86400), "DEBUG")
        else:
            safe_log("{}: Sufficient disk space: {:.2f} MB available. No files will be deleted.".format(
                MEDIA_FOLDER, free_space_mb), "INFO")

    except Exception as e:
        safe_log("Error while checking disk space or deleting old files: {}".format(
            str(e)), "CRITICAL")


delete_old_files_if_low_disk_space(
    POSTER_FOLDER, min_free_space_mb=50, max_age_days=30)
delete_old_files_if_low_disk_space(
    BACKDROP_FOLDER, min_free_space_mb=50, max_age_days=30)
delete_old_files_if_low_disk_space(
    IMOVIE_FOLDER, min_free_space_mb=50, max_age_days=30)
delete_old_files_if_low_disk_space(
    LOGO_FOLDER, min_free_space_mb=50, max_age_days=30)
delete_old_files_if_low_disk_space(
    COMPANY_FOLDER, min_free_space_mb=50, max_age_days=30)


def create_secure_log_dir():
    base_tmp = tempfile.gettempdir()
    target_dir = join(base_tmp, "aglarelog")

    try:
        if not exists(target_dir):
            makedirs(target_dir)
            chmod(target_dir, 0o700)
        else:
            chmod(target_dir, 0o700)

        if not isdir(target_dir):
            return tempfile.mkdtemp(prefix="aglarelog_")

        getuid_fn = getattr(os, "getuid", None)
        if getuid_fn is not None and stat(target_dir).st_uid != getuid_fn():
            return tempfile.mkdtemp(prefix="aglarelog_")

        return target_dir

    except (OSError, Exception):
        return tempfile.mkdtemp(prefix="aglarelog_")


secure_log_dir = create_secure_log_dir()


# ================ START MEMORY CONFIGURATION ================

def MemClean():
    try:
        safe_log("Clear system memory caches", "INFO")
        system('sync')
        system('echo 1 > /proc/sys/vm/drop_caches')
        system('echo 2 > /proc/sys/vm/drop_caches')
        system('echo 3 > /proc/sys/vm/drop_caches')
    except BaseException:
        pass


# ================ START SERVICE API CONFIGURATION ===============

api_lock = threading_Lock()

tmdb_api = "3c3efcf47c3577558812bb9d64019d65"

API_KEYS = {
    "tmdb_api": tmdb_api,
}


def _load_api_keys():
    try:
        safe_log("Load API keys from skin configuration files", "INFO")
        cur_skin = config.skin.primary_skin.value.replace('/skin.xml', '')
        skin_path = Path("/usr/share/enigma2/{}".format(cur_skin))

        key_files = {
            "tmdb_api": skin_path / "tmdb_api",
        }

        for key_name, file_path in key_files.items():
            if file_path.exists():
                with open(str(file_path), "r") as f:
                    API_KEYS[key_name] = f.read().strip()

        globals().update(API_KEYS)
        return True

    except Exception as e:
        safe_log("[API Keys] Loading error: {}".format(str(e)), "WARNING")
        return False


_load_api_keys()
