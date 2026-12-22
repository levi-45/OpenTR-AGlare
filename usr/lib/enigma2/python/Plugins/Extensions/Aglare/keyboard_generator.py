#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
##############################################################################
Keyboard Graphics Generator for Aglare Skin
Generates distinct keycap styles (Android 3D, Modern Dark Glass, Classic)
on demand into the skin's buttons/ directory.

CRITICAL FEATURE:
Selection keycaps (vkey_sel_l.png, vkey_sel_m.png, vkey_sel_r.png) are rendered
as hollow 3D glowing frames with 100% transparent centers (alpha = 0).
This guarantees the highlighted letter beneath is 100% visible, crisp, and
never masked by solid or semi-transparent fills.
##############################################################################
"""

import os

KEYBOARD_PALETTES = {
    "android_3d": {
        "bg_face_top": (38, 47, 60),
        "bg_face_bot": (28, 35, 45),
        "bg_shadow": (16, 21, 28),
        "bg_border": (48, 60, 76),
        "bg_sheen": (58, 72, 90),
        "sel_border": (255, 152, 0, 255),
        "sel_sheen": (255, 224, 130, 255),
        "sel_shadow": (230, 81, 0, 255),
        "sel_glow": (255, 152, 0, 75),
        "red": {
            "top": (198, 40, 40), "bot": (183, 28, 28), "shadow": (127, 0, 0),
            "border": (229, 57, 53), "sheen": (239, 83, 80)
        },
        "green": {
            "top": (46, 125, 50), "bot": (27, 94, 32), "shadow": (14, 54, 18),
            "border": (67, 160, 71), "sheen": (102, 187, 106)
        },
        "yellow": {
            "top": (245, 127, 23), "bot": (224, 110, 15), "shadow": (163, 76, 0),
            "border": (251, 140, 0), "sheen": (255, 213, 79)
        },
        "blue": {
            "top": (21, 101, 192), "bot": (13, 71, 161), "shadow": (6, 42, 100),
            "border": (30, 136, 229), "sheen": (66, 165, 245)
        },
    },
    "modern_dark": {
        "bg_face_top": (18, 26, 36),
        "bg_face_bot": (12, 18, 26),
        "bg_shadow": (6, 10, 15),
        "bg_border": (26, 61, 84),
        "bg_sheen": (38, 82, 110),
        "sel_border": (0, 229, 255, 255),
        "sel_sheen": (224, 247, 250, 255),
        "sel_shadow": (0, 131, 143, 255),
        "sel_glow": (0, 229, 255, 85),
        "red": {
            "top": (56, 12, 20), "bot": (35, 8, 13), "shadow": (15, 3, 5),
            "border": (255, 23, 68), "sheen": (255, 82, 82)
        },
        "green": {
            "top": (9, 51, 24), "bot": (6, 34, 16), "shadow": (2, 16, 7),
            "border": (0, 230, 118), "sheen": (105, 240, 174)
        },
        "yellow": {
            "top": (54, 37, 6), "bot": (36, 24, 4), "shadow": (18, 12, 2),
            "border": (255, 214, 0), "sheen": (255, 229, 127)
        },
        "blue": {
            "top": (10, 36, 71), "bot": (6, 24, 48), "shadow": (2, 11, 24),
            "border": (0, 229, 255), "sheen": (128, 216, 255)
        },
    },
    "classic": {
        "bg_face_top": (42, 47, 54),
        "bg_face_bot": (32, 36, 42),
        "bg_shadow": (20, 23, 28),
        "bg_border": (60, 68, 78),
        "bg_sheen": (70, 78, 90),
        "sel_border": (251, 192, 45, 255),
        "sel_sheen": (255, 238, 88, 255),
        "sel_shadow": (245, 127, 23, 255),
        "sel_glow": (251, 192, 45, 60),
        "red": {
            "top": (175, 25, 25), "bot": (145, 18, 18), "shadow": (90, 10, 10),
            "border": (211, 47, 47), "sheen": (229, 115, 115)
        },
        "green": {
            "top": (32, 130, 35), "bot": (24, 105, 27), "shadow": (14, 65, 16),
            "border": (56, 142, 60), "sheen": (129, 199, 132)
        },
        "yellow": {
            "top": (195, 145, 10), "bot": (165, 120, 6), "shadow": (105, 75, 3),
            "border": (245, 166, 35), "sheen": (255, 213, 79)
        },
        "blue": {
            "top": (28, 95, 175), "bot": (20, 72, 140), "shadow": (10, 42, 85),
            "border": (25, 118, 210), "sheen": (100, 181, 246)
        },
    }
}


def render_keycap_image(w, h, palette, is_sel=False, scale=3):
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return None

    sw, sh = w * scale, h * scale
    rad = int(round(8 * (w / 68.0) * scale))
    m = int(round(2 * (w / 68.0) * scale))
    bw = int(round(3 * (w / 68.0) * scale))

    img = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    if is_sel:
        border_col = palette["sel_border"]
        sheen_col = palette["sel_sheen"]
        shadow_col = palette["sel_shadow"]
        glow_col = palette["sel_glow"]

        draw.rounded_rectangle(
            [m - scale, m - scale, sw - m + scale, sh - m + scale],
            radius=rad + scale,
            outline=glow_col,
            width=scale,
        )
        draw.rounded_rectangle(
            [m, m, sw - m, sh - m],
            radius=rad,
            outline=border_col,
            width=bw,
        )
        draw.rounded_rectangle(
            [m + bw, m, sw - m - bw, m + bw],
            radius=max(1, rad // 2),
            fill=sheen_col,
        )
        draw.rounded_rectangle(
            [m + bw, sh - m - bw, sw - m - bw, sh - m],
            radius=max(1, rad // 2),
            fill=shadow_col,
        )
        draw.rectangle(
            [m + bw, m + bw, sw - m - bw, sh - m - bw],
            fill=(0, 0, 0, 0),
        )
    else:
        top_col = palette["top"] if "top" in palette else palette["bg_face_top"]
        bot_col = palette["bot"] if "bot" in palette else palette["bg_face_bot"]
        shadow_col = palette["shadow"] if "shadow" in palette else palette["bg_shadow"]
        border_col = palette["border"] if "border" in palette else palette["bg_border"]
        sheen_col = palette["sheen"] if "sheen" in palette else palette["bg_sheen"]

        lip_h = max(2, int(round(3 * (w / 68.0) * scale)))
        draw.rounded_rectangle(
            [m, m + lip_h, sw - m, sh - m], radius=rad, fill=shadow_col
        )

        face_img = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
        fdraw = ImageDraw.Draw(face_img)
        fy1, fy2 = m, sh - m - lip_h
        fh = max(1, fy2 - fy1)
        for y in range(fy1, fy2 + 1):
            ratio = (y - fy1) / float(fh)
            r = int(top_col[0] * (1 - ratio) + bot_col[0] * ratio)
            g = int(top_col[1] * (1 - ratio) + bot_col[1] * ratio)
            b = int(top_col[2] * (1 - ratio) + bot_col[2] * ratio)
            fdraw.line([(m, y), (sw - m, y)], fill=(r, g, b, 255))

        mask = Image.new("L", (sw, sh), 0)
        ImageDraw.Draw(mask).rounded_rectangle(
            [m, m, sw - m, fy2], radius=rad, fill=255
        )
        img.paste(face_img, (0, 0), mask)

        draw.rounded_rectangle(
            [m + scale, m + scale, sw - m - scale, m + scale * 2],
            radius=max(1, rad // 2),
            fill=sheen_col,
        )
        draw.rounded_rectangle(
            [m, m, sw - m, fy2], radius=rad, outline=border_col, width=max(1, scale)
        )

    resample = getattr(getattr(Image, "Resampling", Image), "LANCZOS", Image.BICUBIC)
    resized = img.resize((w, h), resample)

    if is_sel:
        pix = resized.load()
        bw_px = int(round(3 * (w / 68.0)))
        m_px = int(round(2 * (w / 68.0)))
        for py in range(h):
            for px in range(w):
                if (m_px + bw_px <= px < w - m_px - bw_px) and (m_px + bw_px <= py < h - m_px - bw_px):
                    pix[px, py] = (0, 0, 0, 0)
                else:
                    r, g, b, a = pix[px, py]
                    if a < 128:
                        pix[px, py] = (0, 0, 0, 0)
                    else:
                        pix[px, py] = (r, g, b, 255)

    return resized


def slice_keycap_into_three(img, is_wqhd=False):
    w, h = img.size
    mid_w = 3 if is_wqhd else 2
    left_w = (w - mid_w) // 2
    left = img.crop((0, 0, left_w, h))
    mid = img.crop((left_w, 0, left_w + mid_w, h))
    right = img.crop((left_w + mid_w, 0, w, h))
    return left, mid, right


def generate_keyboard_style_buttons(style="android_3d", target_dir=None, resolution="FHD"):
    if not target_dir or not os.path.exists(target_dir):
        return False

    palette = KEYBOARD_PALETTES.get(style, KEYBOARD_PALETTES["android_3d"])
    is_wqhd = str(resolution).strip().upper() in ("2K", "WQHD")
    factor = 4.0 / 3.0 if is_wqhd else 1.0

    w = int(round(68 * factor))
    h = int(round(68 * factor))

    items_to_render = [
        ("vkey_bg", palette, False),
        ("vkey_sel", palette, True),
        ("vkey_red", palette["red"], False),
        ("vkey_green", palette["green"], False),
        ("vkey_yellow", palette["yellow"], False),
        ("vkey_blue", palette["blue"], False),
    ]

    for prefix, pal, is_sel in items_to_render:
        key_img = render_keycap_image(w, h, pal, is_sel=is_sel)
        if key_img is None:
            return False

        left, mid, right = slice_keycap_into_three(key_img, is_wqhd=is_wqhd)
        left.save(os.path.join(target_dir, f"{prefix}_l.png"), "PNG")
        mid.save(os.path.join(target_dir, f"{prefix}_m.png"), "PNG")
        right.save(os.path.join(target_dir, f"{prefix}_r.png"), "PNG")

    print(f"[Aglare] Generated {style} keyboard buttons ({resolution}) in {target_dir}")
    return True


def apply_keyboard_style(style="android_3d", skin_name="Aglare", resolution="FHD"):
    is_wqhd = str(resolution).strip().upper() in ("2K", "WQHD")
    btn_folder = "buttons_wqhd" if is_wqhd else "buttons"

    if skin_name and os.path.isabs(str(skin_name)) and os.path.exists(skin_name):
        target = os.path.join(skin_name, btn_folder)
        os.makedirs(target, exist_ok=True)
        return generate_keyboard_style_buttons(style, target_dir=target, resolution=resolution)

    candidate_dirs = [
        f"/usr/share/enigma2/{skin_name}/{btn_folder}",
        f"/usr/share/enigma2/Aglare/{btn_folder}",
    ]
    curr = os.path.dirname(os.path.abspath(__file__))
    for _ in range(7):
        cand_base = os.path.join(curr, "share", "enigma2", skin_name)
        if os.path.exists(cand_base):
            candidate_dirs.append(os.path.join(cand_base, btn_folder))
            break
        cand_default = os.path.join(curr, "share", "enigma2", "Aglare")
        if os.path.exists(cand_default):
            candidate_dirs.append(os.path.join(cand_default, btn_folder))
            break
        curr = os.path.dirname(curr)

    success = False
    for bdir in set(candidate_dirs):
        parent_dir = os.path.dirname(bdir)
        if os.path.exists(parent_dir):
            os.makedirs(bdir, exist_ok=True)
            if generate_keyboard_style_buttons(style, target_dir=bdir, resolution=resolution):
                success = True

    return success


if __name__ == "__main__":
    import sys
    style = sys.argv[1] if len(sys.argv) > 1 else "android_3d"
    res = sys.argv[2] if len(sys.argv) > 2 else "FHD"
    ok = apply_keyboard_style(style=style, skin_name="Aglare", resolution=res)
    print(f"Applied keyboard style '{style}' ({res}): {ok}")
