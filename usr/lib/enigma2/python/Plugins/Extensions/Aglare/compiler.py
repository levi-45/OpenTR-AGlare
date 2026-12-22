#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Aglare Skin Compiler - Standalone Zero-Enigma2-Dependency FHD/WQHD Engine
# Supports OpenATV/Egami/PurE2/OpenSPA/Hyperion/HDSatelit/Foxbob, OpenBH/OpenViX, and OpenPLi/SatLodge/TeamBlue/etc.

import argparse
import os
import re
import shutil
from xml.etree import ElementTree as ET

SKIN_NAME = "Aglare"
SKIN_DIR = "/usr/share/enigma2/Aglare"
PLUGIN_DIR = os.path.dirname(os.path.abspath(__file__))
SAMPLE_DIR = os.path.join(PLUGIN_DIR, "sample")
XTRAEVENT_EXTENSIONS_DIR = "/usr/lib/enigma2/python/Plugins/Extensions"
XTRAEVENT_PLUGIN_MARKERS = (
    "plugin.py",
    "plugin.pyc",
    "plugin.pyo",
    "xtra.py",
    "xtra.pyc",
    "xtra.pyo",
)
XTRAEVENT_CHANNELLIST_STYLES = frozenset((
    "channellist_backdrop_v",
    "channellist_backdrop_h",
    "channellist_1_poster_EX",
    "channellist_4_posters_EX",
    "channellist_6_posters_EX",
))


def _has_xtraevent_plugin(plugin_dir):
    if not os.path.isdir(plugin_dir):
        return False
    return any(
        os.path.isfile(os.path.join(plugin_dir, marker))
        for marker in XTRAEVENT_PLUGIN_MARKERS
    )


def is_xtraevent_installed(extensions_dir=XTRAEVENT_EXTENSIONS_DIR):
    """Return True if xtraevent / xtraEvent plugin directory contains active plugin code."""
    for name in ("xtraevent", "xtraEvent"):
        if _has_xtraevent_plugin(os.path.join(extensions_dir, name)):
            return True
    try:
        if os.path.isdir(extensions_dir):
            for entry in os.listdir(extensions_dir):
                if entry.lower() == "xtraevent" and _has_xtraevent_plugin(os.path.join(extensions_dir, entry)):
                    return True
    except Exception:
        pass
    return False

COLOR_DIR_MAPPING = {
    "color0": "Default",
    "color1": "Black",
    "color2": "Brown",
    "color3": "Green",
    "color4": "Magenta",
    "color5": "Blue",
    "color6": "Red",
    "color7": "Purple",
    "color8": "Green2",
    "color9": "Mix1",
    "color10": "tfrc",
    "colorcustom": "Default",
    "colorcustom2": "Default",
}

DEFAULT_SETTINGS = {
    "ImageProfile": "auto",
    "Resolution": "FHD",
    "colorSelector": "color0",
    "keyboardStyle": "android_3d",
    "FontStyle": "basic",
    "skinSelector": "base",
    "InfobarStyle": "infobar_base1",
    "InfobarECM": "infobar_ecm_off",
    "InfobarPosterx": "infobar_posters_posterx_off",
    "InfobarXtraevent": "infobar_posters_xtraevent_off",
    "InfobarDate": "infobar_no_date",
    "InfobarWeather": "infobar_no_weather",
    "SecondInfobarStyle": "secondinfobar_base1",
    "SecondInfobarWeather": "secondinfobar_OAweather",
    "SecondInfobarPosterx": "secondinfobar_posters_posterx_off",
    "SecondInfobarXtraevent": "secondinfobar_posters_xtraevent_off",
    "ChannSelector": "channellist_no_posters",
    "ChannSelectorPIG": "channellistpig_no_posters",
    "EventView": "eventview_no_posters",
    "VolumeBar": "volume1",
    "PluginBrowserStyle": "pluginbrowser_list",
    "Emc": "emcscreen_default",
    "ChannForegroundColor": "white",
    "ChannForegroundColorSelected": "white",
    "ChannServiceDescriptionColor": "white",
    "ChannServiceDescriptionColorSelected": "white",
    "ChannScrollbarForegroundColor": "mcolor5",
    "odem1": "#00080b11",
    "odem2": "#002d3d5b",
    "odem3": "#00222e47",
    "odem4": "#001a2336",
    "odem5": "#00171a1c",
    "odem6": "#0028343b",
    "odem7": "#003e4b53",
    "odem8": "#00283752",
    "odem9": "#004d5e7c",
    "odem10": "#001d283c",
    "odem11": "#441d283c",
    "odem12": "#10171a1c",
    "odem13": "#005a5a5a",
    "odem14": "#0023314c",
    "odem15": "#000c101b",
    "odem16": "#00ededed",
}

FAMILY_DEFAULT_DISTRO = {
    "openatv": "openatv",
    "openbh": "obh",
    "openvix": "openvix",
    "openpli": "openpli",
}

DISTRO_DISPLAY_NAMES = {
    "openatv": "OpenATV",
    "egami": "Egami",
    "pure2": "PurE2",
    "openspa": "OpenSPA",
    "pkt": "PKTeam Hyperion",
    "hdsatelit": "HDSatelit",
    "obh": "OpenBH",
    "openvix": "OpenViX",
    "openplifoxbob": "OpenPLi Foxbob",
    "openpli": "OpenPLi",
    "corvoboys": "CorvoBoys",
    "tnap": "TNAP",
    "opentr": "OpenTR",
    "teamblue": "TeamBlue",
    "nss": "NonSoloSat",
    "cobra": "CobraliberoSat",
    "satlodge": "SatLodge",
}


def get_image_display_name(distro_key, family=None):
    """Returns human-readable image name for a detected distro key or family."""
    if distro_key in DISTRO_DISPLAY_NAMES:
        return DISTRO_DISPLAY_NAMES[distro_key]
    if family == "openvix":
        return "OpenViX"
    if family == "openbh":
        return "OpenBH"
    if family == "openpli":
        return "OpenPLi"
    if family == "openatv":
        return "OpenATV"
    return str(distro_key or family or "OpenATV")


def _read_enigma_info_identity(path="/usr/lib/enigma.info"):
    """Reads OS identity keys from /usr/lib/enigma.info without unrelated hardware noise."""
    if not os.path.isfile(path):
        return ""
    identity_keys = (
        "distro=",
        "displaydistro=",
        "creator=",
        "maintainer=",
        "developername=",
        "imagetype=",
        "imageversion=",
        "imgversion=",
        "feedsurl=",
    )
    parts = []
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                low = line.strip().lower()
                if any(low.startswith(k) for k in identity_keys):
                    parts.append(low)
    except Exception:
        pass
    return "\n".join(parts)


def detect_image_and_distro():
    """
    Detects the running Enigma2 image family and exact distro logo key.
    Returns (family, distro_logo_key) where family is 'openatv', 'openbh', 'openvix', or 'openpli'.
    """
    text_parts = []
    for info_file in ("/etc/image-version", "/etc/issue", "/etc/os-release"):
        if os.path.isfile(info_file):
            try:
                with open(info_file, "r", encoding="utf-8", errors="ignore") as f:
                    text_parts.append(f.read().lower())
            except Exception:
                pass

    enigma_info_text = _read_enigma_info_identity()
    if enigma_info_text:
        text_parts.append(enigma_info_text)

    combined = "\n".join(text_parts)
    compact = re.sub(r"[\s_\-]+", "", combined)

    # OpenPLi Foxbob behaves like OpenATV while keeping its Foxbob branding/logo
    if (
        "foxbob" in compact
        or "foxboris" in compact
        or ("openpli" in compact and re.search(r"gcc\d+", compact))
    ):
        return "openatv", "openplifoxbob"

    if "openbh" in compact or "blackhole" in compact:
        return "openbh", "obh"
    if "openvix" in compact:
        return "openvix", "openvix"

    if "corvoboys" in compact:
        return "openpli", "corvoboys"
    if "tnap" in compact:
        return "openpli", "tnap"
    if "opentr" in compact:
        return "openatv", "opentr"
    if "areadeltasat" in compact:
        return "openpli", "openpli"
    if "teamblue" in compact:
        return "openpli", "teamblue"
    if "nonsolosat" in compact:
        return "openpli", "nss"
    if "cobralibero" in compact:
        return "openpli", "cobra"
    if "satlodge" in compact:
        return "openpli", "satlodge"
    if "openesi" in compact or "openvision" in compact or "openpli" in compact:
        return "openpli", "openpli"

    if "egami" in compact:
        return "openatv", "egami"
    if "pure2" in compact:
        return "openatv", "pure2"
    if "openspa" in compact:
        return "openatv", "openspa"
    if "hyperion" in compact or "pkteam" in compact:
        return "openatv", "pkt"
    if "hdsatelit" in compact:
        return "openatv", "hdsatelit"
    if "openatv" in compact:
        return "openatv", "openatv"

    if os.path.isdir("/usr/lib/enigma2/python/Hds") or os.path.isfile("/etc/hdsatelit-model"):
        return "openatv", "hdsatelit"
    if os.path.isdir("/usr/lib/enigma2/python/EGAMI"):
        return "openatv", "egami"
    if (
        os.path.exists("/usr/lib/enigma2/python/Components/Converter/BP_PKT.py")
        or os.path.exists("/usr/lib/enigma2/python/Components/Converter/BP_PKT.pyc")
        or os.path.isdir("/usr/lib/enigma2/python/Plugins/Extensions/PKT")
    ):
        return "openatv", "pkt"
    if (
        os.path.isdir("/usr/lib/enigma2/python/Plugins/Extensions/spaQbutton")
        or os.path.isdir("/usr/lib/enigma2/python/Plugins/Extensions/spzMenu")
    ):
        return "openatv", "openspa"
    if (
        os.path.isdir("/usr/lib/enigma2/python/Plugins/Extensions/pManager")
        or os.path.isdir("/usr/lib/enigma2/python/Plugins/Extensions/FNCinfo")
    ):
        return "openatv", "pure2"
    if os.path.isdir("/usr/lib/enigma2/python/Plugins/Extensions/SatLodgePanel"):
        return "openpli", "satlodge"
    if os.path.exists("/usr/lib/enigma2/python/Screens/BpSet.py"):
        return "openbh", "obh"
    if os.path.exists("/usr/lib/enigma2/python/Plugins/SystemPlugins/ViX"):
        return "openvix", "openvix"

    skin_py = "/usr/lib/enigma2/python/skin.py"
    if os.path.isfile(skin_py):
        try:
            with open(skin_py, "r", encoding="utf-8", errors="ignore") as f:
                skin_src = f.read()
            if "def scrollbarSliderForegroundColor" in skin_src and "def scrollbarForegroundColor" not in skin_src:
                return "openpli", "openpli"
        except Exception:
            pass

    try:
        import skin as _e2_skin
        attr_parser = getattr(_e2_skin, "AttributeParser", None)
        if attr_parser is not None and (
            hasattr(attr_parser, "scrollbarSliderForegroundColor")
            and not hasattr(attr_parser, "scrollbarForegroundColor")
        ):
            return "openpli", "openpli"
    except Exception:
        pass

    return "openatv", "openatv"


def detect_image():
    family, _ = detect_image_and_distro()
    return family


def load_enigma2_settings(settings_path="/etc/enigma2/settings"):
    """Reads saved config.plugins.Aglare.* settings from /etc/enigma2/settings."""
    cfg = dict(DEFAULT_SETTINGS)
    if not os.path.isfile(settings_path):
        return cfg
    prefix = "config.plugins.Aglare."
    try:
        with open(settings_path, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                line = line.strip()
                if not line.startswith(prefix) or "=" not in line:
                    continue
                key, val = line[len(prefix):].split("=", 1)
                key = key.strip()
                val = val.strip()
                if key in cfg and val:
                    cfg[key] = val
    except Exception:
        pass
    return cfg


class AglareCompiler:
    WQHD_ASSET_DIRS = (
        "buttons", "icons", "window", "egami", "obh",
        "mainmenu", "epg", "menu", "main", "genre_pic", "vavoo",
    )
    OPENPLI_STRIP_ATTRS = frozenset((
        "itemGradient",
        "itemGradientSelected",
        "scrollbarBackgroundColor",
        "scrollbarRadius",
    ))
    OPENBH_STRIP_ATTRS = frozenset((
        "scrollbarBackgroundColor",
        "scrollbarRadius",
    ))
    OPENPLI_SCROLLBAR_RENAME = {
        "scrollbarForegroundColor": "scrollbarSliderForegroundColor",
        "scrollbarBorderColor": "scrollbarSliderBorderColor",
        "scrollbarBorderWidth": "scrollbarSliderBorderWidth",
    }
    OPENPLI_STOCK_EVENTTIME = frozenset((
        "StartTime",
        "EndTime",
        "Remaining",
        "Duration",
        "Progress",
    ))
    OPENPLI_COLOR_ATTRS = (
        "backgroundColor",
        "foregroundColor",
        "backgroundColorSelected",
        "foregroundColorSelected",
    )

    @classmethod
    def resolve_target(cls, settings):
        val = (settings or {}).get("ImageProfile", "auto")
        detected_family, detected_distro = detect_image_and_distro()
        if val in ("egami", "pure2", "openspa", "pkt", "hdsatelit", "openplifoxbob", "opentr"):
            return "openatv", val
        if val in ("satlodge", "corvoboys", "tnap", "teamblue", "nss", "cobra"):
            return "openpli", val
        if val in ("openatv", "openbh", "openvix", "openpli"):
            distro = detected_distro if val == detected_family else FAMILY_DEFAULT_DISTRO[val]
            return val, distro
        return detected_family, detected_distro

    @staticmethod
    def _read_sample_fragment(sample_dir, profile_dirs, filename):
        if isinstance(profile_dirs, str):
            profile_dirs = (profile_dirs,)
        candidates = [os.path.join(sample_dir, d, filename) for d in profile_dirs]
        candidates.append(os.path.join(sample_dir, filename))
        for path in candidates:
            if os.path.isfile(path):
                with open(path, "r", encoding="utf-8", errors="ignore") as f:
                    return f.read()
        return ""

    @staticmethod
    def _apply_openbh_eventtime(xml_text):
        return xml_text.replace(
            '<convert type="EventTime">StartTime</convert>',
            '<convert type="EventTime">Times</convert>',
        )

    @staticmethod
    def _normalize_hex_color(value, fallback):
        value = (value or "").strip()
        if len(value) == 9 and value.startswith("#"):
            return value
        return fallback

    @classmethod
    def _apply_custom_head_colors(cls, content, cfg):
        """Applies odem1..16 custom colors into head-color0.xml content."""
        color_map = {
            "wpuc": cls._normalize_hex_color(cfg.get("odem1"), "#00080b11"),
            "wpmc": cls._normalize_hex_color(cfg.get("odem2"), "#002d3d5b"),
            "wplc": cls._normalize_hex_color(cfg.get("odem3"), "#00222e47"),
            "buttonsc": cls._normalize_hex_color(cfg.get("odem4"), "#001a2336"),
            "mcolor2": cls._normalize_hex_color(cfg.get("odem5"), "#00171a1c"),
            "mcolor3": cls._normalize_hex_color(cfg.get("odem6"), "#0028343b"),
            "mcolor4": cls._normalize_hex_color(cfg.get("odem7"), "#003e4b53"),
            "mcolor5": cls._normalize_hex_color(cfg.get("odem8"), "#00283752"),
            "mcolor6": cls._normalize_hex_color(cfg.get("odem9"), "#004d5e7c"),
            "igsd": cls._normalize_hex_color(cfg.get("odem10"), "#001d283c"),
            "igsdt": cls._normalize_hex_color(cfg.get("odem11"), "#441d283c"),
            "mcolor7": cls._normalize_hex_color(cfg.get("odem12"), "#10171a1c"),
            "progbg": cls._normalize_hex_color(cfg.get("odem13"), "#005a5a5a"),
            "sidec1": cls._normalize_hex_color(cfg.get("odem14"), "#0023314c"),
            "sidec2": cls._normalize_hex_color(cfg.get("odem15"), "#000c101b"),
            "chselfg": cls._normalize_hex_color(cfg.get("odem16"), "#00ededed"),
        }
        # Keep translucent aliases synced to mcolor2..mcolor5
        for idx, alias in ((5, "mcolor2t"), (6, "mcolor3t"), (7, "mcolor4t"), (8, "mcolor5t")):
            cval = color_map[f"mcolor{idx - 3}"]
            if len(cval) == 9:
                alpha_pfx = "#30" if idx == 5 else "#40"
                color_map[alias] = alpha_pfx + cval[3:]
        color_map["mcolor5tsel"] = color_map["mcolor5"]

        for color_name, color_value in color_map.items():
            pattern = r'(<color\s+name="%s"\s+value=")[^"]*("\s*/>)' % re.escape(color_name)
            content = re.sub(pattern, r"\1%s\2" % color_value, content)
        return content

    @staticmethod
    def _modify_channel_colors(content, cfg):
        fg_color = cfg.get("ChannForegroundColor", "white")
        fg_selected_color = cfg.get("ChannForegroundColorSelected", "white")
        desc_color = cfg.get("ChannServiceDescriptionColor", "white")
        desc_selected_color = cfg.get("ChannServiceDescriptionColorSelected", "white")
        scrollbar_fg_color = cfg.get("ChannScrollbarForegroundColor", "mcolor5")

        start_marker = "channelselectionmodification:start"
        end_marker = "channelselectionmodification:end"
        single_marker = "channelselectionmodification/"

        pattern_start_end = re.compile(
            rf"(<!--\s*{re.escape(start_marker)}\s*-->)(.*?)(<!--\s*{re.escape(end_marker)}\s*-->)",
            re.DOTALL | re.IGNORECASE,
        )
        pattern_single = re.compile(
            rf"(<!--\s*{re.escape(single_marker)}\s*-->)(.*?)(<!--\s*{re.escape(single_marker)}\s*-->)",
            re.DOTALL | re.IGNORECASE,
        )

        def patch_widget_attributes(w_tag):
            w_tag = re.sub(r'\s+scrollbarForegroundColor="[^"]*"', "", w_tag)
            w_tag = re.sub(r'\s+scrollbarSliderForegroundColor="[^"]*"', "", w_tag)
            w_tag = re.sub(r'\s+foregroundColor="[^"]*"', "", w_tag)
            w_tag = re.sub(r'\s+foregroundColorSelected="[^"]*"', "", w_tag)
            w_tag = re.sub(r'\s+colorServiceDescription="[^"]*"', "", w_tag)
            w_tag = re.sub(r'\s+colorServiceDescriptionSelected="[^"]*"', "", w_tag)

            new_attrs = (
                f' scrollbarForegroundColor="{scrollbar_fg_color}"'
                f' foregroundColor="{fg_color}"'
                f' foregroundColorSelected="{fg_selected_color}"'
                f' colorServiceDescription="{desc_color}"'
                f' colorServiceDescriptionSelected="{desc_selected_color}"'
            )
            if w_tag.endswith("/>"):
                return w_tag[:-2] + new_attrs + " />"
            return w_tag[:-1] + new_attrs + ">"

        def apply_replacements_to_block(match):
            block = re.sub(r"<widget[^>]+>", lambda m: patch_widget_attributes(m.group(0)), match.group(2))
            return match.group(1) + block + match.group(3)

        has_markers = False
        if pattern_start_end.search(content):
            content = pattern_start_end.sub(apply_replacements_to_block, content)
            has_markers = True
        if pattern_single.search(content):
            content = pattern_single.sub(apply_replacements_to_block, content)
            has_markers = True
        if not has_markers:
            content = re.sub(
                r'<widget[^>]+name="list"[^>]*>',
                lambda m: patch_widget_attributes(m.group(0)),
                content,
            )
        return content

    @staticmethod
    def _modify_skin_templates_colors(content, cfg):
        fg_color = cfg.get("ChannForegroundColor", "white")
        fg_selected_color = cfg.get("ChannForegroundColorSelected", "white")
        desc_color = cfg.get("ChannServiceDescriptionColor", "white")
        desc_selected_color = cfg.get("ChannServiceDescriptionColorSelected", "white")

        template_pattern = re.compile(
            r'(<template\b(?=[^>]*component="serviceList")(?=[^>]*screens="[^"]*ChannelSelectionDefault[^"]*")(?=[^>]*name="(?:Default|2 Lines)")[^>]*>)(.*?)(</template>)',
            re.DOTALL,
        )

        def patch_attr(block, tag_name, must_have, attr_name, new_value):
            pattern = re.compile(
                r'(<%s\b(?=[^>]*%s)[^>]*\b%s=")[^"]*(")' % (tag_name, must_have, attr_name),
                re.DOTALL,
            )
            return re.sub(pattern, r"\1%s\2" % new_value, block)

        def patch_template_body(body):
            for mode_name in ("services", "other", "bouquets"):
                body = patch_attr(body, "mode", 'name="%s"' % mode_name, "foregroundColorSelected", fg_selected_color)
                body = patch_attr(body, "mode", 'name="%s"' % mode_name, "foregroundColor", fg_color)
            body = patch_attr(body, "text", 'index="Title1"', "foregroundColorSelected", desc_selected_color)
            body = patch_attr(body, "text", 'index="Title1"', "foregroundColor", desc_color)
            return body

        if re.search(template_pattern, content):
            return re.sub(
                template_pattern,
                lambda m: m.group(1) + patch_template_body(m.group(2)) + m.group(3),
                content,
            )
        return content

    @classmethod
    def _flatten_gradient_color(cls, val_str):
        if "," not in val_str:
            return val_str
        parts = [
            p.strip()
            for p in val_str.split(",")
            if p.strip() and p.strip().lower() not in ("vertical", "horizontal")
        ]
        if not parts:
            return val_str
        if len(parts) >= 2 and parts[0] == "mcolor3" and parts[1] == "mcolor4":
            return "mcolor4"
        return parts[0]

    @classmethod
    def _apply_openpli_compat(cls, master_root):
        """Transforms OpenATV-specific XML constructs into OpenPLi-safe flat syntax."""
        for elem in master_root.iter():
            if elem.tag == "widget":
                children = list(elem)
                rotators = [
                    c for c in children
                    if c.tag == "convert" and c.get("type") == "ConverterRotator"
                ]
                if rotators:
                    convs = [c for c in children if c.tag == "convert"]
                    kept_first = False
                    for conv in convs:
                        if conv.get("type") == "ConverterRotator" or kept_first:
                            if conv in elem:
                                elem.remove(conv)
                        else:
                            kept_first = True
                    children = list(elem)
                evt_convs = [
                    c for c in children
                    if c.tag == "convert" and c.get("type") == "EventTime"
                ]
                for conv in evt_convs:
                    val = (conv.text or "").strip()
                    if val and val not in cls.OPENPLI_STOCK_EVENTTIME:
                        conv.set("type", "AglareEventTime")
                        if val in ("Times", "NextTimes", "ThirdTimes"):
                            for clk in children:
                                if clk.tag == "convert" and clk.get("type") == "ClockToText":
                                    clk_fmt = (clk.text or "").strip()
                                    if clk_fmt and clk_fmt not in ("Default", "Format:%H:%M"):
                                        conv.text = f"{val},{clk_fmt}"
                                    if clk in elem:
                                        elem.remove(clk)
            if elem.tag == "panel" and elem.get("name") == "menulist":
                elem.set("name", "menulistpli")

            if "foregroundGradient" in elem.attrib:
                elem.attrib.pop("foregroundGradient")
                if "foregroundColor" not in elem.attrib:
                    elem.set("foregroundColor", "mcolor5")

            if "backgroundGradient" in elem.attrib:
                grad_val = elem.attrib.pop("backgroundGradient")
                if "backgroundColor" not in elem.attrib:
                    parts = [
                        p.strip()
                        for p in grad_val.split(",")
                        if p.strip() and p.strip().lower() not in ("vertical", "horizontal")
                    ]
                    if parts:
                        elem.set("backgroundColor", parts[0])

            for old_attr, new_attr in cls.OPENPLI_SCROLLBAR_RENAME.items():
                if old_attr in elem.attrib:
                    val = elem.attrib.pop(old_attr)
                    if old_attr == "scrollbarForegroundColor" or new_attr not in elem.attrib:
                        elem.set(new_attr, val)

            for attr in list(elem.attrib.keys()):
                if attr in cls.OPENPLI_STRIP_ATTRS:
                    del elem.attrib[attr]

            for cattr in cls.OPENPLI_COLOR_ATTRS:
                if cattr in elem.attrib:
                    elem.set(cattr, cls._flatten_gradient_color(elem.get(cattr)))

    @classmethod
    def _apply_hdsatelit_compat(cls, master_root):
        """
        Adapts Aglare XML for HDSatelit's Enigma2 renderer:
        - Converts eLabel/widget box borders from borderColor/borderWidth to
          widgetBorderColor/widgetBorderWidth (preserving Progress/PositionGauge/sub).
        - Normalizes OpenATV cornerRadius edge names (topLeft,topRight -> top, etc.).
        - Flattens multi-stop backgroundColor/foregroundColor gradients to solid colors.
        """
        edge_map = {
            "topleft,topright": "top",
            "topright,topleft": "top",
            "bottomleft,bottomright": "bottom",
            "bottomright,bottomleft": "bottom",
            "topleft,bottomleft": "left",
            "bottomleft,topleft": "left",
            "topright,bottomright": "right",
            "bottomright,topright": "right",
        }
        for elem in master_root.iter():
            tag = elem.tag
            render = elem.get("render", "")
            is_progress_or_sub = tag == "sub" or render in ("Progress", "PositionGauge")

            if tag in ("eLabel", "widget") and not is_progress_or_sub:
                if "borderColor" in elem.attrib:
                    val = elem.attrib.pop("borderColor")
                    if "widgetBorderColor" not in elem.attrib:
                        elem.set("widgetBorderColor", val)
                if "borderWidth" in elem.attrib:
                    val = elem.attrib.pop("borderWidth")
                    if "widgetBorderWidth" not in elem.attrib:
                        elem.set("widgetBorderWidth", val)

            cr = elem.get("cornerRadius")
            if cr and ";" in cr:
                rad, edges = cr.split(";", 1)
                norm_edges = edge_map.get(edges.strip().lower())
                if norm_edges:
                    elem.set("cornerRadius", f"{rad.strip()};{norm_edges}")

            if "foregroundGradient" in elem.attrib:
                elem.attrib.pop("foregroundGradient")
                if "foregroundColor" not in elem.attrib:
                    elem.set("foregroundColor", "mcolor5")

            if "backgroundGradient" in elem.attrib:
                grad_val = elem.attrib.pop("backgroundGradient")
                if "backgroundColor" not in elem.attrib:
                    flat_bg = cls._flatten_gradient_color(grad_val)
                    if flat_bg:
                        elem.set("backgroundColor", flat_bg)

            for cattr in cls.OPENPLI_COLOR_ATTRS:
                val = elem.get(cattr)
                if val and "," in val:
                    elem.set(cattr, cls._flatten_gradient_color(val))

    FOXBOB_MOVIELIST_ATTRS = {
        "itemHeights": "100,75,50",
        "fontSizesOriginal": "34,26,24",
        "fontSizesCompact": "34,26",
        "fontSizesMinimal": "32,28",
        "pbarShift": "17",
        "pbarHeight": "20",
        "pbarLargeWidth": "72",
        "spaceRight": "3",
        "columnsOriginal": "270,300",
        "columnsCompactDescription": "240,220,240",
        "compactColumn": "300",
        "treeDescription": "250",
        "partIconeShiftMinimal": "10",
        "partIconeShiftCompact": "4",
        "partIconeShiftOriginal": "5",
        "iconsWidth": "33",
        "spaceIconeText": "6",
        "trashShift": "4",
        "dirShift": "3",
    }

    @classmethod
    def _apply_foxbob_compat(cls, root):
        """Work around broken stock ServiceTime converter and MovieList sizing on OpenPLi Foxbob."""
        for elem in root.iter("convert"):
            if elem.get("type") in ("ServiceTime", "MetrixHDServiceTime"):
                elem.set("type", "AglareServiceTime")
        for scr in root.findall("screen"):
            if scr.get("name") in ("MovieSelection", "MovieSelectionSlim"):
                for w in scr.findall("widget"):
                    if w.get("name") == "list":
                        for k, v in cls.FOXBOB_MOVIELIST_ATTRS.items():
                            w.set(k, v)

    @classmethod
    def _apply_openatv_menuimage(cls, master_root):
        """Replaces static icomoon menu badge on menu_* screens with dynamic OpenATV menuimage."""
        for screen in master_root.iter("screen"):
            sname = screen.get("name", "")
            if not (sname == "Menu" or sname.startswith("menu_")):
                continue
            if any(w.get("name") == "menuimage" for w in screen.iter("widget")):
                continue
            replaced = False
            for elem in list(screen):
                if (
                    elem.tag == "eLabel"
                    and "icomoon" in elem.get("font", "")
                    and elem.get("position") == "1660,826"
                ):
                    idx = list(screen).index(elem)
                    screen.remove(elem)
                    w = ET.Element("widget", {
                        "name": "menuimage",
                        "position": "1670,798",
                        "size": "160,160",
                        "alphatest": "blend",
                        "transparent": "1",
                        "zPosition": "99",
                        "scale": "1",
                    })
                    screen.insert(idx, w)
                    replaced = True
                    break
            if not replaced:
                ET.SubElement(screen, "widget", {
                    "name": "menuimage",
                    "position": "0,0",
                    "size": "1,1",
                    "alphatest": "blend",
                    "transparent": "1",
                    "zPosition": "-99",
                })

    @classmethod
    def _apply_menuicon_renderer(cls, master_root):
        """Replaces static icomoon menu badge on menu_* screens with AglareMenuIcon for OBH/ViX/PLi."""
        for screen in master_root.iter("screen"):
            sname = screen.get("name", "")
            if not (sname == "Menu" or sname.startswith("menu_")):
                continue
            if any(w.get("render") == "AglareMenuIcon" for w in screen.iter("widget")):
                continue
            for elem in list(screen):
                if (
                    elem.tag == "eLabel"
                    and "icomoon" in elem.get("font", "")
                    and elem.get("position") == "1660,826"
                ):
                    idx = list(screen).index(elem)
                    screen.remove(elem)
                    w = ET.Element("widget", {
                        "source": "menu",
                        "render": "AglareMenuIcon",
                        "position": "1670,798",
                        "size": "160,160",
                        "iconFolder": "mainmenu",
                        "defaultIcon": "missing.png",
                        "alphatest": "blend",
                        "transparent": "1",
                        "zPosition": "99",
                    })
                    screen.insert(idx, w)
                    break

    @classmethod
    def _apply_openbh_compat(cls, master_root):
        """Transforms OpenATV XML for OpenBH/OpenViX: preserves gradients, fixes scrollbars."""
        for elem in master_root.iter():
            if elem.tag == "panel" and elem.get("name") == "menulist":
                elem.set("name", "menulistpli")

            if "foregroundGradient" in elem.attrib:
                grad_val = elem.attrib.pop("foregroundGradient")
                if "foregroundColor" not in elem.attrib:
                    elem.set("foregroundColor", grad_val)

            for old_attr, new_attr in cls.OPENPLI_SCROLLBAR_RENAME.items():
                if old_attr in elem.attrib:
                    val = elem.attrib.pop(old_attr)
                    if old_attr == "scrollbarForegroundColor" or new_attr not in elem.attrib:
                        elem.set(new_attr, val)

            for attr in list(elem.attrib.keys()):
                if attr in cls.OPENBH_STRIP_ATTRS:
                    del elem.attrib[attr]

        # Ensure all ChannelSelection* screens use standardized OpenBH/OpenViX scrollbar attributes
        for screen in master_root.iter("screen"):
            sname = screen.get("name", "")
            if "ChannelSelection" not in sname:
                continue
            for elem in screen.iter("widget"):
                if elem.get("name") != "list":
                    continue
                for legacy_attr in (
                    "scrollbarForegroundColor",
                    "scrollbarBorderColor",
                    "scrollbarBorderWidth",
                    "scrollbarBackgroundColor",
                    "scrollbarRadius",
                ):
                    elem.attrib.pop(legacy_attr, None)
                elem.set("scrollbarMode", "showOnDemand")
                fg = elem.get("scrollbarSliderForegroundColor", "")
                if not fg or fg == "mcolor5tsel":
                    elem.set("scrollbarSliderForegroundColor", "mcolor5")
                elem.set("scrollbarSliderBorderColor", "mcolor2")
                elem.set("scrollbarWidth", "13")
                elem.set("scrollbarSliderBorderWidth", "1")

    @classmethod
    def _merge_overrides(cls, master_root, override_file):
        if not os.path.isfile(override_file):
            return
        with open(override_file, "r", encoding="utf-8", errors="ignore") as f:
            ov_root = ET.fromstring(f.read())

        master_params = master_root.find("parameters")
        for ov_params in ov_root.findall("parameters"):
            if master_params is None:
                master_root.append(ov_params)
                master_params = ov_params
                continue
            existing_params = {
                p.get("name"): i
                for i, p in enumerate(list(master_params))
                if p.tag == "parameter" and p.get("name")
            }
            for param in list(ov_params):
                pname = param.get("name")
                if pname and pname in existing_params:
                    master_params[existing_params[pname]] = param
                else:
                    master_params.append(param)

        existing_screens = {
            el.get("name"): i
            for i, el in enumerate(list(master_root))
            if el.tag == "screen" and el.get("name")
        }
        for child in list(ov_root):
            if child.tag == "parameters":
                continue
            if child.tag == "screen" and child.get("name") in existing_screens:
                master_root[existing_screens[child.get("name")]] = child
            else:
                master_root.append(child)

    @classmethod
    def _scale_tmpl_num(cls, val_str, factor):
        try:
            return str(int(round(float(val_str) * factor)))
        except ValueError:
            return val_str

    @classmethod
    def _scale_tmpl_tuple(cls, val_str, factor):
        parts = val_str.split(",")
        out = []
        for p in parts:
            s = p.strip()
            if re.match(r"^-?\d+$", s):
                out.append(str(int(round(int(s) * factor))))
            elif re.match(r"^e[+-]\d+$", s):
                sign = s[1]
                val = int(s[2:])
                out.append(f"e{sign}{int(round(val * factor))}")
            else:
                out.append(s)
        return ",".join(out)

    @classmethod
    def _scale_tmpl_fonts(cls, val_str, factor):
        scaled = []
        for item in val_str.split(","):
            s = item.strip()
            if ";" in s:
                fam, sz = s.split(";", 1)
                scaled.append(f"{fam.strip()};{cls._scale_tmpl_num(sz.strip(), factor)}")
            else:
                scaled.append(s)
        return ",".join(scaled)

    @classmethod
    def _scale_skin_templates_wqhd(cls, xml_text, factor=4.0 / 3.0):
        root = ET.fromstring(xml_text)
        for elem in root.iter():
            for attr in list(elem.attrib.keys()):
                val = elem.get(attr)
                if attr in ("position", "size", "offset", "margin", "padding"):
                    elem.set(attr, cls._scale_tmpl_tuple(val, factor))
                elif attr in ("itemHeight", "itemWidth", "spacing", "borderWidth"):
                    elem.set(attr, cls._scale_tmpl_num(val, factor))
                elif attr == "cornerRadius":
                    if ";" in val:
                        rad, edges = val.split(";", 1)
                        elem.set(attr, f"{cls._scale_tmpl_num(rad.strip(), factor)};{edges}")
                    else:
                        elem.set(attr, cls._scale_tmpl_num(val.strip(), factor))
                elif attr == "fonts":
                    elem.set(attr, cls._scale_tmpl_fonts(val, factor))
        try:
            ET.indent(root, space="    ", level=0)
        except AttributeError:
            pass
        return '<?xml version="1.0" encoding="utf-8"?>\n' + ET.tostring(root, encoding="unicode")

    @classmethod
    def _rewrite_wqhd_token(cls, token):
        for folder in cls.WQHD_ASSET_DIRS:
            token = token.replace(f"Aglare/{folder}/", f"Aglare/{folder}_wqhd/")
            if token.startswith(f"{folder}/"):
                token = f"{folder}_wqhd/" + token[len(folder) + 1:]
        return token

    @staticmethod
    def _normalize_templated_multi_content(root):
        for elem in root.iter("convert"):
            if elem.get("type") == "TemplatedMultiContent" and elem.text:
                elem.text = elem.text.strip()

    @classmethod
    def _rewrite_wqhd_paths(cls, xml_text):
        if not xml_text:
            return xml_text
        root = ET.fromstring(xml_text)
        cls._normalize_templated_multi_content(root)
        for elem in root.iter():
            for attr in ("pixmap", "pixmaps", "backgroundPixmap", "selectionPixmap", "pointer", "picServiceEventProgressbar"):
                val = elem.get(attr)
                if not val:
                    continue
                if attr == "pointer" and ":" in val:
                    path_part, coords = val.split(":", 1)
                    elem.set(attr, f"{cls._rewrite_wqhd_token(path_part)}:{coords}")
                else:
                    parts = [cls._rewrite_wqhd_token(p.strip()) if p.strip() else p for p in val.split(",")]
                    elem.set(attr, ",".join(parts))
            if elem.tag == "pixmap" and "filename" in elem.attrib:
                elem.set("filename", cls._rewrite_wqhd_token(elem.get("filename")))
        return '<?xml version="1.0" encoding="utf-8"?>\n' + ET.tostring(root, encoding="unicode")

    @classmethod
    def _cleanup_unused_distro_folders(cls, target_skin_dir, target_image, distro_key):
        to_remove = []
        if distro_key != "egami":
            to_remove.extend(["egami", "egami_wqhd"])
        if target_image != "openbh":
            to_remove.extend(["obh", "obh_wqhd"])
        if distro_key != "corvoboys":
            to_remove.extend(["sf", "sf_wqhd", "radio", "radio_wqhd", "vavoo", "vavoo_wqhd"])
        if distro_key != "pkt":
            to_remove.extend([os.path.join("icons", "PKT"), os.path.join("icons_wqhd", "PKT")])

        removed = []
        for rel in to_remove:
            folder_path = os.path.join(target_skin_dir, rel)
            if os.path.isdir(folder_path):
                try:
                    shutil.rmtree(folder_path)
                    removed.append(rel)
                except Exception as e:
                    print(f"[Aglare] Warning removing unused folder '{rel}': {e}")
        if removed:
            print(f"[Aglare] Removed unused image folder(s): {', '.join(removed)}")

    @classmethod
    def _copy_selected_assets(cls, cfg, target_skin_dir, target_image, distro_key, res_mode, cleanup_logos=False):
        try:
            from .resolution_converter import (
                ensure_2k_skin_assets,
                ensure_fhd_skin_assets,
                apply_window_color_assets,
                apply_key_buttons,
            )
            from .keyboard_generator import apply_keyboard_style
        except ImportError:
            from resolution_converter import (
                ensure_2k_skin_assets,
                ensure_fhd_skin_assets,
                apply_window_color_assets,
                apply_key_buttons,
            )
            from keyboard_generator import apply_keyboard_style

        color_value = cfg.get("colorSelector", "color0")
        color_dir = COLOR_DIR_MAPPING.get(color_value, "Default")

        # Apply window border color BEFORE WQHD folder sync so window_wqhd gets exact active theme
        apply_window_color_assets(target_skin_dir, color_dir, res_mode)

        if cleanup_logos:
            cls._cleanup_unused_distro_folders(target_skin_dir, target_image, distro_key)

        if res_mode == "WQHD":
            ensure_2k_skin_assets(target_skin_dir)
        else:
            ensure_fhd_skin_assets(target_skin_dir)

        apply_key_buttons(target_skin_dir, res_mode)

        try:
            apply_keyboard_style(
                cfg.get("keyboardStyle", "android_3d"),
                skin_name=target_skin_dir,
                resolution=res_mode,
            )
        except Exception as e:
            print(f"[Aglare] Warning applying keyboard style: {e}")

        # Copy distro imagelogo.png and top_logo.png from image_logo/ without clobbering on re-compile after cleanup
        for logo_file in ("imagelogo.png", "top_logo.png"):
            dst_logo_path = os.path.join(target_skin_dir, logo_file)
            candidates = [
                os.path.join(target_skin_dir, "image_logo", distro_key, logo_file),
                os.path.join(target_skin_dir, "image_logo", target_image, logo_file),
                os.path.join(target_skin_dir, "image_logo", "openatv", logo_file),
            ]
            copied = False
            for src in candidates:
                if os.path.isfile(src):
                    shutil.copy2(src, dst_logo_path)
                    copied = True
                    break
            if not copied and logo_file == "top_logo.png" and not os.path.isfile(dst_logo_path):
                fallback_top = os.path.join(target_skin_dir, "main", "top_logo.png")
                if os.path.isfile(fallback_top):
                    shutil.copy2(fallback_top, dst_logo_path)

        if distro_key == "corvoboys":
            cb_picon = os.path.join(target_skin_dir, "sf", "little_logo.png")
            if os.path.isfile(cb_picon):
                shutil.copy2(cb_picon, os.path.join(target_skin_dir, "picon_default.png"))

        if cleanup_logos:
            image_logo_dir = os.path.join(target_skin_dir, "image_logo")
            dst_logo = os.path.join(target_skin_dir, "imagelogo.png")
            dst_top = os.path.join(target_skin_dir, "top_logo.png")
            if os.path.isdir(image_logo_dir) and os.path.isfile(dst_logo) and os.path.isfile(dst_top):
                try:
                    shutil.rmtree(image_logo_dir)
                    print("[Aglare] Removed unused image_logo directory to save flash space.")
                except Exception as e:
                    print(f"[Aglare] Warning removing image_logo directory: {e}")

    @classmethod
    def build_skin(cls, settings=None, skin_dir=None, sample_dir=None, copy_assets=True, cleanup_logos=False, xtraevent_installed=None):
        """Compiles modular Aglare templates + image overrides into <skin_dir>/skin.xml & skin_templates.xml."""
        try:
            from .resolution_converter import convert_xml_to_wqhd
        except ImportError:
            from resolution_converter import convert_xml_to_wqhd

        cfg = dict(DEFAULT_SETTINGS)
        if settings:
            cfg.update({k: v for k, v in settings.items() if v is not None and v != ""})

        xtra_ok = is_xtraevent_installed() if xtraevent_installed is None else bool(xtraevent_installed)
        if not xtra_ok:
            cfg["InfobarXtraevent"] = "infobar_posters_xtraevent_off"
            cfg["SecondInfobarXtraevent"] = "secondinfobar_posters_xtraevent_off"
            if cfg.get("ChannSelector") in XTRAEVENT_CHANNELLIST_STYLES:
                cfg["ChannSelector"] = "channellist_no_posters"

        second_px = cfg.get("SecondInfobarPosterx", "secondinfobar_posters_posterx_off")
        second_xe = cfg.get("SecondInfobarXtraevent", "secondinfobar_posters_xtraevent_off")
        if second_px == "secondinfobar_posters_posterx_on_all1":
            secondinfobar_desc_file = "secondinfobar-secondinfobar_desc_off.xml"
        elif second_px == "secondinfobar_posters_posterx_on" or second_xe == "secondinfobar_posters_xtraevent_on":
            secondinfobar_desc_file = "secondinfobar-secondinfobar_desc_poster.xml"
        else:
            secondinfobar_desc_file = "secondinfobar-secondinfobar_desc_on.xml"

        target_skin_dir = os.path.abspath(skin_dir or SKIN_DIR)
        src_sample_dir = os.path.abspath(sample_dir or SAMPLE_DIR)

        target_image, distro_key = cls.resolve_target(cfg)
        if target_image == "openatv":
            fragment_dirs = ("egami", "openatv") if distro_key == "egami" else ("openatv",)
        elif target_image == "openbh":
            fragment_dirs = ("openbh", "openpli")
        elif target_image == "openvix":
            fragment_dirs = ("openvix", "openbh", "openpli")
        else:
            fragment_dirs = ("openpli",)
        res_mode = "WQHD" if str(cfg.get("Resolution", "FHD")).strip().upper() in ("2K", "WQHD") else "FHD"

        color_sel = cfg.get("colorSelector", "color0")
        head_file = "head-color0.xml" if color_sel in ("colorcustom", "colorcustom2") else f"head-{color_sel}.xml"
        infobar_posterx_file = (
            "infobar-infobar_posters_posterx_on_all2_base4.xml"
            if cfg.get("InfobarStyle") == "infobar_base4"
            and cfg.get("InfobarPosterx") == "infobar_posters_posterx_on_all2"
            else f"infobar-{cfg['InfobarPosterx']}.xml"
        )

        module_files = [
            head_file,
            f"font-{cfg['FontStyle']}.xml",
            f"keyboard-{cfg['keyboardStyle']}.xml",
            f"infobar-{cfg['InfobarStyle']}.xml",
            f"infobar-{cfg['InfobarECM']}.xml",
            infobar_posterx_file,
            f"infobar-{cfg['InfobarXtraevent']}.xml",
            f"infobar-{cfg['InfobarDate']}.xml",
            f"infobar-{cfg['InfobarWeather']}.xml",
            f"secondinfobar-{cfg['SecondInfobarStyle']}.xml",
            f"secondinfobar-{cfg['SecondInfobarWeather']}.xml",
            f"secondinfobar-{cfg['SecondInfobarPosterx']}.xml",
            f"secondinfobar-{cfg['SecondInfobarXtraevent']}.xml",
            secondinfobar_desc_file,
            f"channellist-{cfg['ChannSelector']}.xml",
            f"channellistpig-{cfg['ChannSelectorPIG']}.xml",
            f"eventview-{cfg['EventView']}.xml",
            f"vol-{cfg['VolumeBar']}.xml",
            f"emc-{cfg['Emc']}.xml",
        ]

        assembled_parts = []
        for idx, fn in enumerate(module_files):
            frag = cls._read_sample_fragment(src_sample_dir, fragment_dirs, fn)
            if not frag and fn.startswith("head-"):
                frag = cls._read_sample_fragment(src_sample_dir, fragment_dirs, "head-color0.xml")
            if frag:
                if idx == 0 and color_sel in ("colorcustom", "colorcustom2"):
                    frag = cls._apply_custom_head_colors(frag, cfg)
                if fn.startswith(("channellist-", "channellistpig-")):
                    frag = cls._modify_channel_colors(frag, cfg)
                assembled_parts.append(frag)

        assembled_xml = "\n".join(assembled_parts) + "\n</skin>\n"
        if target_image in ("openbh", "openvix"):
            assembled_xml = cls._apply_openbh_eventtime(assembled_xml)

        master_root = ET.fromstring(assembled_xml)

        base_common_path = os.path.join(src_sample_dir, "base_common.xml")
        if os.path.isfile(base_common_path):
            with open(base_common_path, "r", encoding="utf-8", errors="ignore") as f:
                common_root = ET.fromstring(f.read())
            for child in list(common_root):
                master_root.append(child)

        if target_image in ("openbh", "openvix"):
            cls._merge_overrides(master_root, os.path.join(src_sample_dir, "openbh", "overrides.xml"))
            if target_image == "openvix":
                cls._merge_overrides(master_root, os.path.join(src_sample_dir, "openvix", "overrides.xml"))
        else:
            cls._merge_overrides(master_root, os.path.join(src_sample_dir, target_image, "overrides.xml"))
        if distro_key in ("egami", "pure2", "openspa", "pkt", "hdsatelit", "openplifoxbob"):
            cls._merge_overrides(master_root, os.path.join(src_sample_dir, distro_key, "overrides.xml"))
        if target_image in ("openbh", "openvix") and cfg.get("PluginBrowserStyle") == "pluginbrowser_2col":
            cls._merge_overrides(master_root, os.path.join(src_sample_dir, "pluginbrowser-pluginbrowser_2col.xml"))

        if target_image == "openatv":
            cls._apply_openatv_menuimage(master_root)
            if distro_key == "hdsatelit":
                cls._apply_hdsatelit_compat(master_root)
            elif distro_key == "openplifoxbob":
                cls._apply_foxbob_compat(master_root)
        elif target_image == "openpli":
            cls._apply_menuicon_renderer(master_root)
            cls._apply_openpli_compat(master_root)
        elif target_image in ("openbh", "openvix"):
            cls._apply_menuicon_renderer(master_root)
            cls._apply_openbh_compat(master_root)

        tpl_xml = cls._read_sample_fragment(src_sample_dir, fragment_dirs, "skin_templates.xml")
        if target_image in ("openbh", "openvix") and tpl_xml:
            tpl_xml = cls._apply_openbh_eventtime(tpl_xml)

        cls._normalize_templated_multi_content(master_root)
        if tpl_xml:
            tpl_root = ET.fromstring(tpl_xml)
            if target_image == "openpli":
                cls._apply_openpli_compat(tpl_root)
            elif target_image in ("openbh", "openvix"):
                cls._apply_openbh_compat(tpl_root)
            elif distro_key == "hdsatelit":
                cls._apply_hdsatelit_compat(tpl_root)
            elif distro_key == "openplifoxbob":
                cls._apply_foxbob_compat(tpl_root)
            cls._normalize_templated_multi_content(tpl_root)
            tpl_xml = '<?xml version="1.0" encoding="utf-8"?>\n' + ET.tostring(tpl_root, encoding="unicode")

        try:
            ET.indent(master_root, space="  ", level=0)
        except AttributeError:
            pass

        skin_xml_str = '<?xml version="1.0" encoding="utf-8"?>\n' + ET.tostring(master_root, encoding="unicode")
        if target_image in ("openbh", "openvix"):
            skin_xml_str = cls._apply_openbh_eventtime(skin_xml_str)

        if res_mode == "WQHD":
            skin_xml_str = cls._rewrite_wqhd_paths(convert_xml_to_wqhd(skin_xml_str))
            if tpl_xml:
                tpl_xml = cls._rewrite_wqhd_paths(convert_xml_to_wqhd(tpl_xml))

        os.makedirs(target_skin_dir, exist_ok=True)
        with open(os.path.join(target_skin_dir, "skin.xml"), "w", encoding="utf-8", newline="\n") as f:
            f.write(skin_xml_str)

        if tpl_xml:
            with open(os.path.join(target_skin_dir, "skin_templates.xml"), "w", encoding="utf-8", newline="\n") as f:
                f.write(tpl_xml)

        skin_tmpl_dst = os.path.join(target_skin_dir, "skinTemplates.xml")
        if target_image == "openatv":
            skin_tmpl_xml = cls._read_sample_fragment(src_sample_dir, ("openatv",), "skinTemplates.xml")
            if skin_tmpl_xml:
                skin_tmpl_xml = cls._modify_skin_templates_colors(skin_tmpl_xml, cfg)
                if res_mode == "WQHD":
                    skin_tmpl_xml = cls._scale_skin_templates_wqhd(skin_tmpl_xml)
                with open(skin_tmpl_dst, "w", encoding="utf-8", newline="\n") as f:
                    f.write(skin_tmpl_xml)
        elif os.path.isfile(skin_tmpl_dst):
            try:
                os.remove(skin_tmpl_dst)
            except OSError:
                pass

        if copy_assets and os.path.isdir(target_skin_dir):
            try:
                cls._copy_selected_assets(cfg, target_skin_dir, target_image, distro_key, res_mode, cleanup_logos=cleanup_logos)
            except Exception as e:
                print(f"[Aglare] Warning copying assets: {e}")

        display_name = get_image_display_name(distro_key, target_image)
        return True, display_name, res_mode


def main():
    parser = argparse.ArgumentParser(description="Compile unified Aglare skin.xml for the detected Enigma2 image.")
    parser.add_argument("--skin-dir", default=SKIN_DIR, help="Target Aglare skin directory")
    parser.add_argument("--target", choices=("auto", "openatv", "egami", "pure2", "openspa", "pkt", "hdsatelit", "openplifoxbob", "openbh", "openvix", "openpli", "satlodge", "corvoboys", "tnap", "opentr", "teamblue", "nss", "cobra"), default=None, help="Override image profile")
    parser.add_argument("--res", choices=("FHD", "WQHD"), default=None, help="Override resolution")
    parser.add_argument("--settings", default="/etc/enigma2/settings", help="Path to Enigma2 settings file")
    parser.add_argument("--no-assets", action="store_true", help="Skip asset copying/scaling")
    parser.add_argument("--cleanup-logos", "--cleanup-unused", dest="cleanup_logos", action="store_true", help="Remove unused distro folders and image_logo directory after copying detected assets")
    args = parser.parse_args()

    cfg = load_enigma2_settings(args.settings)
    if args.target:
        cfg["ImageProfile"] = args.target
    if args.res:
        cfg["Resolution"] = args.res

    ok, target_image, res_mode = AglareCompiler.build_skin(
        settings=cfg,
        skin_dir=args.skin_dir,
        copy_assets=not args.no_assets,
        cleanup_logos=args.cleanup_logos,
    )
    if ok:
        print(f"[Aglare] Compiled skin.xml for {target_image} ({res_mode}) at {os.path.join(args.skin_dir, 'skin.xml')}")


if __name__ == "__main__":
    main()
