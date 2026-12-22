# -*- coding: utf-8 -*-
#!/usr/bin/python

#  This plugin is NOT free software. It is open source, you are allowed to
#  modify it (if you keep the license), but it may not be commercially
#  distributed other than under the conditions noted above.
#  Lululla coder 2022.07.20
# NOT REMOVE DISCLAIMER!!!
# Made from @Lululla 122023 - v.1.2

import glob
import os
import re
import sys

from Components.config import config

try:
    from Tools.Directories import SCOPE_PLUGINS
except ImportError:
    SCOPE_PLUGINS = None

try:
    from Tools.Directories import SCOPE_SKIN as SCOPE_GUISKIN
except ImportError:
    try:
        from Tools.Directories import SCOPE_GUISKIN
    except ImportError:
        SCOPE_GUISKIN = None

from Tools.Directories import fileExists, resolveFilename

colorend = "\033[m"
colorstart = "\033[31m"
PY3 = sys.version_info.major >= 3
pythonFull = "%s.%s" % (sys.version_info.major, sys.version_info.minor)
_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)


def _get_skin_paths(skin_dir_override=None, components_dir_override=None, tmp_dir_override=None):
    tmp_dir = tmp_dir_override or ("/var/volatile/tmp" if os.path.isdir("/var/volatile/tmp") else "/tmp")
    if not os.path.isdir(tmp_dir):
        tmp_dir = "/tmp"
    try:
        cur_skin = config.skin.primary_skin.value.replace("/skin.xml", "").strip("/")
    except Exception:
        cur_skin = "Aglare"

    if skin_dir_override:
        skin_base_fold = os.path.normpath(skin_dir_override)
        guiskin_root = os.path.dirname(skin_base_fold)
    else:
        guiskin_root = "/usr/share/enigma2"
        if SCOPE_GUISKIN is not None:
            try:
                resolved = resolveFilename(SCOPE_GUISKIN, "")
                if resolved:
                    guiskin_root = resolved.rstrip("/\\")
            except Exception:
                pass
        skin_base_fold = os.path.join(guiskin_root, cur_skin)

    if components_dir_override:
        comp_root = os.path.normpath(components_dir_override)
    else:
        comp_root = "/usr/lib/enigma2/python/Components"
        if SCOPE_PLUGINS is not None:
            try:
                resolved_comp = resolveFilename(SCOPE_PLUGINS, "../Components")
                if resolved_comp:
                    comp_root = os.path.normpath(resolved_comp)
            except Exception:
                pass

    user_skin_file = os.path.join(tmp_dir, "merged_%s.xml" % cur_skin)
    user_log = os.path.join(tmp_dir, "my_debug.log")
    return {
        "cur_skin": cur_skin,
        "guiskin_root": guiskin_root,
        "skin_base_fold": skin_base_fold,
        "comp_root": comp_root,
        "user_skin_file": user_skin_file,
        "user_log": user_log,
    }


def checklogskin(data, log_path=None):
    target_log = log_path or "/tmp/my_debug.log"
    try:
        print(colorstart + str(data) + colorend)
        with open(target_log, "a", encoding="utf-8", errors="ignore") as log_file:
            log_file.write(str(data) + "\n")
    except Exception as e:
        print("[checkskin] Error logging data: %s" % str(e))


def readXMLfile(XMLfilename, log_path=None):
    try:
        myPath = os.path.realpath(XMLfilename)
        if not os.path.exists(myPath):
            return ""
        with open(myPath, "r", encoding="utf-8", errors="ignore") as myFile:
            raw = myFile.read()
        return _COMMENT_RE.sub("", raw)
    except Exception as e:
        checklogskin("Error reading XML file %s: %s" % (XMLfilename, str(e)), log_path)
        return ""


def _component_exists(comp_dir, comp_name):
    base = os.path.join(comp_dir, comp_name)
    if fileExists(base + ".py") or fileExists(base + ".pyc") or fileExists(base + ".pyo"):
        return True
    parent_dir = os.path.dirname(base)
    leaf = os.path.basename(base)
    pycache_dir = os.path.join(parent_dir, "__pycache__")
    if os.path.isdir(pycache_dir):
        if glob.glob(os.path.join(pycache_dir, "%s.cpython-*.pyc" % leaf)):
            return True
    return False


def checkComponent(myContent, look4Component, myPath, found_files, skin_base_fold=None, guiskin_root=None, log_path=None):
    kind = look4Component.lower()
    checklogskin("Checking %s components..." % look4Component, log_path)

    def upShowFile(name):
        checklogskin("Missing %s: %s" % (kind, name), log_path)

    try:
        if kind == "convert":
            matches = re.findall(r'<convert\s+type="([a-zA-Z0-9_/\.]+)"', myContent, flags=re.IGNORECASE)
        else:
            matches = re.findall(r' %s="([a-zA-Z0-9_/\.]+)"' % re.escape(look4Component), myContent)
        items = sorted(set(matches))
        checklogskin("Found %s (%d): %s" % (kind, len(items), items), log_path)

        for component in items:
            if kind in ("render", "convert"):
                if not _component_exists(myPath, component):
                    upShowFile(os.path.join(myPath, component + ".py"))
            elif kind in ("pixmap", "image"):
                resolved = None
                if os.path.isabs(component):
                    if os.path.exists(component):
                        resolved = os.path.normpath(component)
                else:
                    candidates = []
                    if skin_base_fold:
                        candidates.append(os.path.join(skin_base_fold, component))
                    if guiskin_root:
                        candidates.append(os.path.join(guiskin_root, component))
                        candidates.append(os.path.join(guiskin_root, "skin_default", component))
                    for cand in candidates:
                        if os.path.exists(cand):
                            resolved = os.path.normpath(cand)
                            break
                if resolved is not None:
                    found_files.add(resolved)
                else:
                    upShowFile(component)
    except Exception as e:
        checklogskin("Error in checkComponent (%s): %s" % (look4Component, str(e)), log_path)


def find_unused_images(base_path, used_files, log_path=None):
    unused_images = []
    if not base_path or not os.path.isdir(base_path):
        return unused_images

    normalized_used = set(os.path.normpath(p) for p in (used_files or ()))
    for root, _dirs, files in os.walk(base_path):
        for fname in sorted(files):
            if fname.lower().endswith((".png", ".jpg", ".jpeg", ".gif", ".bmp")):
                full_path = os.path.normpath(os.path.join(root, fname))
                if full_path not in normalized_used:
                    unused_images.append(full_path)

    if unused_images:
        checklogskin("Unused images found (%d):" % len(unused_images), log_path)
        for image in unused_images:
            checklogskin("  " + image, log_path)
    return unused_images


def check_module_skin(skin_dir=None, components_dir=None, tmp_dir=None):
    paths = _get_skin_paths(skin_dir, components_dir, tmp_dir)
    cur_skin = paths["cur_skin"]
    guiskin_root = paths["guiskin_root"]
    skin_base_fold = paths["skin_base_fold"]
    comp_root = paths["comp_root"]
    user_skin_file = paths["user_skin_file"]
    user_log = paths["user_log"]

    for old_file in (user_skin_file, user_log):
        try:
            if fileExists(old_file) or os.path.exists(old_file):
                os.remove(old_file)
        except OSError:
            pass

    checklogskin("==INIT CHECK MY SKIN %s==" % cur_skin, user_log)
    checklogskin("skin_base_fold %s" % skin_base_fold, user_log)
    checklogskin("python ver. %s" % pythonFull, user_log)

    try:
        parts = []
        used_files = set()

        for root, _dirs, files in os.walk(skin_base_fold):
            for f in sorted(files):
                if f.endswith(".xml"):
                    parts.append(readXMLfile(os.path.join(root, f), user_log))

        user_skin = ""
        if parts:
            user_skin = "<skin>\n" + "".join(parts) + "</skin>\n"
            with open(user_skin_file, "w", encoding="utf-8") as myFile:
                checklogskin("write myFile %s" % user_skin_file, user_log)
                myFile.write(user_skin)

        checkComponent(
            user_skin,
            "render",
            os.path.join(comp_root, "Renderer"),
            used_files,
            log_path=user_log,
        )
        checkComponent(
            user_skin,
            "convert",
            os.path.join(comp_root, "Converter"),
            used_files,
            log_path=user_log,
        )
        checkComponent(
            user_skin,
            "pixmap",
            guiskin_root,
            used_files,
            skin_base_fold=skin_base_fold,
            guiskin_root=guiskin_root,
            log_path=user_log,
        )
        checkComponent(
            user_skin,
            "image",
            guiskin_root,
            used_files,
            skin_base_fold=skin_base_fold,
            guiskin_root=guiskin_root,
            log_path=user_log,
        )

        find_unused_images(skin_base_fold, used_files, log_path=user_log)
    except Exception as e:
        checklogskin("Error in check_module_skin: %s" % str(e), user_log)

    checklogskin("==FINISH CHECK MY SKIN %s==" % cur_skin, user_log)
    return user_log
