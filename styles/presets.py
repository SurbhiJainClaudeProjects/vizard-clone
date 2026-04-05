import os
from config import FONTS_DIR

PRESETS = {
    "bold_white": {
        "id": "bold_white",
        "label": "Bold Classic",
        "font_file": os.path.join(FONTS_DIR, "Montserrat-Bold.ttf"),
        "font_size": 72,
        "text_color": (255, 255, 255, 255),
        "highlight_color": (255, 220, 0, 255),
        "dim_color": (180, 180, 180, 200),
        "bg_color": (0, 0, 0, 160),
        "bg_padding": (20, 12),
        "bg_radius": 10,
        "stroke_width": 3,
        "stroke_color": (0, 0, 0, 255),
        "uppercase": True,
    },
    "tiktok": {
        "id": "tiktok",
        "label": "TikTok Style",
        "font_file": os.path.join(FONTS_DIR, "Anton-Regular.ttf"),
        "font_size": 80,
        "text_color": (255, 255, 255, 255),
        "highlight_color": (255, 80, 80, 255),
        "dim_color": (255, 255, 255, 180),
        "bg_color": (0, 0, 0, 0),
        "bg_padding": (0, 0),
        "bg_radius": 0,
        "stroke_width": 6,
        "stroke_color": (0, 0, 0, 255),
        "uppercase": True,
    },
    "minimal": {
        "id": "minimal",
        "label": "Minimal Clean",
        "font_file": os.path.join(FONTS_DIR, "Poppins-Regular.ttf"),
        "font_size": 58,
        "text_color": (240, 240, 240, 255),
        "highlight_color": (100, 200, 255, 255),
        "dim_color": (160, 160, 160, 180),
        "bg_color": (20, 20, 20, 140),
        "bg_padding": (16, 8),
        "bg_radius": 6,
        "stroke_width": 0,
        "stroke_color": (0, 0, 0, 0),
        "uppercase": False,
    },
    "cinematic": {
        "id": "cinematic",
        "label": "Cinematic",
        "font_file": os.path.join(FONTS_DIR, "BebasNeue-Regular.ttf"),
        "font_size": 90,
        "text_color": (255, 245, 200, 255),
        "highlight_color": (255, 160, 0, 255),
        "dim_color": (200, 190, 150, 160),
        "bg_color": (0, 0, 0, 120),
        "bg_padding": (24, 10),
        "bg_radius": 0,
        "stroke_width": 2,
        "stroke_color": (80, 60, 0, 255),
        "uppercase": True,
    },
}


def get_preset(style_id: str) -> dict:
    return PRESETS.get(style_id, PRESETS["bold_white"])


def list_presets():
    return [{"id": p["id"], "label": p["label"]} for p in PRESETS.values()]
