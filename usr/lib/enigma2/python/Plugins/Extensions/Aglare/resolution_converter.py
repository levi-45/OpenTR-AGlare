#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
##############################################################################
Resolution Converter for Aglare Skin (OpenATV / EGAMI / OpenBH / OpenViX / OpenPLi)
Converts FHD (1920x1080) XML skin definitions to WQHD (2560x1440) on demand.
Converts skin assets into *_wqhd/ folders on demand while keeping FHD untouched.
Scale factor: 4/3 (~1.333333).
##############################################################################
"""

import re
import shutil
import sys
from os import listdir, makedirs, stat, utime, walk
from os.path import abspath, dirname, exists, isdir, join, relpath

try:
    from . import SYSTEM_DIR
except (ImportError, ValueError):
    SYSTEM_DIR = dirname(abspath(__file__))

SCALE_FACTOR = 4.0 / 3.0


def scale_val(val_str, factor=SCALE_FACTOR):
    try:
        val = float(val_str)
        return str(int(round(val * factor)))
    except ValueError:
        return val_str


def scale_comma_values(val_str, factor=SCALE_FACTOR):
    parts = val_str.split(",")
    res = []
    for p in parts:
        p_strip = p.strip()
        if p_strip.lstrip("-").isdigit():
            res.append(str(int(round(int(p_strip) * factor))))
        else:
            m_expr = re.match(r'^e([+-])(\d+)$', p_strip)
            if m_expr:
                scaled_num = int(round(int(m_expr.group(2)) * factor))
                res.append(f"e{m_expr.group(1)}{scaled_num}")
            else:
                res.append(p_strip)
    return ",".join(res)


def scale_font_spec(font_str, factor=SCALE_FACTOR):
    parts = font_str.split(";")
    if len(parts) >= 2:
        font_family = parts[0].strip().lower()
        new_parts = [parts[0]]
        for part in parts[1:]:
            p_strip = part.strip()
            if p_strip.isdigit():
                val = int(p_strip)
                scaled_val = int(round(val * factor))
                # FreeType FTC_SBitRec limits signed char xadvance to 127.
                if "icomoon" in font_family and scaled_val > 125:
                    scaled_val = 120
                new_parts.append((" " if part.startswith(" ") else "") + str(scaled_val))
            else:
                new_parts.append(part)
        return ";".join(new_parts)
    return font_str


def scale_applet_code(code, factor=SCALE_FACTOR):
    """Scales hardcoded pixel dimensions inside embedded Python <applet> scripts."""
    if not code:
        return ""

    def repl_tuple(m):
        prefix = m.group(1)
        vals = m.group(2)
        trailing = m.group(3)
        scaled = [str(int(round(float(v.strip()) * factor))) for v in vals.split(",")]
        return f"{prefix} = {', '.join(scaled)}{trailing}"

    for pat in (
        r"^([ \t]*\bLEFT_PAD,\s*RIGHT_PAD,\s*TOP_PAD)\s*=\s*([0-9, ]+?)(\s*(?:#.*)?)$",
        r"^([ \t]*\bICON_X,\s*ICON_Y)\s*=\s*([0-9, ]+?)(\s*(?:#.*)?)$",
        r"^([ \t]*\bICON_W,\s*ICON_H)\s*=\s*([0-9, ]+?)(\s*(?:#.*)?)$",
        r"^([ \t]*\bMIN_W,\s*MAX_W)\s*=\s*([0-9, ]+?)(\s*(?:#.*)?)$",
    ):
        code = re.sub(pat, repl_tuple, code, flags=re.MULTILINE)

    for var in ["ROW_H", "MIN_TXT_H", "MAX_H", "BOTTOM_MARGIN"]:
        code = re.sub(
            rf"\b({var}\s*=\s*)(\d+)",
            lambda m: f"{m.group(1)}{int(round(int(m.group(2)) * factor))}",
            code,
        )

    messagebox_vars = [
        "offset_textx", "offset_texty", "offset_listposx", "offset_listposy",
        "offset_listwidth", "offset_listheight", "offset_textwidth", "offset_textheight",
        "min_width", "min_height", "space_padding",
    ]
    for var in messagebox_vars:
        code = re.sub(
            rf"^([ \t]*{var}\s*=\s*)(\d+)",
            lambda m: f"{m.group(1)}{int(round(int(m.group(2)) * factor))}",
            code,
            flags=re.MULTILINE,
        )

    code = re.sub(
        r"offset\s*=\s*(\d+)\s+if\s+listheight\s*(>|&gt;)\s*0\s+else\s+(\d+)",
        lambda m: f"offset = {int(round(int(m.group(1)) * factor))} if listheight {m.group(2)} 0 else {int(round(int(m.group(3)) * factor))}",
        code,
    )
    code = re.sub(r"\bFB_W,\s*FB_H\s*=\s*1920,\s*1080\b", "FB_W, FB_H = 2560, 1440", code)
    code = re.sub(
        r"ePoint\(\s*(\d+)\s*,\s*txt_h\s*\)",
        lambda m: f"ePoint({int(round(int(m.group(1)) * factor))}, txt_h)",
        code,
    )
    code = re.sub(
        r"\bwin_w\s*-\s*(\d+)\b",
        lambda m: f"win_w - {int(round(int(m.group(1)) * factor))}",
        code,
    )
    code = re.sub(
        r"setItemHeight\(\s*(\d+)\s*\)",
        lambda m: f"setItemHeight({int(round(int(m.group(1)) * factor))})",
        code,
    )
    return code


def scale_templated_multi_content(text, factor=SCALE_FACTOR):
    """Scales coordinates, sizes, fonts, borders, and item heights inside TemplatedMultiContent blocks."""
    if not text:
        return ""

    text = re.sub(
        r'pos\s*=\s*\(\s*(\d+)\s*,\s*(\d+)\s*\)',
        lambda m: f"pos = ({int(round(int(m.group(1)) * factor))}, {int(round(int(m.group(2)) * factor))})",
        text,
    )
    text = re.sub(
        r'size\s*=\s*\(\s*(\d+)\s*,\s*(\d+)\s*\)',
        lambda m: f"size = ({int(round(int(m.group(1)) * factor))}, {max(1, int(round(int(m.group(2)) * factor)))})",
        text,
    )
    text = re.sub(
        r'gFont\(\s*(["\'][^"\']+["\'])\s*,\s*(\d+)\s*\)',
        lambda m: f"gFont({m.group(1)}, {int(round(int(m.group(2)) * factor))})",
        text,
    )
    text = re.sub(
        r'"itemHeight"\s*:\s*(\d+)',
        lambda m: f'"itemHeight": {int(round(int(m.group(1)) * factor))}',
        text,
    )
    text = re.sub(
        r'"itemWidth"\s*:\s*(\d+)',
        lambda m: f'"itemWidth": {int(round(int(m.group(1)) * factor))}',
        text,
    )
    text = re.sub(
        r'\(\s*(\d+)\s*,\s*\[',
        lambda m: f"({int(round(int(m.group(1)) * factor))}, [",
        text,
    )
    text = re.sub(
        r'border_width\s*=\s*(\d+)',
        lambda m: f"border_width = {max(1, int(round(int(m.group(1)) * factor)))}",
        text,
    )
    text = re.sub(
        r'\b(cornerRadius|radius)\s*=\s*(\d+)',
        lambda m: f"{m.group(1)}={max(1, int(round(int(m.group(2)) * factor))) if int(m.group(2)) > 0 else 0}",
        text,
    )
    return text


def convert_xml_to_wqhd(xml_content, factor=SCALE_FACTOR):
    """Converts FHD (1920x1080) XML skin definition to WQHD (2560x1440)."""
    if not xml_content:
        return ""

    lcd_blocks = []

    def _stash_lcd_screen(m):
        idx = len(lcd_blocks)
        lcd_blocks.append(m.group(0))
        return f"__AGLARE_LCD_SCREEN_{idx}__"

    xml_content = re.sub(
        r'<screen\b[^>]*\bid=["\'](?!0["\'])\d+["\'][^>]*>.*?</screen>',
        _stash_lcd_screen,
        xml_content,
        flags=re.DOTALL,
    )

    xml_content = re.sub(r'\bxres=["\']1920["\']', 'xres="2560"', xml_content)
    xml_content = re.sub(r'\byres=["\']1080["\']', 'yres="1440"', xml_content)
    xml_content = re.sub(
        r'\bresolution=["\']1920,\s*1080["\']', 'resolution="2560,1440"', xml_content
    )

    def repl_pointer(m):
        val = m.group(2)
        if ":" in val:
            path, coords = val.split(":", 1)
            return f"pointer={m.group(1)}{path}:{scale_comma_values(coords, factor)}{m.group(1)}"
        return f"pointer={m.group(1)}{scale_comma_values(val, factor)}{m.group(1)}"

    xml_content = re.sub(r'\bpointer=(["\'])([^"\']+)\1', repl_pointer, xml_content)

    comma_attrs = [
        "position", "size", "offset", "picOffset", "shadowOffset",
        "padding", "textPadding", "textOffset", "itemSpacing",
        "text1Pos", "text2Pos", "text3Pos", "text4Pos",
        "setPict", "setTemp", "setTempUnits", "setTime",
        "setWind", "setWindPict", "setWindUnits",
        "CoolIconSize", "CoolBarSize", "CoolBarSizeSa",
        "columnsCompactDescription", "columnsOriginal",
        "fontSizesCompact", "fontSizesMinimal", "fontSizesOriginal",
        "itemHeights",
    ]
    for attr in comma_attrs:
        pattern = re.compile(r"\b(" + attr + r')=(["\'])([^"\']+)\2')

        def repl_comma(m):
            attr_name = m.group(1)
            quote = m.group(2)
            val = m.group(3)
            if attr_name == "size" and val.strip().replace(" ", "") == "2560,1440":
                return f"{attr_name}={quote}2560,1440{quote}"
            return f"{attr_name}={quote}{scale_comma_values(val, factor)}{quote}"

        xml_content = pattern.sub(repl_comma, xml_content)

    font_pattern = re.compile(r'\b([a-zA-Z0-9_]*[Ff]ont[a-zA-Z0-9_]*|fonts)=(["\'])([^"\']+)\2')

    def repl_font(m):
        attr_name = m.group(1)
        quote = m.group(2)
        val = m.group(3)
        if "," in val and ";" in val:
            scaled = ",".join(scale_font_spec(f, factor) for f in val.split(","))
        else:
            scaled = scale_font_spec(val, factor)
        return f"{attr_name}={quote}{scaled}{quote}"

    xml_content = font_pattern.sub(repl_font, xml_content)

    single_num_attrs = [
        "cornerRadius", "itemCornerRadius", "itemCornerRadiusSelected", "scrollbarRadius",
        "height", "itemHeight", "serviceItemHeight", "rowHeight", "fontHeight", "itemWidth",
        "sizey", "progressbarHeight", "progressBarWidth", "pbarHeight", "pbarLargeWidth",
        "scrollbarWidth", "itemsDistances", "fieldMargins", "nonplayableMargins",
        "listMarginLeft", "listMarginRight", "space", "gap", "spacing", "spaceIconeText",
        "spaceRight", "iconMargin", "iconsWidth", "dateWidth", "durationWidth", "posDuration",
        "posEvent", "postxt", "treeDescription", "colPosition", "splitPosition", "satPosLeft",
        "compactColumn", "CoolDateHPos", "CoolDatePos", "CoolDateWidth", "CoolDirInfoWidth",
        "CoolFolderSize", "CoolIconHPos", "CoolIconPos", "CoolMovieHPos", "CoolMoviePiconPos",
        "CoolMoviePiconSize", "CoolMoviePos", "CoolMovieSize", "CoolPiconHPos",
        "CoolPiconHeight", "CoolPiconPos", "CoolPiconWidth", "CoolProgressHPos",
        "CoolProgressPos", "CoolSelNumTxtWidth", "CoolBarHPos", "CoolBarPos", "CoolCSPos",
        "CoolCSWidth", "rowSplit", "topHeight", "bottomHeight", "indent", "pbarShift",
        "partIconeShiftCompact", "partIconeShiftMinimal", "partIconeShiftOriginal",
        "dirShift", "trashShift", "width",
    ]
    for attr in single_num_attrs:
        pattern = re.compile(r"\b(" + attr + r')=(["\'])(\d+)\2')
        xml_content = pattern.sub(
            lambda m: f"{m.group(1)}={m.group(2)}{scale_val(m.group(3), factor)}{m.group(2)}",
            xml_content,
        )

    def repl_parameter_tag(m):
        tag = m.group(0)
        name_m = re.search(r'name=["\']([^"\']+)["\']', tag)
        val_m = re.search(r'value=(["\'])([^"\']+)\1', tag)
        if not val_m:
            return tag
        quote = val_m.group(1)
        val = val_m.group(2).strip()
        name = name_m.group(1) if name_m else ""
        if val.startswith("*") or name in ("AboutHddSplit", "AllowUserDatesAndTimes"):
            return tag
        if ";" in val:
            scaled_val = scale_font_spec(val, factor)
        elif "," in val:
            scaled_val = scale_comma_values(val, factor)
        elif val.isdigit():
            scaled_val = scale_val(val, factor)
        else:
            scaled_val = val
        return tag.replace(val_m.group(0), f'value={quote}{scaled_val}{quote}')

    xml_content = re.sub(r'<parameter\b[^>]*>', repl_parameter_tag, xml_content)

    xml_content = re.sub(
        r'<(applet\b[^>]*)>(.*?)</applet>',
        lambda m: f"<{m.group(1)}>{scale_applet_code(m.group(2), factor)}</applet>",
        xml_content,
        flags=re.DOTALL,
    )
    xml_content = re.sub(
        r'<(convert\b[^>]*type=["\']TemplatedMultiContent["\'][^>]*)>(.*?)</convert>',
        lambda m: f"<{m.group(1)}>{scale_templated_multi_content(m.group(2), factor)}</convert>",
        xml_content,
        flags=re.DOTALL,
    )

    for idx, block in enumerate(lcd_blocks):
        xml_content = xml_content.replace(f"__AGLARE_LCD_SCREEN_{idx}__", block)

    return xml_content


def get_sample_dir(resolution="FHD"):
    """Returns unified modular sample directory path."""
    return join(SYSTEM_DIR, "sample")


def get_skin_dir(skin_name="Aglare"):
    """Finds active skin directory on receiver or development workspace."""
    if skin_name and (str(skin_name).startswith("/") or (len(str(skin_name)) > 1 and str(skin_name)[1] == ":")):
        if exists(skin_name):
            return skin_name
    for base in [f"/usr/share/enigma2/{skin_name}", "/usr/share/enigma2/Aglare"]:
        if exists(join(base, "buttons")):
            return base
    curr = dirname(abspath(__file__))
    for _ in range(7):
        cand = join(curr, "share", "enigma2", skin_name)
        if exists(join(cand, "buttons")):
            return cand
        cand_default = join(curr, "share", "enigma2", "Aglare")
        if exists(join(cand_default, "buttons")):
            return cand_default
        curr = dirname(curr)
    return f"/usr/share/enigma2/{skin_name}"


def copy_directory_contents(src, dst):
    if not exists(src):
        return False
    makedirs(dst, exist_ok=True)
    for item in listdir(src):
        s = join(src, item)
        d = join(dst, item)
        try:
            if isdir(s):
                copy_directory_contents(s, d)
            else:
                shutil.copy2(s, d)
        except Exception as e:
            print(f"[Aglare] Error copying {s} to {d}: {e}")
    return True


def scale_png_image(src_path, dst_path, target_width=None, target_height=None, factor=SCALE_FACTOR):
    """Scales a PNG/JPG image using Pillow (with PyQt fallback)."""
    dst_dir = dirname(dst_path)
    if not exists(dst_dir):
        makedirs(dst_dir, exist_ok=True)

    try:
        from PIL import Image
        with Image.open(src_path) as img:
            orig_w, orig_h = img.size
            if target_width is None or target_height is None:
                tw = max(1, int(round(orig_w * factor)))
                th = max(1, int(round(orig_h * factor)))
            else:
                tw, th = int(round(target_width)), int(round(target_height))

            is_jpeg = src_path.lower().endswith((".jpg", ".jpeg"))
            if is_jpeg:
                if img.mode != "RGB":
                    img = img.convert("RGB")
            else:
                if img.mode not in ("RGBA", "RGB"):
                    img = img.convert("RGBA")

            resample = getattr(getattr(Image, "Resampling", Image), "LANCZOS", Image.BICUBIC)
            scaled = img.resize((tw, th), resample)
            if is_jpeg:
                scaled.save(dst_path, "JPEG", quality=95)
            else:
                scaled.save(dst_path, "PNG")
            return True
    except Exception:
        pass

    try:
        try:
            from PyQt6.QtGui import QImage
            from PyQt6.QtCore import Qt
        except ImportError:
            from PyQt5.QtGui import QImage
            from PyQt5.QtCore import Qt
        qimg = QImage(src_path)
        if not qimg.isNull():
            tw = int(round(target_width if target_width else qimg.width() * factor))
            th = int(round(target_height if target_height else qimg.height() * factor))
            mode = getattr(Qt.TransformationMode, "SmoothTransformation", 1)
            scaled = qimg.scaled(tw, th, transformMode=mode)
            fmt = "JPEG" if src_path.lower().endswith((".jpg", ".jpeg")) else "PNG"
            if scaled.save(dst_path, fmt):
                return True
    except Exception:
        pass

    try:
        shutil.copy2(src_path, dst_path)
        return True
    except Exception:
        return False


def _cleanup_legacy_fhd_backup(live_dir, fhd_backup_dir):
    if exists(fhd_backup_dir):
        if listdir(fhd_backup_dir):
            copy_directory_contents(fhd_backup_dir, live_dir)
        try:
            shutil.rmtree(fhd_backup_dir)
        except Exception:
            pass


def _scale_asset_file(src_path, dst_path, fname):
    fl = fname.lower()
    if fl in ("menu_bg.png", "menu_bg.jpg", "ch_bg.png", "ch_bg.jpg", "radio_wallpaper.png"):
        return scale_png_image(src_path, dst_path, target_width=2560, target_height=1440)
    if fl.endswith((".png", ".jpg", ".jpeg")):
        return scale_png_image(src_path, dst_path)
    try:
        makedirs(dirname(dst_path), exist_ok=True)
        shutil.copy2(src_path, dst_path)
        return True
    except Exception:
        return False


def _ensure_wqhd_folder(base_dir, folder_name):
    """Scales PNG/JPG files from <folder_name>/ into <folder_name>_wqhd/ without modifying <folder_name>/."""
    src_dir = join(base_dir, folder_name)
    _cleanup_legacy_fhd_backup(src_dir, join(base_dir, f"{folder_name}_fhd"))
    if not exists(src_dir):
        return False

    wqhd_dir = join(base_dir, f"{folder_name}_wqhd")
    makedirs(wqhd_dir, exist_ok=True)
    for root, _, files in walk(src_dir):
        rel = relpath(root, src_dir)
        dst_root = wqhd_dir if rel == "." else join(wqhd_dir, rel)
        makedirs(dst_root, exist_ok=True)
        for f in files:
            sf = join(root, f)
            df = join(dst_root, f)
            # Re-scale whenever the source timestamp differs from the cached copy, so files
            # copied with preserved (older) timestamps via FTP/WinSCP still refresh *_wqhd/.
            if not exists(df) or int(stat(sf).st_mtime) != int(stat(df).st_mtime):
                if _scale_asset_file(sf, df, f) and exists(df):
                    try:
                        st = stat(sf)
                        utime(df, (st.st_atime, st.st_mtime))
                    except Exception:
                        pass
    return True


def ensure_2k_keyboard_3d():
    base_dir = dirname(abspath(__file__))
    kbd_fhd = join(base_dir, "keyboard_3d")
    kbd_wqhd = join(base_dir, "keyboard_3d_wqhd")
    if not exists(kbd_fhd):
        return True
    makedirs(kbd_wqhd, exist_ok=True)
    for f in listdir(kbd_fhd):
        sf = join(kbd_fhd, f)
        df = join(kbd_wqhd, f)
        if not isdir(sf) and not exists(df):
            _scale_asset_file(sf, df, f)
    return True


def ensure_2k_plugin_icon():
    base_dir = dirname(abspath(__file__))
    src_icon = join(base_dir, "logo.png")
    dst_icon = join(base_dir, "logo_wqhd.png")
    if not exists(src_icon):
        return True
    if not exists(dst_icon):
        return _scale_asset_file(src_icon, dst_icon, "logo.png")
    return True


def apply_window_color_assets(skin_name="Aglare", color_dir="Default", resolution="FHD"):
    """Copies window shadow borders from main/windowcolor/w_<color_dir>/ into window/ or window_wqhd/."""
    base_dir = get_skin_dir(skin_name)
    is_wqhd = str(resolution).strip().upper() in ("2K", "WQHD")
    src_win = join(base_dir, "main", "windowcolor", f"w_{color_dir}")
    if not exists(src_win):
        src_win = join(base_dir, "main", "windowcolor", "w_Default")
    if not exists(src_win):
        return False

    dst_win = join(base_dir, "window")
    makedirs(dst_win, exist_ok=True)
    for fn in listdir(src_win):
        if fn.lower().endswith((".png", ".jpg", ".jpeg")):
            shutil.copy2(join(src_win, fn), join(dst_win, fn))

    if is_wqhd:
        dst_win_wqhd = join(base_dir, "window_wqhd")
        makedirs(dst_win_wqhd, exist_ok=True)
        for fn in listdir(src_win):
            if fn.lower().endswith((".png", ".jpg", ".jpeg")):
                _scale_asset_file(join(src_win, fn), join(dst_win_wqhd, fn), fn)
    return True


def apply_key_buttons(skin_name="Aglare", resolution="FHD"):
    """Copies centered key_*.png from main/keybuttons/ to buttons/ (+ buttons_wqhd/ and icons/bullet.png)."""
    base_dir = get_skin_dir(skin_name)
    is_wqhd = str(resolution).strip().upper() in ("2K", "WQHD")
    src_keys = join(base_dir, "main", "keybuttons")
    if not exists(src_keys):
        return False
    dst_live = join(base_dir, "buttons")
    makedirs(dst_live, exist_ok=True)
    dst_wqhd = join(base_dir, "buttons_wqhd") if is_wqhd else None
    if dst_wqhd:
        makedirs(dst_wqhd, exist_ok=True)
    dst_icons = join(base_dir, "icons")
    makedirs(dst_icons, exist_ok=True)
    dst_icons_wqhd = join(base_dir, "icons_wqhd") if is_wqhd else None
    if dst_icons_wqhd:
        makedirs(dst_icons_wqhd, exist_ok=True)
    for fn in listdir(src_keys):
        if fn.lower().endswith(".png"):
            sf = join(src_keys, fn)
            shutil.copy2(sf, join(dst_live, fn))
            if fn == "key_bullet.png":
                shutil.copy2(sf, join(dst_icons, "bullet.png"))
            if is_wqhd:
                _scale_asset_file(sf, join(dst_wqhd, fn), fn)
                if fn == "key_bullet.png":
                    shutil.copy2(join(dst_wqhd, fn), join(dst_icons_wqhd, "bullet.png"))
    return True


WQHD_ASSET_FOLDERS = (
    "buttons", "window", "egami", "obh", "icons",
    "mainmenu", "epg", "menu", "main", "genre_pic", "vavoo",
)


def ensure_2k_skin_assets(skin_name="Aglare"):
    """Creates only *_wqhd asset folders while leaving original FHD folders untouched."""
    base_dir = get_skin_dir(skin_name)
    for stale in ("buttons_wqhd", "windowcolor_wqhd"):
        sp = join(base_dir, "main", stale)
        if exists(sp):
            try:
                shutil.rmtree(sp)
            except Exception:
                pass

    ok = True
    for folder in WQHD_ASSET_FOLDERS:
        if exists(join(base_dir, folder)):
            ok = _ensure_wqhd_folder(base_dir, folder) and ok
    ok = ensure_2k_keyboard_3d() and ok
    ok = ensure_2k_plugin_icon() and ok
    return ok


def ensure_wqhd_skin_assets(skin_name="Aglare"):
    return ensure_2k_skin_assets(skin_name)


def ensure_fhd_skin_assets(skin_name="Aglare"):
    """Restores any legacy *_fhd backup folders and keeps original FHD folders clean."""
    base_dir = get_skin_dir(skin_name)
    for folder in WQHD_ASSET_FOLDERS:
        _cleanup_legacy_fhd_backup(join(base_dir, folder), join(base_dir, f"{folder}_fhd"))
    _cleanup_legacy_fhd_backup(join(base_dir, "main", "windowcolor"), join(base_dir, "main", "windowcolor_fhd"))
    return True


def ensure_wqhd_sample_files(force=False):
    """Legacy stub kept for backward compatibility; compiler.py compiles WQHD directly on demand."""
    return True


if __name__ == "__main__":
    if "--fhd" in sys.argv:
        ensure_fhd_skin_assets()
        print("[OK] FHD skin asset synchronization complete.")
    else:
        ensure_2k_skin_assets()
        print("[OK] 2K skin asset generation complete.")
