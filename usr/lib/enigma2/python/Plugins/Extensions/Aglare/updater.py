# -*- coding: utf-8 -*-
"""
updater.py - Online update checking and installation mixin for Aglare Skin.
Checks remote update.json asynchronously, updates the update_status label widget,
and opens AglareDownloadProgress to download & install the update package cleanly.
"""

import json
import os
import re
import shutil
import ssl
import subprocess
import threading
import time

try:
    from urllib.request import Request, urlopen
except ImportError:
    from urllib2 import Request, urlopen  # type: ignore

try:
    from twisted.internet import reactor  # type: ignore
except ImportError:
    reactor = None

try:
    from enigma import eTimer, gRGB, getDesktop  # type: ignore
except ImportError:
    eTimer = None
    gRGB = None
    getDesktop = None

try:
    from Screens.Screen import Screen
except ImportError:
    Screen = object

try:
    from .version import PLUGIN_VERSION
except (ImportError, ValueError):
    from version import PLUGIN_VERSION

PLUGIN_NAME = "Aglare"
UPDATE_JSON_URL = "https://raw.githubusercontent.com/levi-45/OpenTR-AGlare/main/update.json"
UPDATE_GITHUB_URL = "https://github.com/levi-45/OpenTR-AGlare/blob/main/update.json"
DEFAULT_INSTALLER_URL = "https://raw.githubusercontent.com/levi-45/OpenTR-AGlare/main/myinstaller.sh"
DEFAULT_IPK_URL_TEMPLATE = "https://raw.githubusercontent.com/levi-45/OpenTR-AGlare/main/enigma2-plugin-skins-aglare_%s_all.ipk"

SKIN_DIR = "/usr/share/enigma2/Aglare"
PLUGIN_DIR = "/usr/lib/enigma2/python/Plugins/Extensions/Aglare"
PACKAGE_NAME = "enigma2-plugin-skins-aglare"

LATEST_UPDATE_INFO = None
LAST_CHECK_TIME = 0


def get_raw_update_url(url=None):
    target = str(url or UPDATE_JSON_URL).strip()
    if "github.com" in target and "/blob/" in target:
        return target.replace("github.com", "raw.githubusercontent.com").replace("/blob/", "/")
    return target


def normalize_github_url(url):
    return get_raw_update_url(url)


def parse_version(v_str):
    if not v_str:
        return (0, 0, 0)
    v_clean = str(v_str).lstrip("vV").strip()
    parts = []
    for num in re.findall(r"\d+", v_clean):
        try:
            parts.append(int(num))
        except ValueError:
            pass
    if not parts:
        return (0, 0, 0)
    while len(parts) < 3:
        parts.append(0)
    while len(parts) > 3 and parts[-1] == 0:
        parts.pop()
    return tuple(parts)


def is_newer(local, remote):
    try:
        return parse_version(remote) > parse_version(local)
    except Exception:
        return False


def safe_call_from_thread(func, *args, **kwargs):
    if reactor and hasattr(reactor, "callFromThread"):
        reactor.callFromThread(func, *args, **kwargs)
    else:
        try:
            func(*args, **kwargs)
        except Exception as e:
            print("[Aglare][Update] Call from thread error: %s" % e)


def _format_bytes(num_bytes):
    if num_bytes is None or num_bytes < 0:
        return "0 B"
    val = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(val) < 1024.0:
            return "%d B" % int(val) if unit == "B" else "%.1f %s" % (val, unit)
        val /= 1024.0
    return "%.1f PB" % val


def _format_eta(seconds):
    if seconds is None or seconds < 0:
        return "Calculating..."
    secs = int(seconds)
    hours, rem = divmod(secs, 3600)
    mins, secs = divmod(rem, 60)
    if hours > 0:
        return "%02d:%02d:%02d" % (hours, mins, secs)
    return "%02d:%02d" % (mins, secs)


def _is_wqhd_screen():
    try:
        if getDesktop is not None:
            w = getDesktop(0).size().width()
            if w:
                return w >= 2560
    except Exception:
        pass
    try:
        from .api_config import cfg
        return bool(cfg and getattr(cfg.Resolution, "value", "FHD") == "WQHD")
    except Exception:
        return False


def _render_pill_button(
    widget_name,
    x,
    y,
    w,
    bar_color,
    is_wqhd_mode=False,
    text_color="#FFFFFF",
    font_size=None,
    halign="center",
):
    h = 70 if is_wqhd_mode else 52
    bar_h = 8 if is_wqhd_mode else 6
    text_h = h - bar_h - 2
    pill_rad = 10 if is_wqhd_mode else 8
    bar_rad = 4 if is_wqhd_mode else 3
    fsize = font_size if font_size is not None else (30 if is_wqhd_mode else 24)
    bar_y = y + h - bar_h
    return (
        '<eLabel position="%d,%d" size="%d,%d" backgroundColor="#1A222C" cornerRadius="%d" zPosition="1" />\n'
        '<eLabel position="%d,%d" size="%d,%d" backgroundColor="%s" cornerRadius="%d" zPosition="2" />\n'
        '<widget name="%s" position="%d,%d" size="%d,%d" font="Regular;%d" halign="%s" valign="center" foregroundColor="%s" transparent="1" zPosition="3" />'
        % (
            x, y, w, h, pill_rad,
            x, bar_y, w, bar_h, bar_color, bar_rad,
            widget_name, x, y, w, text_h, fsize, halign, text_color,
        )
    )


def get_download_progress_skin(is_wqhd_mode=False, accent="#FF6D00"):
    if is_wqhd_mode:
        return """
<screen name="AglareDownloadProgress" position="center,center" size="1400,800" title="Updating Aglare" backgroundColor="#0e141c" flags="wfNoBorder">
    <eLabel position="0,0" size="1400,7" backgroundColor="%(c)s" zPosition="10" />
    <eLabel position="40,40" size="1320,720" backgroundColor="#131922" cornerRadius="16" zPosition="1" />
    <widget name="title" position="80,70" size="1240,60" font="Regular;44" foregroundColor="%(c)s" transparent="1" zPosition="2" />
    <widget name="filename" position="80,140" size="1240,50" font="Regular;32" foregroundColor="#FFFFFF" transparent="1" zPosition="2" />
    <widget name="dest" position="80,200" size="1240,45" font="Regular;26" foregroundColor="#8899aa" transparent="1" zPosition="2" />
    <widget name="progress" position="80,270" size="1240,32" cornerRadius="16" borderWidth="0" backgroundColor="#1e293b" foregroundColor="%(c)s" zPosition="2" />
    <widget name="percent" position="80,330" size="250,55" font="Regular;44" foregroundColor="%(c)s" transparent="1" zPosition="2" />
    <widget name="size_info" position="350,335" size="560,50" font="Regular;32" foregroundColor="#FFFFFF" halign="center" transparent="1" zPosition="2" />
    <widget name="speed_info" position="930,335" size="390,50" font="Regular;32" foregroundColor="#00E676" halign="right" transparent="1" zPosition="2" />
    <widget name="eta_info" position="80,420" size="600,45" font="Regular;28" foregroundColor="#FFD54F" transparent="1" zPosition="2" />
    <widget name="status_msg" position="700,420" size="620,45" font="Regular;28" foregroundColor="#AAAAAA" halign="right" transparent="1" zPosition="2" />
    <widget name="changelog_info" position="80,480" size="1240,130" font="Regular;24" foregroundColor="#cbd5e1" valign="top" transparent="1" zPosition="2" />
    <eLabel position="80,630" size="1240,2" backgroundColor="#222b35" zPosition="2" />
    %(btn_red)s
    %(btn_yellow)s
    %(btn_green)s
</screen>
""" % {
            "c": accent,
            "btn_red": _render_pill_button("key_red", 80, 650, 340, "#E53935", True),
            "btn_yellow": _render_pill_button("key_yellow", 480, 650, 440, "#FDD835", True),
            "btn_green": _render_pill_button("key_green", 980, 650, 340, "#43A047", True),
        }

    return """
<screen name="AglareDownloadProgress" position="center,center" size="1040,600" title="Updating Aglare" backgroundColor="#0e141c" flags="wfNoBorder">
    <eLabel position="0,0" size="1040,5" backgroundColor="%(c)s" zPosition="10" />
    <eLabel position="30,30" size="980,540" backgroundColor="#131922" cornerRadius="12" zPosition="1" />
    <widget name="title" position="60,50" size="920,50" font="Regular;34" foregroundColor="%(c)s" transparent="1" zPosition="2" />
    <widget name="filename" position="60,105" size="920,40" font="Regular;24" foregroundColor="#FFFFFF" transparent="1" zPosition="2" />
    <widget name="dest" position="60,150" size="920,35" font="Regular;20" foregroundColor="#8899aa" transparent="1" zPosition="2" />
    <widget name="progress" position="60,205" size="920,24" cornerRadius="12" borderWidth="0" backgroundColor="#1e293b" foregroundColor="%(c)s" zPosition="2" />
    <widget name="percent" position="60,245" size="180,45" font="Regular;34" foregroundColor="%(c)s" transparent="1" zPosition="2" />
    <widget name="size_info" position="260,250" size="420,40" font="Regular;24" foregroundColor="#FFFFFF" halign="center" transparent="1" zPosition="2" />
    <widget name="speed_info" position="700,250" size="280,40" font="Regular;24" foregroundColor="#00E676" halign="right" transparent="1" zPosition="2" />
    <widget name="eta_info" position="60,310" size="450,35" font="Regular;22" foregroundColor="#FFD54F" transparent="1" zPosition="2" />
    <widget name="status_msg" position="520,310" size="460,35" font="Regular;22" foregroundColor="#AAAAAA" halign="right" transparent="1" zPosition="2" />
    <widget name="changelog_info" position="60,360" size="920,100" font="Regular;18" foregroundColor="#cbd5e1" valign="top" transparent="1" zPosition="2" />
    <eLabel position="60,475" size="920,2" backgroundColor="#222b35" zPosition="2" />
    %(btn_red)s
    %(btn_yellow)s
    %(btn_green)s
</screen>
""" % {
        "c": accent,
        "btn_red": _render_pill_button("key_red", 60, 498, 260, "#E53935", False),
        "btn_yellow": _render_pill_button("key_yellow", 350, 498, 340, "#FDD835", False),
        "btn_green": _render_pill_button("key_green", 720, 498, 260, "#43A047", False),
    }


class AglareDownloadProgress(Screen):
    """NovalerDownloader-style progress screen for downloading & installing Aglare IPK updates."""

    def __init__(self, session, ipk_url, version="", changelog="", script_url=""):
        self._is_wqhd = _is_wqhd_screen()
        self.skin = get_download_progress_skin(self._is_wqhd)
        Screen.__init__(self, session)
        self.session = session

        self.ipk_url = get_raw_update_url(ipk_url)
        self.version = str(version or "").strip()
        self.changelog = str(changelog or "").strip()
        self.script_url = str(script_url or "").strip()

        tmp_dir = "/var/volatile/tmp"
        if not os.path.isdir(tmp_dir):
            tmp_dir = "/tmp"
        self.tmp_dir = tmp_dir
        self.target_ipk = os.path.join(self.tmp_dir, "enigma2-plugin-skins-aglare.ipk")
        self.backup_tmdb_key = os.path.join(self.tmp_dir, "aglare_tmdb_key.bak")

        url_basename = os.path.basename(self.ipk_url.split("?", 1)[0])
        self.display_filename = url_basename or "enigma2-plugin-skins-aglare.ipk"

        from Components.ActionMap import ActionMap
        from Components.Label import Label
        from Components.ProgressBar import ProgressBar

        title_text = (
            "Downloading %s Update v%s" % (PLUGIN_NAME, self.version)
            if self.version
            else "Downloading %s Update" % PLUGIN_NAME
        )
        self["title"] = Label(title_text)
        self["filename"] = Label(self.display_filename)
        self["dest"] = Label("Target: %s" % self.target_ipk)

        self["progress"] = ProgressBar()
        self["percent"] = Label("0 %")
        self["size_info"] = Label("0 B / --")
        self["speed_info"] = Label("0 KB/s")
        self["eta_info"] = Label("ETA: Calculating...")
        self["status_msg"] = Label("Connecting to server...")
        self["changelog_info"] = Label(self.changelog)

        self["key_red"] = Label("Cancel")
        self["key_yellow"] = Label("")
        self["key_green"] = Label("")

        self._lock = threading.Lock()
        self._cancel_event = threading.Event()
        self._worker_thread = None
        self._notified_error = False

        self.status = "Connecting"
        self.downloaded_bytes = 0
        self.total_bytes = 0
        self.speed_bps = 0.0
        self.eta_seconds = None
        self.error_message = ""

        self.timer = eTimer() if eTimer is not None else None
        if self.timer is not None:
            self.timer.callback.append(self.update_progress)
        self.onClose.append(self._on_close)

        self["actions"] = ActionMap(
            ["SetupActions", "ColorActions"],
            {
                "cancel": self.key_cancel,
                "red": self.key_cancel,
                "yellow": self.key_yellow_pressed,
                "green": self.key_done,
                "ok": self.key_done,
            },
            -1,
        )

        self.onLayoutFinish.append(self.start_update)

    def _on_close(self):
        self._cancel_event.set()
        if self.timer is not None:
            try:
                self.timer.stop()
            except Exception:
                pass

    def start_update(self):
        with self._lock:
            self._cancel_event.clear()
            self._notified_error = False
            self.status = "Connecting"
            self.downloaded_bytes = 0
            self.total_bytes = 0
            self.speed_bps = 0.0
            self.eta_seconds = None
            self.error_message = ""

        self["key_red"].setText("Cancel")
        self["key_yellow"].setText("")
        self["key_green"].setText("")

        if self.timer is not None:
            self.timer.start(150, False)
        self._worker_thread = threading.Thread(target=self._worker, daemon=True)
        self._worker_thread.start()
        self.update_progress()

    def _set_state(self, **kwargs):
        with self._lock:
            for k, v in kwargs.items():
                setattr(self, k, v)

    def _get_snapshot(self):
        with self._lock:
            return {
                "status": self.status,
                "downloaded_bytes": self.downloaded_bytes,
                "total_bytes": self.total_bytes,
                "speed_bps": self.speed_bps,
                "eta_seconds": self.eta_seconds,
                "error_message": self.error_message,
            }

    def _cleanup_part_file(self, part_path):
        try:
            if os.path.exists(part_path):
                os.remove(part_path)
        except Exception:
            pass

    def _backup_tmdb_key(self):
        try:
            if os.path.exists(self.backup_tmdb_key):
                os.remove(self.backup_tmdb_key)
        except Exception:
            pass
        for candidate in (
            os.path.join(PLUGIN_DIR, "tmdb_key"),
            os.path.join(SKIN_DIR, "tmdb_api"),
        ):
            try:
                if os.path.isfile(candidate) and os.path.getsize(candidate) > 0:
                    shutil.copy2(candidate, self.backup_tmdb_key)
                    break
            except Exception:
                pass

    def _restore_tmdb_key(self):
        try:
            if os.path.isfile(self.backup_tmdb_key) and os.path.getsize(self.backup_tmdb_key) > 0 and os.path.isdir(PLUGIN_DIR):
                shutil.copy2(self.backup_tmdb_key, os.path.join(PLUGIN_DIR, "tmdb_key"))
        except Exception:
            pass
        try:
            if os.path.exists(self.backup_tmdb_key):
                os.remove(self.backup_tmdb_key)
        except Exception:
            pass

    def _worker(self):
        part_path = self.target_ipk + ".part"
        try:
            self._cleanup_part_file(part_path)
            if os.path.exists(self.target_ipk):
                try:
                    os.remove(self.target_ipk)
                except Exception:
                    pass

            ctx = None
            try:
                ctx = ssl.create_default_context()
                ctx.check_hostname = False
                ctx.verify_mode = ssl.CERT_NONE
            except Exception:
                pass

            req = Request(
                self.ipk_url,
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
                    "Cache-Control": "no-cache",
                    "Pragma": "no-cache",
                },
            )
            if ctx is not None:
                resp = urlopen(req, timeout=20, context=ctx)
            else:
                resp = urlopen(req, timeout=20)

            total_bytes = 0
            try:
                cl = resp.headers.get("Content-Length") if resp.headers else None
                if cl:
                    total_bytes = int(cl)
            except Exception:
                total_bytes = 0

            self._set_state(status="Downloading", total_bytes=total_bytes, downloaded_bytes=0)

            downloaded = 0
            start_t = time.time()
            last_stat_t = start_t
            last_stat_bytes = 0

            with open(part_path, "wb") as fp:
                while True:
                    if self._cancel_event.is_set():
                        self._cleanup_part_file(part_path)
                        self._set_state(status="Cancelled")
                        return
                    chunk = resp.read(32768)
                    if not chunk:
                        break
                    fp.write(chunk)
                    downloaded += len(chunk)

                    now_t = time.time()
                    dt = now_t - last_stat_t
                    if dt >= 0.25:
                        inst_speed = (downloaded - last_stat_bytes) / dt
                        avg_speed = downloaded / max(now_t - start_t, 0.1)
                        speed = inst_speed if inst_speed > 0 else avg_speed
                        eta = ((total_bytes - downloaded) / speed) if (total_bytes > downloaded and speed > 0) else None
                        last_stat_t = now_t
                        last_stat_bytes = downloaded
                        self._set_state(
                            downloaded_bytes=downloaded,
                            speed_bps=speed,
                            eta_seconds=eta,
                        )
                    else:
                        self._set_state(downloaded_bytes=downloaded)

            if self._cancel_event.is_set():
                self._cleanup_part_file(part_path)
                self._set_state(status="Cancelled")
                return

            if not os.path.isfile(part_path) or os.path.getsize(part_path) < 100000:
                size_got = os.path.getsize(part_path) if os.path.isfile(part_path) else 0
                self._cleanup_part_file(part_path)
                self._set_state(
                    status="Error",
                    error_message="Downloaded package is incomplete (%d bytes)." % size_got,
                )
                return

            os.replace(part_path, self.target_ipk)
            final_size = os.path.getsize(self.target_ipk)
            self._set_state(
                downloaded_bytes=final_size,
                total_bytes=total_bytes or final_size,
                speed_bps=0.0,
                eta_seconds=0,
                status="Installing",
            )

            # Backup TMDB key, remove old packages/files, install new IPK, restore key
            self._backup_tmdb_key()
            if any(
                os.path.isdir(p)
                for p in (
                    SKIN_DIR,
                    PLUGIN_DIR,
                    "/usr/share/enigma2/Aglare-FHD",
                    "/usr/share/enigma2/Aglare-FHD-PLI",
                )
            ):
                try:
                    subprocess.run(
                        ["opkg", "flag", "ok", PACKAGE_NAME],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        check=False,
                    )
                    subprocess.run(
                        [
                            "opkg",
                            "remove",
                            PACKAGE_NAME,
                            "enigma2-plugin-skins-aglare-fhd",
                            "enigma2-plugin-skins-aglare-fhd-pli",
                            "--force-depends",
                        ],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        check=False,
                    )
                except Exception:
                    pass
                for old_dir in (
                    SKIN_DIR,
                    PLUGIN_DIR,
                    "/usr/share/enigma2/Aglare-FHD",
                    "/usr/share/enigma2/Aglare-FHD-PLI",
                ):
                    try:
                        if os.path.isdir(old_dir):
                            shutil.rmtree(old_dir, ignore_errors=True)
                    except Exception:
                        pass

            subprocess.run(
                ["opkg", "flag", "ok", PACKAGE_NAME],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
            proc = subprocess.run(
                ["opkg", "install", "--force-overwrite", "--force-downgrade", self.target_ipk],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                check=False,
            )
            if proc.returncode == 0:
                subprocess.run(
                    ["opkg", "flag", "hold", PACKAGE_NAME],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    check=False,
                )

            self._restore_tmdb_key()
            try:
                if os.path.exists(self.target_ipk):
                    os.remove(self.target_ipk)
            except Exception:
                pass
            if hasattr(os, "sync"):
                try:
                    os.sync()
                except Exception:
                    pass

            if proc.returncode != 0:
                out_tail = (proc.stdout or "").strip().splitlines()
                detail = out_tail[-1] if out_tail else ("opkg exit code %d" % proc.returncode)
                self._set_state(status="Error", error_message=detail)
                return

            self._set_state(status="Completed")
        except Exception as e:
            self._cleanup_part_file(part_path)
            self._set_state(status="Error", error_message=str(e))

    def update_progress(self):
        snap = self._get_snapshot()
        status = snap["status"]
        down_b = snap["downloaded_bytes"]
        total_b = snap["total_bytes"]
        speed_bps = snap["speed_bps"]
        eta_s = snap["eta_seconds"]
        err_msg = snap["error_message"]

        if status == "Installing":
            pct = 100
        elif total_b > 0:
            pct = max(0, min(100, int((down_b * 100) / total_b)))
        elif status == "Completed":
            pct = 100
        else:
            pct = 0

        self["progress"].setValue(pct)
        self["percent"].setText("%d %%" % pct)

        down_str = _format_bytes(down_b)
        total_str = _format_bytes(total_b) if total_b > 0 else "--"
        self["size_info"].setText("%s / %s" % (down_str, total_str))

        if status == "Connecting":
            self["speed_info"].setText("0 KB/s")
            self["eta_info"].setText("ETA: Calculating...")
            self["status_msg"].setText("Connecting to server...")
        elif status == "Downloading":
            self["speed_info"].setText("%s/s" % _format_bytes(speed_bps))
            self["eta_info"].setText("ETA: %s" % _format_eta(eta_s))
            self["status_msg"].setText("Downloading update package...")
        elif status == "Installing":
            self["speed_info"].setText("")
            self["eta_info"].setText("Please wait, installing package...")
            self["status_msg"].setText("Installing Aglare IPK...")
            self["key_red"].setText("")
            self["key_yellow"].setText("")
            self["key_green"].setText("")
        elif status == "Completed":
            if self.timer is not None:
                self.timer.stop()
            self["speed_info"].setText("Done")
            self["eta_info"].setText("Restart Enigma2 (GUI) to apply changes.")
            self["status_msg"].setText("Update Installed Successfully!")
            self["key_red"].setText("")
            self["key_yellow"].setText("Close")
            self["key_green"].setText("Restart GUI [ OK ]")
        elif status == "Error":
            if self.timer is not None:
                self.timer.stop()
            short_err = err_msg if len(err_msg) <= 45 else (err_msg[:42] + "...")
            self["speed_info"].setText("")
            self["eta_info"].setText("Update Failed")
            self["status_msg"].setText("Error: %s" % short_err if short_err else "Update Error!")
            self["key_red"].setText("Close")
            self["key_yellow"].setText("Retry")
            self["key_green"].setText("Close [ OK ]")
            if not self._notified_error:
                self._notified_error = True
                try:
                    from Screens.MessageBox import MessageBox
                    self.session.open(
                        MessageBox,
                        "Update Failed:\n%s" % (err_msg or "Unknown error"),
                        MessageBox.TYPE_ERROR,
                    )
                except Exception:
                    pass
        elif status == "Cancelled":
            if self.timer is not None:
                self.timer.stop()
            self["speed_info"].setText("")
            self["eta_info"].setText("Cancelled")
            self["status_msg"].setText("Download Cancelled.")
            self["key_red"].setText("")
            self["key_yellow"].setText("")
            self["key_green"].setText("Close [ OK ]")

    def key_cancel(self):
        status = self._get_snapshot()["status"]
        if status == "Installing":
            return
        if status in ("Connecting", "Downloading"):
            from Screens.MessageBox import MessageBox
            self.session.openWithCallback(
                self.confirm_cancel,
                MessageBox,
                "Are you sure you want to cancel the update download?",
                MessageBox.TYPE_YESNO,
            )
        elif status == "Completed":
            self.close("done")
        elif status == "Error":
            self.close("error")
        else:
            self.close("cancelled")

    def confirm_cancel(self, confirmed):
        if confirmed:
            self._cancel_event.set()
            if self.timer is not None:
                try:
                    self.timer.stop()
                except Exception:
                    pass
            self.close("cancelled")

    def key_yellow_pressed(self):
        status = self._get_snapshot()["status"]
        if status == "Error":
            self.start_update()
        elif status == "Completed":
            self.close("done")

    def key_done(self):
        status = self._get_snapshot()["status"]
        if status == "Completed":
            self.close("restart")
        elif status == "Error":
            self.close("error")
        elif status == "Cancelled":
            self.close("cancelled")


class OnlineUpdateMixin(object):
    """
    Asynchronous GitHub update checker & installer mixin for Aglare.
    Reads update.json, updates 'update_status', and opens AglareDownloadProgress on confirmation.
    """

    def init_update_widget(self):
        from Components.Label import Label
        self["update_status"] = Label("")
        self.update_info = LATEST_UPDATE_INFO

    def start_online_update_check(self, force=False):
        now = time.time()
        if not force and LATEST_UPDATE_INFO and (now - LAST_CHECK_TIME < 600):
            self.update_info = LATEST_UPDATE_INFO
            self._apply_cached_update_status()
            return

        self._safe_update_status("Checking update...", (0, 229, 255))
        threading.Thread(
            target=self._check_online_update,
            args=(force,),
            daemon=True,
        ).start()

    def _safe_update_status(self, text, rgb=None):
        if not getattr(self, "session", None) or "update_status" not in self:
            return
        try:
            self["update_status"].setText(text)
            if rgb and gRGB and getattr(self["update_status"], "instance", None):
                self["update_status"].instance.setForegroundColor(gRGB(*rgb))
        except Exception:
            pass

    def _apply_cached_update_status(self):
        if not self.update_info:
            return
        remote_version = str(self.update_info.get("version", "")).strip()
        if not remote_version:
            self._safe_update_status("Up to date", (0, 230, 118))
            return

        local_ver = parse_version(PLUGIN_VERSION)
        remote_ver = parse_version(remote_version)
        if remote_ver > local_ver:
            self._safe_update_status(
                "Update available: v%s" % remote_version, (255, 214, 0)
            )
        else:
            self._safe_update_status("Up to date", (0, 230, 118))

    def _check_online_update(self, manual=False):
        global LAST_CHECK_TIME
        url = get_raw_update_url(UPDATE_JSON_URL)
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
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
                    "Cache-Control": "no-cache",
                    "Pragma": "no-cache",
                },
            )
            if ctx is not None:
                resp = urlopen(req, timeout=10, context=ctx)
            else:
                resp = urlopen(req, timeout=10)

            raw_text = resp.read().decode("utf-8", "ignore")
            data = json.loads(raw_text)
            LAST_CHECK_TIME = time.time()
            safe_call_from_thread(self._handle_update_response, data, manual)
        except Exception as e:
            print("[Aglare][Update] Online update check error: %s" % e)
            safe_call_from_thread(self._handle_update_error, str(e), manual)

    def _handle_update_response(self, data, manual=False):
        global LATEST_UPDATE_INFO
        if not isinstance(data, dict):
            self._safe_update_status("")
            return

        remote_version = str(data.get("version", "")).strip()
        changelog = str(data.get("changelog", "")).strip()
        script_url = str(data.get("script_url", "")).strip()
        ipk_url = str(data.get("ipk_url") or data.get("package_url") or "").strip()

        self.update_info = {
            "version": remote_version,
            "changelog": changelog,
            "script_url": script_url,
            "ipk_url": ipk_url,
        }
        LATEST_UPDATE_INFO = self.update_info

        if not remote_version:
            self._safe_update_status("Up to date", (0, 230, 118))
            if manual:
                self.show_update_info()
            return

        local_ver = parse_version(PLUGIN_VERSION)
        remote_ver = parse_version(remote_version)

        if remote_ver > local_ver:
            self._safe_update_status(
                "Update available: v%s" % remote_version, (255, 214, 0)
            )
            msg = (
                "New update available for %s!\n\n"
                "• Current Version: v%s\n"
                "• Latest Version: v%s\n\n"
                % (PLUGIN_NAME, PLUGIN_VERSION, remote_version)
            )
            if changelog:
                msg += "What's New:\n%s\n\n" % changelog
            msg += "Do you want to install this update now?"

            from Screens.MessageBox import MessageBox
            self.session.openWithCallback(
                self._on_update_prompt_answer,
                MessageBox,
                msg,
                MessageBox.TYPE_YESNO,
            )
        else:
            self._safe_update_status("Up to date", (0, 230, 118))
            if manual:
                self.show_update_info()

    def _on_update_prompt_answer(self, confirmed):
        if confirmed:
            self._install_online_update()
        else:
            if self.update_info and self.update_info.get("version"):
                self._safe_update_status(
                    "Update available: v%s" % self.update_info["version"], (255, 214, 0)
                )

    def _handle_update_error(self, err_msg, manual=False):
        self._safe_update_status("")
        if manual:
            from Screens.MessageBox import MessageBox
            self.session.open(
                MessageBox,
                "Could not check for updates:\n%s" % err_msg,
                MessageBox.TYPE_WARNING,
                timeout=5,
            )

    def _install_online_update(self):
        info = self.update_info or {}
        remote_version = str(info.get("version", "")).strip()
        raw_ipk = str(info.get("ipk_url") or "").strip()
        if raw_ipk:
            ipk_url = get_raw_update_url(raw_ipk)
        else:
            ipk_url = DEFAULT_IPK_URL_TEMPLATE % (remote_version or PLUGIN_VERSION)

        self._safe_update_status("Downloading update...", (0, 229, 255))
        self.session.openWithCallback(
            self._on_download_progress_closed,
            AglareDownloadProgress,
            ipk_url=ipk_url,
            version=remote_version,
            changelog=info.get("changelog", ""),
            script_url=info.get("script_url", ""),
        )

    def _on_download_progress_closed(self, result=None):
        if result == "restart":
            self._safe_update_status("Update completed", (0, 230, 118))
            if hasattr(self, "restartGUI"):
                self.restartGUI(True)
            else:
                from Screens.Standby import TryQuitMainloop
                self.session.open(TryQuitMainloop, 3)
        elif result == "done":
            self._safe_update_status("Update completed", (0, 230, 118))
        elif result == "cancelled":
            if self.update_info and self.update_info.get("version"):
                self._safe_update_status(
                    "Update available: v%s" % self.update_info["version"], (255, 214, 0)
                )
        elif result == "error":
            self._safe_update_status("Update failed", (255, 50, 50))

    def _on_update_finished(self, *args, **kwargs):
        from Screens.MessageBox import MessageBox
        self._safe_update_status("Update completed", (0, 230, 118))

        def _confirm_restart(answer):
            if answer is True:
                if hasattr(self, "restartGUI"):
                    self.restartGUI(True)
                else:
                    from Screens.Standby import TryQuitMainloop
                    self.session.open(TryQuitMainloop, 3)

        self.session.openWithCallback(
            _confirm_restart,
            MessageBox,
            "%s update finished!\n\nDo you want to restart Enigma2 (GUI) now to apply changes?" % PLUGIN_NAME,
            MessageBox.TYPE_YESNO,
        )

    def show_update_info(self):
        from Screens.MessageBox import MessageBox
        if hasattr(self, "update_info") and self.update_info:
            remote_ver = self.update_info.get("version", "")
            if remote_ver and parse_version(remote_ver) > parse_version(PLUGIN_VERSION):
                ch = self.update_info.get("changelog", "")
                msg = "Update Available: v%s (Current: v%s)\n\n" % (remote_ver, PLUGIN_VERSION)
                if ch:
                    msg += "What's New:\n%s\n\n" % ch
                msg += "Do you want to install this update now?"
                self.session.openWithCallback(
                    self._on_update_prompt_answer,
                    MessageBox,
                    msg,
                    MessageBox.TYPE_YESNO,
                )
                return

        info_text = (
            "%s (v%s)\n\n"
            "Status: Up to date\n"
            "GitHub: https://github.com/levi-45/OpenTR-AGlare"
            % (PLUGIN_NAME, PLUGIN_VERSION)
        )
        self.session.open(MessageBox, info_text, MessageBox.TYPE_INFO, timeout=6)
