"""Настройки игрока: значения по умолчанию, разрешения, чтение и запись."""
import json

PATH = "user_settings.json"

DEFAULTS = {
    "volume": 7,          # 0..10
    "fullscreen": True,
    "width": 1280,        # размер окна, когда не на весь экран
    "height": 720,
    "vsync": True,
    "snow": 2,            # индекс в SNOW_LEVELS
    "show_fps": False,
    "cutscene_seen": False,  # пролог показывается при первой игре
}

SNOW_LEVELS = [("выключен", 0), ("слабый", 120), ("обычный", 260), ("метель", 500)]

RESOLUTIONS = [
    (800, 600), (1024, 600), (1024, 768), (1152, 864), (1280, 720), (1280, 800),
    (1280, 960), (1280, 1024), (1360, 768), (1366, 768), (1440, 900), (1600, 900),
    (1600, 1200), (1680, 1050), (1920, 1080), (1920, 1200), (2048, 1152),
    (2256, 1504), (2560, 1080), (2560, 1440), (2560, 1600), (2880, 1800),
    (3000, 2000), (3200, 1800), (3440, 1440), (3840, 1600), (3840, 2160),
    (5120, 1440), (5120, 2160), (5120, 2880),
]


def load(path=PATH):
    """Читает настройки. Битый файл или чужие значения заменяются на стандартные."""
    result = dict(DEFAULTS)
    try:
        with open(path, encoding="utf-8") as f:
            saved = json.load(f)
        for key, default in DEFAULTS.items():
            if type(saved.get(key)) is type(default):
                result[key] = saved[key]
    except (OSError, ValueError, AttributeError):
        pass
    result["volume"] = min(10, max(0, result["volume"]))
    result["snow"] = min(len(SNOW_LEVELS) - 1, max(0, result["snow"]))
    if (result["width"], result["height"]) not in RESOLUTIONS:
        result["width"], result["height"] = DEFAULTS["width"], DEFAULTS["height"]
    return result


def save(values, path=PATH):
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(values, f, indent=2)
    except OSError as e:
        print(f"Не удалось сохранить настройки: {e}")


def resolutions_for(screen_width, screen_height):
    """Размеры окна, которые помещаются на этот монитор (включая родной)."""
    fitting = {r for r in RESOLUTIONS if r[0] <= screen_width and r[1] <= screen_height}
    fitting.add((screen_width, screen_height))
    return sorted(fitting)
