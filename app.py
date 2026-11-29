# SYREX SIMULATE v4 - two wired PC gamepads -> two virtual Xbox 360 (XInput) controllers (for FC27 etc.)
import sys, os, re, json, math, time, glob, threading, webbrowser, copy, base64, tempfile, traceback

os.environ["SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS"] = "1"
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"

from PySide6.QtCore import (QByteArray, Qt, QObject, Signal, QTimer, QPointF, QRectF, QRect, QPoint, QSize,
                            QPropertyAnimation, QEasingCurve, QEvent)
from PySide6.QtGui import (QPainter, QColor, QPolygonF, QLinearGradient, QConicalGradient, QRadialGradient,
                           QPen, QIcon, QPainterPath, QFont, QFontMetrics, QBrush, QPixmap, QFontDatabase,
                           QImage)
from PySide6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel,
                               QPushButton, QComboBox, QCheckBox, QSlider, QFrame, QMenu,
                               QColorDialog, QScrollArea, QSizePolicy)

from pad_image import PAD_PNG_B64, EDGE_PTS, TINT_PTS

# The combo-box arrow, as a tiny embedded PNG: Qt's built-in arrow is drawn by the
# native style, and in RTL it came with a frame around its button. A drawn arrow has
# no such side effect and looks the same in both languages.
ARROW_PNG_B64 = ("iVBORw0KGgoAAAANSUhEUgAAACwAAAAcCAYAAAAa/l2sAAAAnklEQVR42u2WsQ6AIAxEy32ns7tf4u7sf+rkIFGo4ShN7E2E0Pal9AgioVAoVFK6Ftu+Hp5B52lJIiLINzzD3oC9QudMqB3wBPsI7AX6jaEKNsKMpYahJdgaVgVsCa2pA2ay3rCqGe49018bgd4F2LlgVYiVA9YFW2Nh3aXW26HNo8aMjFGClYFYZqUBl6CYLwsV+AnO8z97+Kcp9EudRek0nYNNjTQAAAAASUVORK5CYII=")
from fonts_data import FONT_DATA
from logo_data import LOGO_PNG_B64
from app_icon_data import APP_ICON_PNG_B64
try:                       # Persian UI fonts (Vazirmatn). Missing module = previous behaviour.
    from fonts_fa_data import FA_FONT_DATA
except Exception:
    FA_FONT_DATA = {}

APP_NAME = "SYREX SIMULATE"
TELEGRAM_URL = "https://t.me/SiLYEV"


def app_dir():
    return os.path.dirname(sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__))


def res_path(rel):
    return os.path.join(getattr(sys, "_MEIPASS", app_dir()), rel)


# filled in below, once _writable_dir() has been defined (see DATA_DIR)
CFG_PATH = ""
OLD_CFG_PATH = ""
LOG_PATH = ""


def _writable_dir():
    """Where the config and the log really may be written.

    Normally that is the folder of the exe. When the exe sits on a CD/ISO, a mounted
    image, a read-only share or inside Program Files, writing there fails - and the
    settings would silently never be saved. In that case the app's own folder under
    APPDATA is used instead, so a portable copy still works.
    """
    d = app_dir()
    try:
        probe = os.path.join(d, ".syrex_write_test")
        with open(probe, "w", encoding="utf-8") as f:
            f.write("1")
        os.remove(probe)
        return d
    except Exception:
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
        alt = os.path.join(base, "SYREX SIMULATE")
        try:
            os.makedirs(alt, exist_ok=True)
        except Exception:
            return tempfile.gettempdir()
        return alt


DATA_DIR = _writable_dir()
CFG_PATH = os.path.join(DATA_DIR, "syrex_simulate_config.json")
OLD_CFG_PATH = os.path.join(DATA_DIR, "syrex_pad_config.json")
LOG_PATH = os.path.join(DATA_DIR, "syrex_log.txt")


def log(msg):
    """Diagnostics: errors go to syrex_log.txt in the writable data folder."""
    try:
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S  ") + str(msg) + "\n")
    except Exception:
        pass

# ------------------------------------------------------------------ language
LANG = "en"
# Responsive UI factor: 1.0 at the 1240px design width, smaller when the window is
# narrower (the window's minimum is 980px -> 0.80), slightly larger on big screens.
UI_SCALE = 1.0


def set_ui_scale(s):
    global UI_SCALE
    UI_SCALE = max(0.6, min(1.4, float(s)))
DIG = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


_NUM_TOKEN = re.compile(r"[0-9][0-9.,:/%#+\-]*|[%#][0-9]+")


def _fa_num(s):
    """Latin digits, and an isolated LTR run around every number.

    The Persian UI font (Vazirmatn) draws ۰۱۲۳ as tiny glyphs, so numbers stay in Latin
    digits (drawn by the Latin fallback face). Wrapping each number in LRM marks keeps
    it in one left-to-right piece inside the right-to-left sentence - without them a
    number like "8%" drifts to the other side of the line and the spaces around it
    collapse ("بازیکن1 و2" instead of "بازیکن 1 و 2").
    """
    s = str(s)
    if LANG != "fa":
        return s
    s = re.sub("[" + _FA + "]", lambda m: _EN[_FA.index(m.group(0))], s)
    return _NUM_TOKEN.sub(lambda m: "\u200e" + m.group(0) + "\u200e", s)


def dig(s):
    """A number on screen: Latin digits, isolated so it cannot break the RTL line."""
    return _fa_num(s)


STR = {
    "en": {
        "app_name": "SYREX SIMULATE",
        "idle": "IDLE - emulation is off",
        "pads": "VIRTUAL XBOX PADS:",
        "driver": "ViGEmBus driver not found - open Settings > Install driver",
        "pygame": "pygame is missing - reinstall the app",
        "error": "Error (see syrex_log.txt)",
        "start": "START EMULATION", "stop": "STOP EMULATION", "refresh": "REFRESH PADS",
        "swap": "SWAP PLAYER 1 / 2", "driver_btn": "INSTALL DRIVER",
        "player": "PLAYER {}", "empty": "not in use", "enabled": "Enabled",
        "deadzone": "Deadzone",
        "bindall": "BIND ALL", "stopw": "STOP", "skip": "SKIP", "reset": "RESET",
        "nopad": "(no gamepad found)",
        "same": "Players {a} and {b} are using the same gamepad - give one of them another pad",
        "rawno": "No gamepad on this slot - plug it in",
        "hint_default": "Click a button on the controller, then press the matching button on your pad",
        "tips": "1. Connect the controller(s) to the PC first.\n"
                "2. Pick how many controllers you play with (1 to 4).\n"
                "3. Press IDENTIFY next to a player and press a button on his pad.\n"
                "4. Press the START EMULATION button, then check the controllers "
                "inside the emulator before entering the game.",
        "notset": "not set", "btn": "Button {}", "axis": "Axis {}",
        "p_lx": "Push the LEFT stick straight left or right",
        "p_ly": "Push the LEFT stick straight up or down",
        "p_rx": "Push the RIGHT stick straight left or right",
        "p_ry": "Push the RIGHT stick straight up or down",
        "p_l3": "Press the LEFT stick down (click)", "p_r3": "Press the RIGHT stick down (click)",
        "p_btn": "Press the pad button for:  {}",
        "m_x": "Bind X axis  (left / right)", "m_y": "Bind Y axis  (up / down)",
        "m_c": "Bind stick click  ({}3)",
        "left": "Left", "right": "Right",
        "stick_info": "{} stick:  X = {}   Y = {}   click = {}",
        "set_title": "SETTINGS",
        "sec_appearance": "APPEARANCE", "mode": "Mode", "mode_dark": "DARK", "mode_light": "LIGHT",
        "preset": "Theme preset", "custom": "Custom",
        "theme_tip": "Theme: {}", "theme_custom": "Custom colors (edit them in Settings)",
        "c_bg": "Background", "c_panel": "Panels", "c_accent": "Buttons, borders & title",
        "c_text": "Text", "c_glow": "Button press highlight",
        "pad_color": "Controller color", "pc_custom": "CUSTOM",
        "sec_edge": "CONTROLLER EDGE LIGHT", "on": "On", "edge_style": "Style", "edge_color": "Light color",
        "speed": "Speed", "thickness": "Thickness",
        "es_comet": "Comet", "es_twin": "Twin comets", "es_chase": "Chase",
        "es_breathe": "Breathing", "es_rainbow": "Rainbow",
        "sec_bar": "ARGB LIGHT BAR", "effect": "Effect", "brightness": "Brightness", "position": "Position",
        "be_rainbow": "Rainbow wave", "be_cycle": "Color cycle", "be_breathe": "Breathing",
        "be_chase": "Chase", "be_static": "Static", "pos_top": "Top", "pos_bottom": "Bottom",
        "bar_color": "Bar color",
        "sec_lang": "LANGUAGE", "sec_players": "PLAYERS", "sec_display": "DISPLAY",
        "players_mode": "Controllers", "controllers": "CONTROLLERS",
        "show_labels": "Show button symbols on the controller",
        "show_slashes": "Show background decoration",
        "show_monitor": "Show live input monitor",
        "sec_tips": "TUTORIAL",
        "tg_title": "Contact me on Telegram", "tg_sub": "@SiLYEV",
        "detect": "IDENTIFY", "detect_wait": "PRESS A BUTTON",
        "hint_pads": "Controllers numbered wrong? Press IDENTIFY next to a player, then press "
                     "any button on the pad that player should use. Do it for each player - "
                     "the choice is saved and survives a restart.",
        "detect_hint": "Press a button on YOUR pad ...",
        "detect_ok": "Player {} is now bound to this pad",
        "detect_none": "No pad found - plug it in first",
        "detect_moved": "This pad was taken by the other player - press IDENTIFY on YOUR pad",
        "credit": "This app was built by someone who lives and breathes computers "
                  "(hardware / software / gaming). If you would like to support the "
                  "project or get in touch with me, just message me on Telegram.",
    },
    "fa": {
        "app_name": "سایرکس سیمولیتور",
        "idle": "غیرفعال - شبیه‌سازی خاموش است",
        "pads": "دسته‌های مجازی ایکس‌باکس:",
        "driver": "درایور ViGEmBus پیدا نشد - از تنظیمات نصب درایور را بزن",
        "pygame": "pygame پیدا نشد - برنامه را دوباره نصب کن",
        "error": "خطا (فایل syrex_log.txt را ببین)",
        "start": "شروع شبیه‌سازی", "stop": "توقف شبیه‌سازی", "refresh": "بروزرسانی دسته‌ها",
        "swap": "جابه‌جایی بازیکن‌ها", "driver_btn": "نصب درایور",
        "player": "بازیکن {}", "empty": "غیرفعال", "enabled": "فعال",
        "deadzone": "ناحیه مرده",
        "bindall": "تنظیم همه", "stopw": "توقف", "skip": "رد کردن", "reset": "بازنشانی",
        "nopad": "(دسته‌ای پیدا نشد)",
        "same": "بازیکن {a} و {b} از یک دسته استفاده می‌کنند - برای یکی‌شان دسته‌ی دیگری انتخاب کن",
        "rawno": "دسته‌ای روی این بازیکن نیست - وصلش کن",
        "hint_default": "روی یکی از دکمه‌های دسته کلیک کن، بعد دکمه‌ی متناظرش را روی دسته‌ی واقعی بزن",
        "tips": "1. ابتدا دسته / دسته‌ها را به سیستم متصل کنید.\n"
                "2. تعداد دسته‌ها را انتخاب کنید (1 تا 4).\n"
                "3. کنار هر بازیکن دکمه‌ی «شناسایی» را بزنید و روی دسته‌ی خودش یک دکمه بزنید.\n"
                "4. دکمه‌ی شروع شبیه‌سازی را بزنید و قبل از ورود به بازی، دسته‌ها را داخل "
                "شبیه‌ساز چک کنید.",
        "notset": "تنظیم نشده", "btn": "دکمه {}", "axis": "محور {}",
        "p_lx": "آنالوگ چپ را مستقیم به چپ یا راست بکش",
        "p_ly": "آنالوگ چپ را مستقیم به بالا یا پایین بکش",
        "p_rx": "آنالوگ راست را مستقیم به چپ یا راست بکش",
        "p_ry": "آنالوگ راست را مستقیم به بالا یا پایین بکش",
        "p_l3": "آنالوگ چپ را فشار بده (کلیک)", "p_r3": "آنالوگ راست را فشار بده (کلیک)",
        "p_btn": "دکمه‌ی دسته را بزن برای:  {}",
        "m_x": "تنظیم محور X  (چپ / راست)", "m_y": "تنظیم محور Y  (بالا / پایین)",
        "m_c": "تنظیم کلیک آنالوگ  ({}3)",
        "left": "چپ", "right": "راست",
        "stick_info": "آنالوگ {}:  X = {}   Y = {}   کلیک = {}",
        "set_title": "تنظیمات",
        "sec_appearance": "ظاهر", "mode": "حالت", "mode_dark": "تیره", "mode_light": "روشن",
        "preset": "پیش‌تنظیم تم", "custom": "سفارشی",
        "theme_tip": "تم: {}", "theme_custom": "رنگ‌های سفارشی (ویرایش از تنظیمات)",
        "c_bg": "پس‌زمینه", "c_panel": "پنل‌ها", "c_accent": "دکمه‌ها، حاشیه‌ها و عنوان",
        "c_text": "متن", "c_glow": "روشن‌شدن دکمه‌ها هنگام فشار",
        "pad_color": "رنگ دسته", "pc_custom": "سفارشی",
        "sec_edge": "نور لبه‌ی دسته", "on": "روشن", "edge_style": "استایل", "edge_color": "رنگ نور",
        "speed": "سرعت", "thickness": "ضخامت",
        "es_comet": "دنباله‌دار", "es_twin": "دو دنباله", "es_chase": "تعقیب",
        "es_breathe": "تنفسی", "es_rainbow": "رنگین‌کمان",
        "sec_bar": "لایت‌بار ARGB", "effect": "افکت", "brightness": "روشنایی", "position": "موقعیت",
        "be_rainbow": "موج رنگین‌کمان", "be_cycle": "چرخش رنگ", "be_breathe": "تنفسی",
        "be_chase": "تعقیب", "be_static": "ثابت", "pos_top": "بالا", "pos_bottom": "پایین",
        "bar_color": "رنگ لایت‌بار",
        "sec_lang": "زبان", "sec_players": "بازیکن‌ها", "sec_display": "نمایش",
        "players_mode": "تعداد دسته", "controllers": "دسته‌ها",
        "show_labels": "نمایش علامت دکمه‌ها روی دسته",
        "show_slashes": "نمایش تزئینات پس‌زمینه",
        "show_monitor": "نمایش مانیتور زنده‌ی ورودی",
        "sec_tips": "آموزش",
        "tg_title": "ارتباط با من در تلگرام", "tg_sub": "@SiLYEV",
        "detect": "شناسایی", "detect_wait": "دکمه بزن",
        "hint_pads": "شماره‌ی دسته‌ها جابه‌جا شده؟ دکمه‌ی «شناسایی» کنار هر بازیکن را بزن، "
                     "بعد روی همان دسته‌ای که مال آن بازیکن است یک دکمه فشار بده. "
                     "این کار را برای همه‌ی بازیکن‌ها انجام بده؛ انتخاب‌ها ذخیره می‌مانند.",
        "detect_hint": "روی دسته‌ی خودت یک دکمه بزن ...",
        "detect_ok": "بازیکن {} به همین دسته وصل شد",
        "detect_none": "دسته‌ای پیدا نشد - اول وصلش کن",
        "detect_moved": "این دسته به بازیکن دیگر داده شد - روی دسته‌ی خودت دکمه‌ی شناسایی را بزن",
        "credit": "این نرم‌افزار توسط یک علاقمند و فعال در حوزه رایانه "
                  "(سخت‌افزار / نرم‌افزار / گیم) ساخته شده، در صورت تمایل به حمایت مالی "
                  "و ارتباط با سازنده، لطفاً به آیدی تلگرام من پیام دهید.",
    },
}


def hint_html():
    """The footer hint. The button names are highlighted inside the sentence, so the
    user sees at a glance which control to press - no extra heading needed."""
    def mark(txt):
        return f'<span style="color:{THEME["accent_txt"]}; font-weight:700;">{txt}</span>'

    def pad(txt):
        return f'<span style="color:{THEME["accent_txt"]};">{txt}</span>'

    detect, player = mark(tr("detect")), pad(tr("player", 1))
    body = tr("hint_pads")
    # highlight the literals that exist in both languages
    for token in (tr("detect"), tr("player", 1), tr("player", 2)):
        body = body.replace(token, mark(token))
    return body


def rtl_lines(s):
    """Give every line of a multi-line block its own base direction.

    A Persian paragraph that starts with a number ("1.") otherwise gets its base
    direction from that number and lays the sentence out left to right, which puts the
    step number at the wrong end. One RLM at the start of each line fixes the whole
    block: the number goes right, and the sentence continues from there."""
    if LANG != "fa":
        return s
    return "\n".join("\u200f" + ln for ln in s.split("\n"))


_FA = "۰۱۲۳۴۵۶۷۸۹"        # Persian digits, always converted to Latin for display
_EN = "0123456789"


def tr(key, *a):
    s = STR.get(LANG, STR["en"]).get(key) or STR["en"].get(key, key)
    if LANG == "fa":
        s = _fa_num(s)       # Latin digits, isolated inside the RTL sentence
    if a:
        s = s.format(*a)     # numbers arrive as Latin digits and stay that way
    return s


# key, English label, Persian label, kind (stick / trig / btn)
TARGETS = [
    ("LX", "Left stick: left / right", "آنالوگ چپ: چپ / راست", "stick"),
    ("LY", "Left stick: up / down", "آنالوگ چپ: بالا / پایین", "stick"),
    ("L3", "Left stick click (L3)", "کلیک آنالوگ چپ (L3)", "btn"),
    ("RX", "Right stick: left / right", "آنالوگ راست: چپ / راست", "stick"),
    ("RY", "Right stick: up / down", "آنالوگ راست: بالا / پایین", "stick"),
    ("R3", "Right stick click (R3)", "کلیک آنالوگ راست (R3)", "btn"),
    ("LT", "L2 trigger", "ماشه L2", "trig"),
    ("RT", "R2 trigger", "ماشه R2", "trig"),
    ("LB", "L1 bumper", "بامپر L1", "btn"),
    ("RB", "R1 bumper", "بامپر R1", "btn"),
    ("Y", "Triangle (top)  = Xbox Y", "مثلث (بالا) = Y ایکس‌باکس", "btn"),
    ("B", "Circle (right)  = Xbox B", "دایره (راست) = B ایکس‌باکس", "btn"),
    ("A", "Cross (bottom)  = Xbox A", "ضربدر (پایین) = A ایکس‌باکس", "btn"),
    ("X", "Square (left)  = Xbox X", "مربع (چپ) = X ایکس‌باکس", "btn"),
    ("UP", "D-Pad up", "D-Pad بالا", "btn"),
    ("DOWN", "D-Pad down", "D-Pad پایین", "btn"),
    ("LEFT", "D-Pad left", "D-Pad چپ", "btn"),
    ("RIGHT", "D-Pad right", "D-Pad راست", "btn"),
    ("START", "START", "START", "btn"),
    ("BACK", "SELECT", "SELECT", "btn"),
    ("GUIDE", "MODE (Xbox Guide)", "MODE (گاید ایکس‌باکس)", "btn"),
]
KIND = {k: kd for k, _, _, kd in TARGETS}
_LAB = {k: (en, fa) for k, en, fa, _ in TARGETS}


def label(k):
    en, fa = _LAB.get(k, (k, k))
    return fa if LANG == "fa" else en


def _b(i): return {"type": "button", "index": i}
def _h(d): return {"type": "hat", "dir": d}
def _a(i): return {"type": "axis", "index": i, "invert": False}


# Typical generic PC pad layout (buttons 1-4 = index 0-3). Fix anything with BIND / BIND ALL.
DEFAULT_MAP = {
    "LX": _a(0), "LY": _a(1), "RX": _a(2), "RY": _a(3),
    "LT": _b(6), "RT": _b(7), "LB": _b(4), "RB": _b(5),
    "Y": _b(0), "B": _b(1), "A": _b(2), "X": _b(3),
    "UP": _h("up"), "DOWN": _h("down"), "LEFT": _h("left"), "RIGHT": _h("right"),
    "START": _b(9), "BACK": _b(8), "L3": _b(10), "R3": _b(11), "GUIDE": None,
}

# ------------------------------------------------------------------ typography (8px grid, 1.25 scale)
SZ = {"cap": 12, "body": 14, "lab": 17, "h2": 20, "h1": 25, "disp": 31}
FA_FONT = {"body": "Tahoma", "head": "Tahoma", "title": "Tahoma", "fat": "Tahoma"}
# Weight per Persian role. Vazirmatn ships Regular (400), Bold (700) and Black (900) as
# separate files; each file reports its own weight in the same family, so asking for
# 400/700/900 picks the right face.
FA_WEIGHT = {"body": QFont.Weight.Normal, "head": QFont.Weight.Bold,
             "fat": QFont.Weight.Black, "title": QFont.Weight.Black}
# Vazirmatn is a text face: at the same pixel size its letters land ~20% smaller, so the
# Persian type scale is compensated (English is untouched).
FA_SCALE = 1.12
EN_FONT = ["Segoe UI"]   # replaced by the embedded Chakra Petch Bold font (unique family name)


def lang_px(px):
    """Pixel size for the current language (Persian uses its own optical compensation)
    multiplied by the responsive UI_SCALE, so every text in the app follows the window."""
    return max(8, int(round(px * (FA_SCALE if LANG == "fa" else 1.12) * UI_SCALE)))


def load_fonts():
    """Fonts are embedded in fonts_data.py; files in a fonts folder are only a fallback."""
    try:
        fid = QFontDatabase.addApplicationFontFromData(QByteArray(base64.b64decode(FONT_DATA["en"])))
        fams = QFontDatabase.applicationFontFamilies(fid) if fid >= 0 else []
        log(f"font en/Chakra Petch (embedded): id={fid} families={fams}")
        if fams:
            EN_FONT[0] = fams[0]
    except Exception:
        log(traceback.format_exc())
    # ---- Persian UI face: Vazirmatn (embedded in fonts_fa_data.py).
    # The Black face doubles as the heavy display face ("fat" / "title").
    got = set()
    for key, role in (("body", "body"), ("head", "head"), ("fat", "fat")):
        raw = FA_FONT_DATA.get(key)
        if not raw:
            continue
        try:
            fid = QFontDatabase.addApplicationFontFromData(QByteArray(base64.b64decode(raw)))
            fams = QFontDatabase.applicationFontFamilies(fid) if fid >= 0 else []
            log(f"font fa/{key} (embedded): id={fid} families={fams}")
            if fams:
                FA_FONT[role] = fams[0]
                got.add(role)
        except Exception:
            log(traceback.format_exc())
    FA_FONT["fat"] = FA_FONT["fat"] if "fat" in got else FA_FONT["head"]
    if "fat" in got:
        FA_FONT["title"] = FA_FONT["fat"]   # the "تنظیمات" heading uses the Black face
    if not got:
        # fonts_fa_data.py missing: fall back to the embedded English face for Persian roles
        global FA_SCALE
        FA_SCALE = 1.0
        FA_WEIGHT["body"] = QFont.Weight.DemiBold
        FA_WEIGHT["head"] = QFont.Weight.ExtraBold
    for role, fn in (("body", "fa_body.ttf"), ("head", "fa_head.ttf"),
                     ("title", "fa_title.ttf")):
        if role in got:
            continue
        done = False
        try:
            raw = FONT_DATA.get(role)
            if not raw:
                continue
            fid = QFontDatabase.addApplicationFontFromData(QByteArray(base64.b64decode(raw)))
            fams = QFontDatabase.applicationFontFamilies(fid) if fid >= 0 else []
            log(f"font {fn} (embedded): id={fid} families={fams}")
            if fams:
                FA_FONT[role] = fams[0]
                done = True
        except Exception:
            log(traceback.format_exc())
        if done:
            continue
        for path in (res_path("fonts/" + fn), os.path.join(app_dir(), "fonts", fn)):
            try:
                if os.path.exists(path):
                    fid = QFontDatabase.addApplicationFont(path)
                    fams = QFontDatabase.applicationFontFamilies(fid) if fid >= 0 else []
                    log(f"font {fn}: path={path} id={fid} families={fams}")
                    if fams:
                        FA_FONT[role] = fams[0]
                        break
            except Exception:
                log(traceback.format_exc())


def fam(role):
    if LANG == "fa":
        return FA_FONT[role]
    return EN_FONT[0]


LATIN_FACE = ["Segoe UI", "Tahoma", "Arial", "DejaVu Sans"]


def ui_font(role, px):
    f = QFont(fam(role))
    # Persian: the Persian face first (for the words) and a LATIN face right after it,
    # so digits and Latin words ("L2", "START", "%") are drawn by the Latin font and
    # never as the small Persian numerals.
    fams = [fam(role)] + LATIN_FACE if LANG == "fa" else [fam(role), "Segoe UI", "Segoe UI Symbol", "Tahoma"]
    try:
        f.setFamilies(fams)
    except Exception:
        pass
    f.setPixelSize(lang_px(px))
    if LANG == "fa":
        f.setWeight(FA_WEIGHT.get(role, QFont.Weight.Normal))
    else:
        f.setWeight(QFont.Weight.Normal)
    return f


# ------------------------------------------------------------------ theme (dark / light)
PRESETS = {
    "Monster Green": ("#7CFF00", "#7CFF00"),
    "Wine Red": ("#e0143c", "#ff2a52"),
    "Ice Cyan": ("#00e5ff", "#00e5ff"),
    "Violet": ("#b266ff", "#b266ff"),
    "Orange": ("#ff8a00", "#ff8a00"),
    "Mono": ("#f2f2f2", "#ffffff"),
}
# Persian names of the presets (tooltips of the theme circles under START EMULATION)
PRESET_FA = {"Monster Green": "سبز مانستر", "Wine Red": "قرمز شرابی", "Ice Cyan": "فیروزه‌ای یخی",
             "Violet": "بنفش", "Orange": "نارنجی", "Mono": "تک‌رنگ"}
PAD_COLORS = ["#ffffff", "#ff3b4e", "#3d7bff", "#39d98a", "#a15cff", "#ff9a2e", "#4a4a52"]


def mix(a, b, t):
    """a over b, fraction t of a (returns #rrggbb)."""
    ca, cb = QColor(a), QColor(b)
    return QColor(int(cb.red() + (ca.red() - cb.red()) * t),
                  int(cb.green() + (ca.green() - cb.green()) * t),
                  int(cb.blue() + (ca.blue() - cb.blue()) * t)).name()


def qc(hexcol, a=255):
    c = QColor(hexcol)
    c.setAlpha(max(0, min(255, int(a))))
    return c


# UI readability: body copy is a neutral off-white (not a tinted neon), surfaces are
# lifted off pure black so panels/inputs get real depth, accents stay for emphasis only.
THEME_VER = 2
CFG_VER = 2          # bumped when a default changes; older configs are upgraded once
DARK_BASE, DARK_PANEL, DARK_SURF, DARK_TEXT = "#0b0e0c", "#141914", "#1b211b", "#e8ece4"
LIGHT_BASE, LIGHT_SURF, LIGHT_TEXT = "#f4f5f1", "#f7f8f4", "#1b211c"


def palette(accent, glow, mode):
    if mode == "dark":
        bg, pan = mix(accent, DARK_BASE, 0.045), mix(accent, DARK_PANEL, 0.05)
        return {"bg": bg, "panel": pan, "surface": mix(accent, DARK_SURF, 0.05),
                "accent": accent, "accent_txt": mix(accent, DARK_TEXT, 0.38),
                "text": DARK_TEXT, "text_dim": mix(DARK_TEXT, pan, 0.58),
                "line": mix(accent, pan, 0.32), "line_soft": mix(accent, pan, 0.15), "glow": glow}
    bg, pan = mix(accent, LIGHT_BASE, 0.035), "#ffffff"
    acc = mix(accent, "#000000", 0.62)
    return {"bg": bg, "panel": pan, "surface": mix(accent, LIGHT_SURF, 0.03),
            "accent": acc, "accent_txt": mix(accent, "#000000", 0.42),
            "text": LIGHT_TEXT, "text_dim": mix(LIGHT_TEXT, pan, 0.74),
            "line": mix(acc, pan, 0.45), "line_soft": mix(acc, pan, 0.22), "glow": glow}


MODE = "dark"
STORE = {"dark": palette(*PRESETS["Monster Green"], "dark"), "light": palette(*PRESETS["Monster Green"], "light")}
THEME = STORE["dark"]


def set_mode(m):
    global MODE, THEME
    MODE = m
    THEME = STORE[m]


def current_preset(cfg):
    """The preset the colours on screen come from, or "custom".

    A preset only counts while the palette really still is that preset: colours that
    were edited by hand make it a custom theme, whatever name the config still holds."""
    name = cfg.get("preset")
    if name not in PRESETS:
        return "custom"
    ref = palette(*PRESETS[name], MODE)
    if all(STORE[MODE].get(k) == ref[k] for k in ("bg", "panel", "accent", "text", "glow")):
        return name
    return "custom"


THEME_DOT, THEME_GAP = 24, 5   # theme row under START EMULATION: one circle (incl. ring) + gap, px


def theme_row_width(n):
    """Width the theme row needs for n circles at the current UI scale."""
    d = max(18, int(round(THEME_DOT * UI_SCALE)))
    return n * d + (n - 1) * max(3, int(round(THEME_GAP * UI_SCALE)))


def theme_name(name):
    """Display name of a theme circle, in the UI language."""
    if name == "custom":
        return tr("theme_custom")
    return tr("theme_tip", PRESET_FA.get(name, name) if LANG == "fa" else name)


_ARROW_PATH = []


def arrow_path(color):
    """Path of the embedded combo-box arrow, coloured for the current theme.

    It is written to the temp folder once per colour (never next to the exe, so a
    portable copy of the app stays exactly as tidy as it was)."""
    if _ARROW_PATH and _ARROW_PATH[0] == color:
        return _ARROW_PATH[1]
    img = QImage()
    img.loadFromData(QByteArray(base64.b64decode(ARROW_PNG_B64)))
    drawn = QPixmap(img.size())
    drawn.fill(Qt.GlobalColor.transparent)
    pt = QPainter(drawn)
    pt.drawImage(0, 0, img)
    pt.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
    pt.fillRect(drawn.rect(), QColor(color))
    pt.end()
    p = os.path.join(tempfile.gettempdir(), "syrex_arrow.png")
    try:
        drawn.save(p, "PNG")
    except Exception:
        log(traceback.format_exc())
    _ARROW_PATH[:] = [color, p.replace("\\", "/")]
    return _ARROW_PATH[1]


def make_qss():
    t = THEME
    fa = LANG == "fa"
    S2 = {kk: lang_px(vv) for kk, vv in SZ.items()}
    if fa:      # the Black title face and the symbol icon are not part of the Persian text scale
        S2["h1"] = int(round(SZ["h1"] * UI_SCALE))
        S2["disp"] = int(round(SZ["disp"] * UI_SCALE))
    acc, txt, pan, bg = t["accent"], t["text"], t["panel"], t["bg"]
    atxt = t.get("accent_txt", acc)
    dim = t.get("text_dim", mix(txt, bg, 0.62))
    line, soft, surf = t.get("line", mix(acc, pan, 0.45)), t.get("line_soft", mix(acc, pan, 0.15)), \
        t.get("surface", mix(pan, bg, 0.6))
    body = S2["body"]
    # drawer type scale (a notch under the app scale, floored so it stays readable)
    d_body = max(12, int(round(body * 0.86)))
    d_lab = max(13, int(round(S2["lab"] * 0.82)))
    d_h1 = max(17, int(round(S2["h1"] * 0.80)))
    d_tip = max(10, int(round(S2["cap"] * 0.88)))
    tsz = S2["h1"] + int(round(4 * UI_SCALE)) if fa else S2["h1"]   # Vazirmatn sits optically smaller
    fh = f"'{fam('head')}'"
    ft = f"'{fam('title')}'"
    wb = int(FA_WEIGHT["body"]) if fa else 400        # Vazirmatn Regular (400)
    wh = int(FA_WEIGHT["head"]) if fa else 400        # Vazirmatn Bold (700)
    wf = int(FA_WEIGHT["fat"]) if fa else 400         # Vazirmatn Black (900)
    wt = int(FA_WEIGHT["title"]) if fa else 400       # Vazirmatn Black (title / "تنظیمات")
    arrow = arrow_path(dim)
    return f"""
QWidget {{ color:{txt}; font-size:{body}px; font-weight:{wb}; }}
QLabel {{ background:transparent; }}
QLabel#title {{ color:{atxt}; font-family:{fh}; font-size:{tsz}px; font-weight:{wf}; }}
QLabel#ptitle {{ color:{atxt}; font-family:{fh}; font-size:{S2['h2']}px; font-weight:{wf}; }}
QLabel#h1 {{ color:{atxt}; font-family:{ft}; font-size:{S2['h1']}px; font-weight:{wt}; }}
QLabel#sect {{ color:{atxt}; font-family:{fh}; font-size:{S2['lab']}px; font-weight:{wh}; }}
QLabel#rowlbl {{ color:{txt}; font-size:{body + 1}px; padding:2px 0; }}
QLabel#val {{ color:{atxt}; font-size:{body + 1}px; font-weight:{max(600, wb)}; padding:5px 0; }}
QLabel#raw {{ color:{dim}; font-family:Consolas, 'Courier New', monospace; font-size:{S2['cap']}px;
    padding:2px 0; }}
QLabel#info {{ color:{mix(txt, bg, 0.92)}; font-size:{body + 1}px; padding:2px 0; }}
QLabel#info[wait="true"] {{ color:{atxt}; font-family:{fh}; font-weight:{wh}; }}
QLabel#status {{ color:{mix(txt, bg, 0.9)}; font-size:{body + 1}px; }}
QLabel#warn {{ color:#ffc24a; font-size:{S2['cap'] + 1}px; }}
QLabel#hint {{ color:{dim}; background:transparent; font-size:{S2['cap'] + 1}px;
    padding:9px 2px 0 2px; border-top:1px solid {soft}; }}
QLabel#tips {{ color:{dim}; background:transparent; font-size:{S2['cap'] + 1}px;
    padding:3px 2px; }}
QLabel#credit {{ color:{dim}; font-size:{max(10, S2['cap'] - 1)}px; padding:0 2px; }}
QLabel#gl1 {{ color:{atxt}; font-family:{fh}; font-size:{S2['lab']}px; font-weight:{wh}; }}
QLabel#gl2 {{ color:{atxt}; font-family:'{EN_FONT[0]}'; font-size:{S2['cap'] + 5}px;
    font-weight:600; letter-spacing:0.6px; padding-top:1px; }}
QFrame#sep {{ background:{soft}; border:none; max-height:1px; }}
QComboBox {{ background:{surf}; border:1px solid {line}; border-radius:8px;
    padding:6px 12px; min-height:16px; color:{txt}; font-size:{body + 1}px; }}
/* The drop-down button must be transparent: in RTL Qt draws its own default frame
   around it, which showed up as a thin vertical line inside every combo box (and a
   dark shadow patch next to it) as soon as the UI was Persian. The arrow itself is
   an image below, so the button needs no frame of its own. */
QComboBox::drop-down {{ border:none; background:transparent; width:20px; }}
QComboBox::down-arrow {{ image:url({arrow}); width:11px; height:7px; }}
QComboBox:hover {{ border:1px solid {acc}; }}
QComboBox:on {{ border:1px solid {acc}; }}
QComboBox QAbstractItemView {{ background:{surf}; color:{txt}; border:1px solid {line};
    padding:4px; outline:none; selection-background-color:{mix(acc, pan, 0.26)};
    selection-color:{mix(txt, bg, 0.98)}; }}
QComboBox QAbstractItemView::item {{ min-height:22px; padding:1px 8px; }}
QMenu {{ background:{surf}; color:{txt}; border:1px solid {line}; padding:4px; }}
QMenu::item {{ padding:8px 24px; border-radius:6px; }}
QMenu::item:selected {{ background:{mix(acc, pan, 0.26)}; color:{mix(txt, bg, 0.98)}; }}
QCheckBox {{ spacing:10px; padding:2px 0; font-size:{body + 1}px; }}
QCheckBox::indicator {{ width:18px; height:18px; border:1.5px solid {line};
    border-radius:5px; background:{surf}; }}
QCheckBox::indicator:hover {{ border:1.5px solid {acc}; }}
QCheckBox::indicator:checked {{ background:{acc}; border:1.5px solid {acc}; }}
QSlider::groove:horizontal {{ height:6px; background:{soft}; border-radius:3px; }}
QSlider::sub-page:horizontal {{ background:{mix(acc, pan, 0.55)}; border-radius:3px; }}
QSlider::handle:horizontal {{ background:{acc}; width:18px; height:18px;
    margin:-7px 0; border-radius:9px; }}
QSlider::handle:horizontal:hover {{ background:{atxt}; }}
QScrollArea {{ background:transparent; border:none; }}
QScrollArea > QWidget > QWidget {{ background:transparent; }}
QWidget#sc {{ background:transparent; }}
QScrollBar:vertical {{ background:transparent; width:10px; margin:0 0 0 2px; }}
QScrollBar::handle:vertical {{ background:{line}; border-radius:5px; min-height:36px; }}
QScrollBar::handle:vertical:hover {{ background:{acc}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height:0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background:transparent; }}
QToolTip {{ background:{surf}; color:{txt}; border:1px solid {line}; padding:6px 10px; }}
/* ---- settings drawer: one notch smaller than the rest of the UI, so the panel
   does not look bulky next to the gamepad view ---- */
#drawer QLabel#h1 {{ font-size:{d_h1}px; }}
#drawer QLabel#sect {{ font-size:{d_lab}px; }}
#drawer QLabel#rowlbl {{ font-size:{d_body}px; padding:1px 0; }}
#drawer QLabel#val {{ font-size:{d_body}px; padding:3px 0; }}
#drawer QLabel#tips {{ font-size:{d_tip}px; padding:1px 0; }}
#drawer QComboBox {{ font-size:{d_body}px; padding:4px 10px; min-height:12px; border-radius:7px; }}
#drawer QComboBox QAbstractItemView::item {{ min-height:18px; padding:1px 8px; }}
#drawer QCheckBox {{ font-size:{d_body}px; spacing:8px; padding:1px 0; }}
#drawer QCheckBox::indicator {{ width:15px; height:15px; border-radius:4px; }}
#drawer QSlider::groove:horizontal {{ height:5px; }}
#drawer QSlider::handle:horizontal {{ width:15px; height:15px; margin:-6px 0; border-radius:7px; }}
"""


# ------------------------------------------------------------------ config
def default_slot(i):
    return {"device": i, "pad_key": None, "deadzone": 0.08, "enabled": True,
            "map": copy.deepcopy(DEFAULT_MAP)}


MAX_SLOTS = 4          # 2 by default, 4 when the "4 controllers" mode is on


MIN_SLOTS = 1          # one controller is a valid setup too (solo play)


def slots_used(n):
    """How many player panels are in use (1..4). Anything else falls back to 2."""
    try:
        n = int(n)
    except Exception:
        return 2
    return n if MIN_SLOTS <= n <= MAX_SLOTS else 2


def default_cfg():
    # the very first start is a solo setup: ONE controller (players 3 and 4 are added
    # with the switch in the top bar). The count and every slot are saved in the config,
    # so the next start opens with whatever the user left it on.
    return {"slots": [default_slot(0)], "max_slots": 1, "count_set": False,
            "lang": "en", "mode": "dark",
            "preset": "Monster Green", "pad_color": "#ffffff", "theme_ver": THEME_VER,
            "show_labels": True, "slashes": True, "monitor": False,
            "edge": {"on": True, "style": "rainbow", "speed": 50, "width": 8, "color": "#7CFF00"},
            "bar": {"on": True, "effect": "rainbow", "speed": 50, "brightness": 80,
                    "color": "#7CFF00", "pos": "bottom"}, "cfg_ver": CFG_VER}


def load_cfg():
    global LANG
    cfg = default_cfg()
    d = {}
    for path in (CFG_PATH, OLD_CFG_PATH):
        try:
            with open(path, "r", encoding="utf-8") as f:
                d = json.load(f)
            break
        except Exception:
            d = {}
    try:
        # Still no config file at all (first start) -> ONE controller, see default_cfg.
        # A file written by an older build has no "count_set" and always meant two, so
        # it keeps its own count: an update must not change what a user already has.
        asked = d.get("max_slots", 2)
        cfg["max_slots"] = slots_used(asked) if (d.get("count_set") or "max_slots" in d
                                                or "slots" in d) else 1
        cfg["count_set"] = bool(d.get("count_set"))
        while len(cfg["slots"]) < MAX_SLOTS:
            cfg["slots"].append(default_slot(len(cfg["slots"])))
        for i, s in enumerate(d.get("slots", [])[:MAX_SLOTS]):
            c = cfg["slots"][i]
            c["device"] = int(s.get("device", i))
            pk = s.get("pad_key")
            if isinstance(pk, list) and pk:
                c["pad_key"] = tuple(pk)      # (identity, guid, occurrence) - survives re-plugs
            c["deadzone"] = float(s.get("deadzone", 0.08))
            c["enabled"] = bool(s.get("enabled", True))
            for k, v in s.get("map", {}).items():
                if k in KIND:
                    c["map"][k] = v
        for k in ("lang", "mode", "preset", "pad_color"):
            if isinstance(d.get(k), str):
                cfg[k] = d[k]
        for k in ("show_labels", "slashes", "monitor"):
            if k in d:
                cfg[k] = bool(d[k])
        for grp in ("edge", "bar"):
            if isinstance(d.get(grp), dict):
                cfg[grp].update({k: v for k, v in d[grp].items() if k in cfg[grp]})
        if cfg["preset"] in PRESETS:
            a, g = PRESETS[cfg["preset"]]
            STORE["dark"] = palette(a, g, "dark")
            STORE["light"] = palette(a, g, "light")
        saved = d.get("themes", d.get("theme_store", {}))
        if d.get("theme_ver") != THEME_VER and cfg.get("preset") != "custom":
            saved = {}   # palette written by an older build: use the new soft palette instead
        old_flat = d.get("theme")
        if isinstance(old_flat, dict) and "dark" not in saved:
            saved = {"dark": old_flat}
        for m in ("dark", "light"):
            for k, v in (saved.get(m, {}) if isinstance(saved, dict) else {}).items():
                if k in STORE[m] and isinstance(v, str) and QColor(v).isValid():
                    STORE[m][k] = v
        # the user's own colours, kept aside while a ready-made theme is in use, so the
        # rainbow circle under START EMULATION can bring them back
        ct = d.get("custom_themes")
        if isinstance(ct, dict):
            keep = {}
            for m in ("dark", "light"):
                src = ct.get(m) if isinstance(ct.get(m), dict) else {}
                pal = {k: v for k, v in src.items()
                       if k in STORE[m] and isinstance(v, str) and QColor(v).isValid()}
                if pal:
                    keep[m] = pal
            if len(keep) == 2:
                cfg["custom_themes"] = keep
    except Exception:
        pass
    if cfg["lang"] not in STR:
        cfg["lang"] = "en"
    if cfg["mode"] not in ("dark", "light"):
        cfg["mode"] = "dark"
    LANG = cfg["lang"]
    cfg["theme_ver"] = THEME_VER
    try:
        if int(d.get("cfg_ver", 1)) < CFG_VER:
            # v2: rainbow edge light + light bar at the bottom are the new defaults.
            # Only the *old defaults* are replaced, a deliberate user choice is kept.
            if cfg["edge"].get("style") == "comet":
                cfg["edge"]["style"] = "rainbow"
            if cfg["bar"].get("pos") == "top":
                cfg["bar"]["pos"] = "bottom"
    except Exception:
        pass
    cfg["cfg_ver"] = CFG_VER
    cfg["slots"] = cfg["slots"][:cfg["max_slots"]]
    set_mode(cfg["mode"])
    return cfg


def save_cfg(cfg):
    try:
        out = dict(cfg)
        out["themes"] = STORE
        with open(CFG_PATH, "w", encoding="utf-8") as f:
            json.dump(out, f, indent=2, ensure_ascii=False)
    except Exception:
        pass


def desc(b):
    if not b:
        return tr("notset")
    t = b["type"]
    if t == "button": return tr("btn", b["index"])
    if t == "hat": return f"D-Pad {b['dir']}"
    if t == "axis": return tr("axis", b["index"])
    return tr("axis", b["index"]) + f" ({'+' if b.get('dir', 1) > 0 else '-'})"


def eval_bind(b, buttons, axes, hat):
    if not b:
        return 0.0
    t = b["type"]
    i = b.get("index", 0)
    if t == "button":
        return 1.0 if i < len(buttons) and buttons[i] else 0.0
    if t == "hat":
        hx, hy = hat
        d = b["dir"]
        return 1.0 if ((d == "up" and hy > 0) or (d == "down" and hy < 0) or
                       (d == "left" and hx < 0) or (d == "right" and hx > 0)) else 0.0
    if i >= len(axes):
        return 0.0
    v = axes[i]
    if t == "axis":
        return v
    rest = b.get("rest", 0.0)
    end = 1.0 if b.get("dir", 1) > 0 else -1.0
    span = end - rest
    if abs(span) < 0.2:
        return 0.0
    p = max(0.0, min(1.0, (v - rest) / span))
    return (1.0 if p > 0.5 else 0.0) if t == "axisbtn" else p


# ------------------------------------------------------------------ engine
class Slot:
    def __init__(self, idx, cfg):
        self.idx = idx
        self.cfg = cfg
        self.joy = None
        self.joy_key = None      # identity key of the pad this slot owns right now
        self.joy_want = None     # the pad this slot must keep (survives re-plugs)
        self.pad = None
        self.last_key = None
        self.learn_target = None
        self.learn_base = None
        self.learn_armed = False


def pad_guid(joy):
    """Model GUID of a pad (identical for the two halves of one shared-USB receiver)."""
    try:
        gm = getattr(joy, "get_guid", None)
        g = gm() if callable(gm) else ""
        return str(g or "")
    except Exception:
        return ""


def pad_name(joy):
    try:
        return str(joy.get_name() or "").strip() or "Gamepad"
    except Exception:
        return "Gamepad"


def pad_ident(joy):
    """Stable identity of a pad.

    Deliberately built from the model (GUID, or the name when a backend has no GUID)
    and NOT from joystick.get_instance_id(): on Windows that instance id changes on
    every re-plug AND on every joystick re-init, so it can never be remembered.
    """
    return pad_guid(joy) or pad_name(joy).lower()


def pad_keys(joys):
    """One key per connected pad: (model-identity, guid, occurrence).

    Two pads behind a single USB receiver report the same name and the same GUID, so
    the only honest way to tell them apart is their order among identical models:
    #1 and #2. That number is stable as long as both pads stay plugged in, which is
    exactly the situation the user has.
    """
    seen, keys = {}, []
    for j in joys:
        ident = pad_ident(j)
        occ = seen.get(ident, 0)
        seen[ident] = occ + 1
        keys.append((ident, pad_guid(j), occ))
    return keys


def pad_label(joy):
    """What the dropdown shows - the pad's name only.

    The list already numbers the entries ("#1 ...", "#2 ..."), and the volatile
    instance id/port number is deliberately NOT shown: on Windows it climbs on every
    re-plug or re-init, which made the list look like it was counting up forever.
    """
    return pad_name(joy)


def open_pads(pygame):
    """All connected pads, opened exactly once, in device index order."""
    out = []
    for i in range(pygame.joystick.get_count()):
        try:
            j = pygame.joystick.Joystick(i)
            j.init()
            out.append(j)
        except Exception:
            pass
    return out


def open_pads(pygame):
    """All connected pads, each opened exactly once, in device index order."""
    out = []
    for i in range(pygame.joystick.get_count()):
        try:
            j = pygame.joystick.Joystick(i)
            j.init()
            out.append(j)
        except Exception:
            pass
    return out


class Engine(QObject):
    live = Signal(int, object, str)          # slot, outputs, raw text ("" = no pad)
    learned = Signal(int, str, object)
    status = Signal(str, str, bool)          # code, extra, ok
    devices = Signal(list)
    pad_detected = Signal(int)               # joystick index of the pad the user pressed

    def __init__(self, slot_cfgs):
        super().__init__()
        self.all_cfgs = list(slot_cfgs)      # every slot the config knows (up to MAX_SLOTS)
        self.slots = [Slot(i, c) for i, c in enumerate(slot_cfgs)]
        self.joys = []           # every connected pad, opened once, device-index order
        self.joys_keys = []      # their (guid, instance) keys, same order
        self.cfg_dirty = False   # a slot index changed -> the config should be saved
        self.detect = None       # while set: watch every pad, report the first one pressed
        self.emulate = False
        self.refresh = True
        self._stop = False
        self.vg = None
        self.flags = {}
        self._last_state = None
        self.last_activity_ts = 0.0  # last time a pad actually drove non-neutral input into a game

    def start(self):
        threading.Thread(target=self._loop, daemon=True).start()

    def stop(self):
        self._stop = True

    def begin_detect(self):
        """Start watching all pads, so the user can tell us which one is which by
        simply pressing a button on it. Returns False when there is nothing to watch."""
        if not self.joys:
            self.devices.emit([])          # force a rescan, then let the UI retry
            return False
        self.detect = {"bases": [None] * len(self.joys), "armed": [False] * len(self.joys)}
        return True

    def cancel_detect(self):
        self.detect = None

    def set_player_count(self, n, cfgs=None):
        """Switch between 2 and 4 players without restarting the engine.

        Slots are kept, not thrown away: turning the 4-player mode off does not wipe
        the pads/mappings of players 3 and 4, it just stops using them.
        `cfgs` is the (possibly extended) slot config list of the window.
        """
        n = max(MIN_SLOTS, min(MAX_SLOTS, int(n)))
        if cfgs is not None:
            self.all_cfgs = list(cfgs) + \
                [default_slot(len(cfgs) + k) for k in range(MAX_SLOTS - len(cfgs))]
            self.all_cfgs = self.all_cfgs[:max(len(cfgs), n)]
        for s in self.slots[n:]:
            # release the virtual pad of a player who is leaving, but leave the pads of
            # the players who stay untouched - they keep their XInput number.
            if s.pad is not None:
                try:
                    s.pad.reset()
                    s.pad.update()
                except Exception:
                    pass
            s.pad, s.joy, s.joy_key = None, None, None
        self.slots = [Slot(i, self.all_cfgs[i]) for i in range(n)]
        self.detect = None
        self._last_state = None
        self.refresh = True
        self.cfg_dirty = False
        return n

    def set_saved_pads(self, keys):
        """Remember which pad each player owns, by identity (not by list position).

        The list order is NOT a property of the hardware: two pads of the same model
        can be numbered either way by the driver, and that order can change after a
        re-plug. Saving "this player owns the pad with this identity" is what makes the
        assignment survive both a restart and a re-enumeration.
        """
        for s, k in zip(self.slots, keys):
            s.joy_want = k
        self._assign()

    def saved_pads(self):
        return [s.joy_want for s in self.slots]

    def pad_index_of(self, key):
        """Position of a pad identity key in the current list (-1 when it is gone)."""
        try:
            return self.joys_keys.index(key)
        except Exception:
            return -1

    def bind_slot_to_index(self, idx, i):
        """Point a player slot at the pad with list position `i` and stick to it.

        If that pad already belonged to another player, the two players EXCHANGE pads.
        Doing it as a swap (instead of "give the loser any free pad") is what keeps the
        other players untouched when there are three or four of them.
        """
        if not (0 <= i < len(self.joys)):
            return False
        s = self.slots[idx]
        target_key = self.joys_keys[i]
        taken = [o for o in self.slots if o is not s and o.joy is self.joys[i]]

        if taken:
            other = taken[0]
            mine_key, mine_joy = s.joy_key, s.joy
            other.joy, other.joy_key, other.joy_want = mine_joy, mine_key, mine_key
            if mine_key in self.joys_keys:
                other.cfg["device"] = self.joys_keys.index(mine_key)
        s.joy, s.joy_key, s.joy_want = self.joys[i], target_key, target_key
        s.cfg["device"] = i
        self.cfg_dirty = True
        self._assign()          # hand out whatever is still free
        return True

    def begin_learn(self, idx, key):
        s = self.slots[idx]
        s.learn_base = None
        s.learn_armed = False
        s.learn_target = key

    def cancel_learn(self, idx):
        self.slots[idx].learn_target = None

    def _fail(self, err=""):
        log("EMULATION FAILED: " + str(err))
        self.emulate = False
        for s in self.slots:
            s.pad = None
        self._last_state = (False, (False, False))
        self.status.emit("driver", str(err)[:90], False)

    def _load_vg(self):
        import vgamepad as vg
        X = vg.XUSB_BUTTON
        self.flags = {
            "A": X.XUSB_GAMEPAD_A, "B": X.XUSB_GAMEPAD_B, "X": X.XUSB_GAMEPAD_X,
            "Y": X.XUSB_GAMEPAD_Y, "LB": X.XUSB_GAMEPAD_LEFT_SHOULDER,
            "RB": X.XUSB_GAMEPAD_RIGHT_SHOULDER, "START": X.XUSB_GAMEPAD_START,
            "BACK": X.XUSB_GAMEPAD_BACK, "L3": X.XUSB_GAMEPAD_LEFT_THUMB,
            "R3": X.XUSB_GAMEPAD_RIGHT_THUMB, "GUIDE": X.XUSB_GAMEPAD_GUIDE,
            "UP": X.XUSB_GAMEPAD_DPAD_UP, "DOWN": X.XUSB_GAMEPAD_DPAD_DOWN,
            "LEFT": X.XUSB_GAMEPAD_DPAD_LEFT, "RIGHT": X.XUSB_GAMEPAD_DPAD_RIGHT,
        }
        self.vg = vg

    def _ensure_pads(self):
        if self.emulate and self.vg is None:
            try:
                self._load_vg()
                log("vgamepad loaded OK")
            except Exception as ex:
                log(traceback.format_exc())
                self._fail(repr(ex))
                return
        for s in self.slots:  # player 1 first, so it becomes XInput pad 1
            want = self.emulate and s.cfg["enabled"] and s.joy is not None and self.vg is not None
            if want and s.pad is None:
                try:
                    s.pad = self.vg.VX360Gamepad()
                    s.last_key = None
                    log(f"virtual pad created for player {s.idx + 1}")
                except Exception as ex:
                    log(traceback.format_exc())
                    self._fail(repr(ex))
                    return
            elif not want and s.pad is not None:
                try:
                    s.pad.reset()
                    s.pad.update()
                except Exception:
                    pass
                s.pad = None
        state = (self.emulate, tuple(s.pad is not None for s in self.slots))
        if state != self._last_state:
            self._last_state = state
            if not self.emulate:
                self.status.emit("idle", "", False)
            else:
                txt = "  ".join(f"P{s.idx + 1} {'ON' if s.pad is not None else '--'}" for s in self.slots)
                self.status.emit("pads", txt, any(state[1]))

    def _send(self, s, out):
        mask = 0
        for k, flag in self.flags.items():
            if out.get(k, 0) >= 0.5:
                mask |= int(getattr(flag, "value", flag))
        key = (mask, round(out["LT"], 3), round(out["RT"], 3), round(out["LX"], 3),
               round(out["LY"], 3), round(out["RX"], 3), round(out["RY"], 3))
        if key == s.last_key:
            return key
        p = s.pad
        p.report.wButtons = mask
        p.left_trigger_float(out["LT"])
        p.right_trigger_float(out["RT"])
        p.left_joystick_float(out["LX"], out["LY"])
        p.right_joystick_float(out["RX"], out["RY"])
        p.update()
        return key

    def _compute(self, s, buttons, axes, hat):
        m, dz = s.cfg["map"], min(max(float(s.cfg["deadzone"]), 0.0), 0.95)
        out = {}
        for key, _, _, kind in TARGETS:
            b = m.get(key)
            v = eval_bind(b, buttons, axes, hat)
            if kind == "stick":
                inv = bool(b and b.get("invert"))
                if key in ("LY", "RY"):
                    inv = not inv  # SDL: up is negative
                if b and b["type"] != "axis":
                    v = 0.0
                v = -v if inv else v
            out[key] = v
        for kx, ky in (("LX", "LY"), ("RX", "RY")):
            x, y = out[kx], out[ky]
            mag = math.hypot(x, y)
            if mag < dz or mag < 1e-6:
                x = y = 0.0
            else:
                k = (min(mag, 1.0) - dz) / (1 - dz) / mag
                x, y = x * k, y * k
            out[kx], out[ky] = max(-1.0, min(1.0, x)), max(-1.0, min(1.0, y))
        return out

    def _detect(self, s, kind, buttons, axes, hat):
        if kind in ("btn", "trig"):
            for i, v in enumerate(buttons):
                if v:
                    return {"type": "button", "index": i}
        if kind == "btn" and hat != (0, 0):
            hx, hy = hat
            d = "up" if hy > 0 else "down" if hy < 0 else "right" if hx > 0 else "left"
            return {"type": "hat", "dir": d}
        for i, a in enumerate(axes):
            if i >= len(s.learn_base):
                break
            d = a - s.learn_base[i]
            if abs(d) > 0.6:
                dr = 1 if d > 0 else -1
                if kind == "stick":
                    return {"type": "axis", "index": i, "invert": False}
                t = "axistrig" if kind == "trig" else "axisbtn"
                return {"type": t, "index": i, "rest": round(s.learn_base[i], 2), "dir": dr}
        return None

    def _cfg_index(self, s):
        try:
            d = int(s.cfg.get("device", s.idx))
        except Exception:
            d = s.idx
        return d if 0 <= d < len(self.joys_keys) else s.idx

    def _assign(self):
        """Give each player slot exactly ONE pad, and never re-open the devices here.

        Order of preference for a slot:
          1. the pad it already owns (sticky - this is what keeps player 1 on pad 1),
          2. the pad saved in its config, if that pad is still plugged in and free,
          3. any pad that is still free.
        A pad can never be handed to two players, and a slot that gets nothing simply
        has no pad - the previous version kept asking for a re-scan in that case, which
        re-opened every device twice a second and made the reported ids climb forever.
        """
        used = set()
        free = [(k, j) for k, j in zip(self.joys_keys, self.joys)]
        for s in self.slots:
            s.joy, s.joy_key = None, None
            pick = None
            if s.joy_want is not None:
                for k, j in free:
                    if k == s.joy_want and k not in used:
                        pick = (k, j)
                        break
            if pick is None:
                try:
                    d = int(s.cfg.get("device", s.idx))
                except Exception:
                    d = s.idx
                if 0 <= d < len(self.joys_keys):
                    k = self.joys_keys[d]
                    if k not in used:
                        pick = (k, self.joys[d])
            if pick is None:
                for k, j in free:
                    if k not in used:
                        pick = (k, j)
                        break
            if pick is None:
                continue
            key, joy = pick
            used.add(key)
            # `joy_want` is what makes a pad sticky. Only a pad the user chose himself
            # (IDENTIFY / the dropdown) deserves that; a fallback must not become a
            # permanent claim, or two players could never be swapped across.
            # the pad from the config becomes this slot's own pad (sticky), exactly like
            # a pick from the dropdown - that is what makes a saved choice and the SWAP
            # button work across re-plugs
            s.joy, s.joy_key, s.joy_want = joy, key, key
            i = self.joys_keys.index(key)
            if s.cfg.get("device") != i:
                # keep the saved index in step with what is really bound. This is safe
                # now that the numbering of the lists comes from pad_key / joy_key and
                # no longer from this value.
                s.cfg["device"] = i
                self.cfg_dirty = True

    def _scan_detect(self):
        """One pass over every connected pad while 'press a button' mode is active.

        The pads are already open, so reading them directly is enough - no device list
        is reopened here (that is what used to churn the joystick ids)."""
        d = self.detect
        if not d:
            return
        for i, j in enumerate(self.joys):
            if j is None:
                continue
            try:
                btns = [j.get_button(k) for k in range(j.get_numbuttons())]
                axes = [j.get_axis(k) for k in range(j.get_numaxes())]
                hats = [j.get_hat(k) for k in range(j.get_numhats())]
                hats = [h for h in hats if isinstance(h, (tuple, list))]
            except Exception:
                continue
            if not d["armed"][i]:
                # the pad must be completely at rest once, otherwise a stick that is
                # already held down would count as a press
                if not any(btns) and all(tuple(h) == (0, 0) for h in hats) \
                        and all(abs(a) < 0.5 for a in axes):
                    d["armed"][i] = True
                continue
            pressed = (any(btns) or any(tuple(h) != (0, 0) for h in hats)
                       or any(abs(a) > 0.75 for a in axes))
            if pressed:
                self.detect = None
                self.pad_detected.emit(i)
                return

    def _step(self, s, do_ui):
        if self.detect:
            self._scan_detect()
        buttons, axes, hat = [], [], (0, 0)
        if s.joy is not None:
            try:
                buttons = [s.joy.get_button(i) for i in range(s.joy.get_numbuttons())]
                axes = [s.joy.get_axis(i) for i in range(s.joy.get_numaxes())]
                hat = s.joy.get_hat(0) if s.joy.get_numhats() else (0, 0)
            except Exception:
                self.refresh = True

        if s.learn_target and s.joy is not None:
            if s.learn_base is None:
                s.learn_base = list(axes)
                s.learn_armed = False
            if not s.learn_armed:
                if not any(buttons) and hat == (0, 0):
                    s.learn_armed = True
            else:
                b = self._detect(s, KIND[s.learn_target], buttons, axes, hat)
                if b:
                    t = s.learn_target
                    s.learn_target = None
                    s.learn_base = None
                    self.learned.emit(s.idx, t, b)

        out = self._compute(s, buttons, axes, hat)
        if s.learn_target:  # don't send input to the game while binding
            out = {k: 0.0 for k in out}
        if s.pad is not None:
            try:
                s.last_key = self._send(s, out)
                mask, lt, rt, lx, ly, rx, ry = s.last_key
                if mask != 0 or any(abs(v) > 0.05 for v in (lt, rt, lx, ly, rx, ry)):
                    self.last_activity_ts = time.time()
            except Exception as ex:
                log(traceback.format_exc())
                self._fail(repr(ex))

        if do_ui:
            if s.joy is None:
                raw = ""
            else:
                pressed = [str(i) for i, v in enumerate(buttons) if v]
                ax = [f"a{i}:{v:+.1f}" for i, v in enumerate(axes) if abs(v) > 0.3]
                raw = "RAW  btn[" + ",".join(pressed) + "]  " + "  ".join(ax)
                if hat != (0, 0):
                    raw += f"  hat{hat}"
            self.live.emit(s.idx, out, raw)

    def _loop(self):
        try:
            import pygame
        except Exception:
            self.status.emit("pygame", "", False)
            return
        pygame.init()
        pygame.joystick.init()
        known = -1
        last_ui = 0.0
        last_chk = 0.0
        while not self._stop:
            pygame.event.pump()
            now = time.time()
            if now - last_chk > 1.0:
                last_chk = now
                if pygame.joystick.get_count() != known:
                    self.refresh = True
            if self.refresh:
                self.refresh = False
                try:
                    pygame.joystick.quit()
                    pygame.joystick.init()
                    self.joys = open_pads(pygame)
                    self.joys_keys = pad_keys(self.joys)
                    known = len(self.joys)
                    self.devices.emit([pad_label(j) for j in self.joys])
                    self._assign()
                except Exception:
                    log(traceback.format_exc())
                    self.joys, self.joys_keys = [], []
                    for s in self.slots:
                        s.joy = s.joy_key = None
            try:
                self._ensure_pads()
                do_ui = now - last_ui > 0.033
                if do_ui:
                    last_ui = now
                for s in self.slots:
                    self._step(s, do_ui)
            except Exception as ex:
                log(traceback.format_exc())
                self.status.emit("error", repr(ex)[:90], False)
                time.sleep(0.3)
            time.sleep(0.002)
        for s in self.slots:
            s.pad = None

# ------------------------------------------------------------------ controller picture
CW, CH, MG = 1200, 988, 40   # picture size + margin around it (room for the edge light)

# Hotspots measured from the supplied SVG: ("rr", x, y, w, h, radius) / ("c", cx, cy, r) / ("poly", points)
HOT = {
    "LT": ("rr", 162, 10, 131, 76, 24), "RT": ("rr", 907, 10, 131, 76, 24),
    "LB": ("rr", 162, 122, 131, 75, 24), "RB": ("rr", 907, 122, 131, 75, 24),
    "UP": ("poly", [(187, 315), (177, 323), (177, 376), (199, 401), (212, 405), (240, 375), (240, 325), (230, 315)]),
    "DOWN": ("poly", [(203, 432), (176, 461), (176, 512), (181, 519), (187, 521), (229, 521), (236, 518),
                      (241, 510), (241, 464), (215, 433)]),
    "LEFT": ("poly", [(105, 393), (105, 438), (109, 445), (117, 449), (166, 448), (195, 420), (192, 409),
                      (163, 384), (114, 384)]),
    "RIGHT": ("poly", [(223, 412), (223, 422), (252, 448), (299, 449), (306, 447), (312, 438), (312, 395),
                       (302, 385), (250, 386)]),
    "Y": ("c", 987, 330, 43), "B": ("c", 1078, 417, 43), "A": ("c", 987, 503, 43), "X": ("c", 895, 417, 43),
    "BACK": ("rr", 503, 375, 194, 47, 23), "START": ("rr", 546, 444, 108, 47, 23),
    "GUIDE": ("rr", 564, 513, 72, 47, 23),
    "LSTICK": ("c", 388, 579, 100), "RSTICK": ("c", 810, 579, 100),
}
STICKS = (("LSTICK", 388, 579, "LX", "LY", "L3"), ("RSTICK", 810, 579, "RX", "RY", "R3"))
FACE = (("Y", "triangle", 987, 330), ("B", "circle", 1078, 417), ("A", "cross", 987, 503), ("X", "square", 895, 417))
SYMBOL_COLORS = {"triangle": "#38e0a8", "circle": "#ff4b5c", "cross": "#5b9cff", "square": "#ff7bd0"}


def draw_symbol(p, kind, cx, cy, r):
    """PlayStation-style face button symbols, drawn as vectors."""
    col = SYMBOL_COLORS[kind]
    for width, alpha in ((r * 0.62, 55), (r * 0.30, 255)):
        pen = QPen(qc(col, alpha), width)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        if kind == "triangle":
            y0 = cy + r * 0.12
            p.drawPolygon(QPolygonF([QPointF(cx, y0 - r), QPointF(cx + r * 0.95, y0 + r * 0.72),
                                     QPointF(cx - r * 0.95, y0 + r * 0.72)]))
        elif kind == "circle":
            p.drawEllipse(QPointF(cx, cy), r * 0.9, r * 0.9)
        elif kind == "cross":
            k = r * 0.8
            p.drawLine(QPointF(cx - k, cy - k), QPointF(cx + k, cy + k))
            p.drawLine(QPointF(cx - k, cy + k), QPointF(cx + k, cy - k))
        else:
            k = r * 0.82
            p.drawRect(QRectF(cx - k, cy - k, 2 * k, 2 * k))
EDGEQ = [QPointF(x, y) for x, y in EDGE_PTS[::2]]

_PIX = None


def pad_pixmap():
    global _PIX
    if _PIX is None:
        _PIX = QPixmap()
        _PIX.loadFromData(base64.b64decode(PAD_PNG_B64))
    return _PIX


_LOGO = None


def load_logo():
    """Your logo. A logo.png next to the exe overrides the built-in one."""
    global _LOGO
    if _LOGO is None:
        _LOGO = QPixmap()
        for n in ("logo.png",):
            pth = os.path.join(app_dir(), n)
            if os.path.exists(pth):
                pm = QPixmap(pth)
                if not pm.isNull():
                    _LOGO = pm
                    return _LOGO
        pm = QPixmap()
        if pm.loadFromData(base64.b64decode(LOGO_PNG_B64)):
            _LOGO = pm
    return _LOGO


_LOGO_TINTED = {}   # theme colour -> tinted pixmap


def tinted_logo(color=None):
    """The logo re-coloured into the theme accent (shape, alpha and shading are kept).

    The artwork is converted to a duotone: darkest pixel -> darker accent, brightest
    pixel -> accent itself, so the logo always matches whatever theme is selected.
    """
    pm = load_logo()
    if pm.isNull():
        return pm
    color = (color or THEME["accent"]).lower()
    hit = _LOGO_TINTED.get(color)
    if hit is not None:
        return hit
    img = pm.toImage().convertToFormat(QImage.Format.Format_ARGB32)
    if img.width() > 256 or img.height() > 256:      # keep it cheap: 256px is enough
        img = img.scaled(256, 256, Qt.AspectRatioMode.KeepAspectRatio,
                         Qt.TransformationMode.SmoothTransformation)
    acc = QColor(color)
    ar, ag, ab = acc.red(), acc.green(), acc.blue()
    dr, dg, db = int(ar * 0.42), int(ag * 0.42), int(ab * 0.42)     # dark end of the ramp
    lo, hi = 255, 0
    for y in range(img.height()):
        for x in range(img.width()):
            px = img.pixel(x, y)
            if not (px >> 24):
                continue
            lum = ((px >> 16 & 255) * 54 + (px >> 8 & 255) * 183 + (px & 255) * 19) >> 8
            lo, hi = min(lo, lum), max(hi, lum)
    span = max(1, hi - lo)
    for y in range(img.height()):
        for x in range(img.width()):
            px = img.pixel(x, y)
            al = px >> 24
            if not al:
                continue
            lum = ((px >> 16 & 255) * 54 + (px >> 8 & 255) * 183 + (px & 255) * 19) >> 8
            t = (lum - lo) / span
            t = 0.28 + 0.72 * t                       # never fully black: keeps the shape readable
            img.setPixel(x, y, (al << 24) | (int(dr + (ar - dr) * t) << 16) |
                          (int(dg + (ag - dg) * t) << 8) | int(db + (ab - db) * t))
    out = QPixmap.fromImage(img)
    _LOGO_TINTED.clear()
    _LOGO_TINTED[color] = out
    return out


_APP_ICON_PM = None


def app_icon_pixmap():
    """The fixed app/taskbar/titlebar artwork (two gamepads) - not theme-tinted,
    and separate from the in-app header logo (LogoWidget / logo_data.py)."""
    global _APP_ICON_PM
    if _APP_ICON_PM is None:
        pm = QPixmap()
        pm.loadFromData(base64.b64decode(APP_ICON_PNG_B64))
        _APP_ICON_PM = pm
    return _APP_ICON_PM


def make_icon():
    """Multi-size QIcon for the window / taskbar / title bar / alt-tab."""
    pm = app_icon_pixmap()
    if pm.isNull():                      # fallback, should not normally happen
        pm = tinted_logo()
    if pm.isNull():
        pm = QPixmap(256, 256)
        pm.fill(Qt.transparent)
        pp = QPainter(pm)
        pp.setRenderHint(QPainter.Antialiasing)
        draw_mark(pp, QRectF(0, 0, 256, 256), QColor(THEME["accent"]))
        pp.end()
    ic = QIcon()
    for sz in (16, 20, 24, 32, 40, 48, 64, 96, 128, 256):
        ic.addPixmap(pm.scaled(sz, sz, Qt.AspectRatioMode.KeepAspectRatio,
                               Qt.TransformationMode.SmoothTransformation))
    return ic


def draw_mark(p, r, col):
    """Built-in placeholder mark (used until logo.png exists)."""
    cx, cy = r.center().x(), r.center().y()
    rad = min(r.width(), r.height()) / 2 - 2
    pts = [QPointF(cx + rad * math.cos(math.radians(60 * i - 90)),
                   cy + rad * math.sin(math.radians(60 * i - 90))) for i in range(6)]
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(col, 2.4))
    p.drawPolygon(QPolygonF(pts))
    p.setPen(QPen(col, 3.4))
    k = rad * 0.42
    p.drawLine(QPointF(cx - k * 0.9, cy + k), QPointF(cx + k * 0.2, cy - k))
    p.drawLine(QPointF(cx - k * 0.1, cy + k), QPointF(cx + k, cy - k))


def color_dialog_qss():
    """Self-contained stylesheet for QColorDialog.

    QColorDialog is a plain Qt widget dialog: its surface follows the OS
    palette (dark on a dark Windows theme), while our global stylesheet
    forces the app's own text colour onto *every* QWidget inside it. In
    light mode that means dark text on a dark dialog -> unreadable.
    An empty setStyleSheet("") does not help: application-level rules still
    cascade into the dialog's children. A stylesheet set on the dialog
    itself does win over the app-level one, so we pin the whole dialog to a
    dark surface with white text, independent of the OS light/dark setting.
    """
    return """
QColorDialog { background-color: #232623; }
QWidget { color: #ffffff; font-size: 12px; }
QLabel { color: #ffffff; background: transparent; }
QCheckBox { color: #ffffff; }
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {
    background-color: #2c302c; color: #ffffff; border: 1px solid #4a504a;
    border-radius: 4px; padding: 2px 5px;
    selection-background-color: #7CFF00; selection-color: #000000; }
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus { border-color: #7CFF00; }
QLineEdit:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled { color: #8b908b; }
QPushButton {
    background-color: #2f342f; color: #ffffff; border: 1px solid #4a504a;
    border-radius: 4px; padding: 5px 16px; min-height: 20px; }
QPushButton:hover { border-color: #7CFF00; }
QPushButton:pressed { background-color: #3a403a; }
QPushButton:disabled { color: #7d827d; border-color: #383d38; }
QToolTip { background-color: #2c302c; color: #ffffff; border: 1px solid #4a504a; }
"""


def pick_color(initial, parent, title):
    """QColorDialog.getColor(), but immune to the app's own light/dark QSS.

    The app's global stylesheet sets a text color for every QWidget, which
    also leaks into this dialog's internal widgets; the dialog's own
    background, however, follows Windows' OS-level light/dark setting, not
    the app's. Mixing the two can give dark text on a dark background (or
    the reverse). The dialog therefore gets its own stylesheet
    (color_dialog_qss) that overrides the app-level rules for its subtree.
    Returns a valid QColor, or None if the user cancelled.
    """
    dlg = QColorDialog(QColor(initial), parent)
    dlg.setWindowTitle(title)
    dlg.setStyleSheet(color_dialog_qss())
    if dlg.exec() == QColorDialog.DialogCode.Accepted:
        c = dlg.currentColor()
        if c.isValid():
            return c
    return None


def elem_for(key):
    return {"LX": "LSTICK", "LY": "LSTICK", "L3": "LSTICK",
            "RX": "RSTICK", "RY": "RSTICK", "R3": "RSTICK"}.get(key, key)


def prompt_for(key):
    if key in ("LX", "LY", "RX", "RY", "L3", "R3"):
        return tr("p_" + key.lower())
    return tr("p_btn", label(key))


class ControllerView(QWidget):
    bind_requested = Signal(str)
    clear_requested = Signal(str)
    info_changed = Signal(str, bool)

    def __init__(self, getmap, cfg):
        super().__init__()
        self.getmap = getmap
        self.cfg = cfg
        self.state = {}
        self.hover = None
        self.waiting = None
        self.hint = ""
        self.phase = 0.0
        self._t = (0.0, 0.0, 1.0)
        self.pix = pad_pixmap()
        self.setMouseTracking(True)
        self.setMinimumSize(320, 264)
        self.shapes = {k: self._make(v) for k, v in HOT.items()}
        self.tint = QPainterPath()
        self.tint.addPolygon(QPolygonF([QPointF(x, y) for x, y in TINT_PTS]))
        self.tint.closeSubpath()
        self.edge_poly = QPolygonF(EDGEQ + [EDGEQ[0]])

    @staticmethod
    def _make(spec):
        pa = QPainterPath()
        if spec[0] == "rr":
            _, x, y, w, h, r = spec
            pa.addRoundedRect(QRectF(x, y, w, h), r, r)
        elif spec[0] == "c":
            _, cx, cy, r = spec
            pa.addEllipse(QPointF(cx, cy), r, r)
        else:
            pa.addPolygon(QPolygonF([QPointF(x, y) for x, y in spec[1]]))
            pa.closeSubpath()
        return pa

    # ---- info line
    def info(self):
        if self.waiting:
            return self.hint, True
        k = self.hover
        if not k:
            return "", False        # idle: no instruction line (only hover / bind feedback shows)
        m = self.getmap()
        if k in ("LSTICK", "RSTICK"):
            pre = "L" if k == "LSTICK" else "R"
            side = tr("left") if pre == "L" else tr("right")
            return tr("stick_info", side, desc(m.get(pre + "X")), desc(m.get(pre + "Y")),
                      desc(m.get(pre + "3"))), False
        return f"{label(k)}  ->  {desc(m.get(k))}", False

    def refresh_info(self):
        t, w = self.info()
        self.info_changed.emit(t, w)

    def set_waiting(self, key, hint=""):
        self.waiting = key
        self.hint = hint
        self.refresh_info()
        self.update()

    # ---- painting
    def _text(self, p, x, y, w, h, txt, role, px, color):
        p.setFont(ui_font(role, px))
        p.setPen(color)
        p.drawText(QRectF(x, y, w, h), Qt.AlignCenter, txt)

    def _edge(self, p):
        e = self.cfg.get("edge", {})
        n = len(EDGEQ)
        if not e.get("on", True) or n < 8:
            return
        w = float(e.get("width", 8))
        sp = max(0.1, e.get("speed", 50) / 50.0)
        t = time.time() * 0.22 * sp
        col = e.get("color", "#7CFF00")
        style = e.get("style", "comet")
        p.setBrush(Qt.NoBrush)

        def pen(c, a, width):
            q = QColor(c)
            q.setAlpha(int(max(0, min(255, a))))
            pn = QPen(q, width)
            pn.setCapStyle(Qt.PenCapStyle.RoundCap)
            pn.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            return pn

        def seg(i, c, a):
            a0, a1 = EDGEQ[(i - 1) % n], EDGEQ[i % n]
            p.setPen(pen(c, a * 0.28, w * 3.2)); p.drawLine(a0, a1)
            p.setPen(pen(c, a, w)); p.drawLine(a0, a1)

        def comet(head, length):
            for k in range(length - 1, -1, -1):
                seg((head - k) % n, "#ffffff" if k == 0 else col, 255 * ((1 - k / length) ** 1.8))

        if style == "comet":
            comet(int((t % 1.0) * n), int(n * 0.2))
        elif style == "twin":
            head = int((t % 1.0) * n)
            comet(head, int(n * 0.16))
            comet((head + n // 2) % n, int(n * 0.16))
        elif style == "chase":
            period, dash = max(8, n // 6), max(3, n // 16)
            shift = int(t * n * 1.5) % period
            for i in range(n):
                if (i - shift) % period < dash:
                    seg(i, col, 255)
        elif style == "breathe":
            a = 80 + 175 * (0.5 + 0.5 * math.sin(t * 6.283 * 4))
            p.setPen(pen(col, a * 0.28, w * 3.2)); p.drawPolyline(self.edge_poly)
            p.setPen(pen(col, a, w)); p.drawPolyline(self.edge_poly)
        else:  # rainbow
            for i in range(n):
                seg(i, QColor.fromHsvF(((i / n) + t) % 1.0, 0.9, 1.0), 255)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        tw, th = CW + 2 * MG, CH + 2 * MG
        s = min(self.width() / tw, self.height() / th)
        ox, oy = (self.width() - tw * s) / 2, (self.height() - th * s) / 2
        self._t = (ox, oy, s)
        p.translate(ox, oy)
        p.scale(s, s)
        p.translate(MG, MG)
        if not self.pix.isNull():
            p.drawPixmap(QRectF(0, 0, CW, CH), self.pix, QRectF(0, 0, self.pix.width(), self.pix.height()))

        # body color (multiply keeps the shading of the original picture)
        pc = self.cfg.get("pad_color", "#ffffff")
        if pc.lower() != "#ffffff":
            p.setCompositionMode(QPainter.CompositionMode_Multiply)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(pc))
            p.drawPath(self.tint)
            p.setCompositionMode(QPainter.CompositionMode_SourceOver)

        self._edge(p)

        g, txt = THEME["glow"], THEME["text"]
        pulse = 0.5 + 0.5 * math.sin(self.phase)
        wait_el = elem_for(self.waiting) if self.waiting else None

        for key, path in self.shapes.items():
            if key in ("LSTICK", "RSTICK"):
                continue
            v = self.state.get(key, 0.0)
            if v > 0.05:
                p.setBrush(Qt.NoBrush)
                p.setPen(QPen(qc(g, 70), 14)); p.drawPath(path)
                p.setBrush(qc(g, 70 + 130 * min(1.0, v)))
                p.setPen(QPen(qc(g, 255), 4)); p.drawPath(path)
            if self.hover == key:
                p.setBrush(qc(g, 38)); p.setPen(QPen(qc(txt, 230), 5)); p.drawPath(path)
            if wait_el == key:
                p.setBrush(qc(g, 40 + 70 * pulse))
                p.setPen(QPen(QColor(255, 255, 255, int(120 + 135 * pulse)), 6)); p.drawPath(path)

        for key, cx, cy, xk, yk, ck in STICKS:
            dx, dy = self.state.get(xk, 0.0) * 26, -self.state.get(yk, 0.0) * 26
            click = self.state.get(ck, 0.0) > 0.5
            if abs(dx) + abs(dy) > 2 or click:
                p.setPen(QPen(qc(g, 255), 5))
                if click:
                    p.setBrush(qc(g, 110))
                else:
                    p.setBrush(Qt.NoBrush)
                p.drawEllipse(QPointF(cx + dx, cy + dy), 66, 66)
                p.setBrush(qc(g, 255)); p.setPen(Qt.NoPen)
                p.drawEllipse(QPointF(cx + dx, cy + dy), 7, 7)
            if self.hover == key:
                p.setBrush(Qt.NoBrush); p.setPen(QPen(qc(txt, 230), 5))
                p.drawEllipse(QPointF(cx, cy), 84, 84)
            if wait_el == key:
                p.setBrush(qc(g, 30 + 50 * pulse))
                p.setPen(QPen(QColor(255, 255, 255, int(120 + 135 * pulse)), 6))
                p.drawEllipse(QPointF(cx, cy), 84, 84)

        if self.cfg.get("show_labels", True):
            for key, kind, cx, cy in FACE:
                draw_symbol(p, kind, cx, cy, 21)

    # ---- mouse
    def _hit(self, pos):
        ox, oy, s = self._t
        pt = QPointF((pos.x() - ox) / s - MG, (pos.y() - oy) / s - MG)
        for key, path in self.shapes.items():
            if path.contains(pt):
                return key
        return None

    def mouseMoveEvent(self, e):
        k = self._hit(e.position())
        if k != self.hover:
            self.hover = k
            self.setCursor(Qt.PointingHandCursor if k else Qt.ArrowCursor)
            self.refresh_info()
            self.update()

    def leaveEvent(self, e):
        self.hover = None
        self.refresh_info()
        self.update()

    def mousePressEvent(self, e):
        key = self._hit(e.position())
        if not key:
            return
        if e.button() == Qt.RightButton:
            self.clear_requested.emit(key)
            return
        if e.button() != Qt.LeftButton:
            return
        if key in ("LSTICK", "RSTICK"):
            pre = "L" if key == "LSTICK" else "R"
            menu = QMenu(self)
            a1 = menu.addAction(tr("m_x"))
            a2 = menu.addAction(tr("m_y"))
            a3 = menu.addAction(tr("m_c", pre))
            act = menu.exec(e.globalPosition().toPoint())
            if act == a1: self.bind_requested.emit(pre + "X")
            elif act == a2: self.bind_requested.emit(pre + "Y")
            elif act == a3: self.bind_requested.emit(pre + "3")
        else:
            self.bind_requested.emit(key)


# ------------------------------------------------------------------ gaming widgets
class GButton(QPushButton):
    """Chamfered 'HUD' button. kind: normal / primary / ghost. Property 'on' = highlighted."""

    def __init__(self, text="", kind="normal"):
        super().__init__(text)
        self.kind = kind
        self.on = False
        self.glyph = None   # "menu" = three short horizontal lines (settings button)
        self.min_w = None   # optional callable -> minimum width in px (START EMULATION)
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def set_on(self, v):
        self.on = bool(v)
        self.update()

    def _in_drawer(self):
        w = self.parentWidget()
        while w is not None:
            if w.objectName() == "drawer":
                return True
            w = w.parentWidget()
        return False

    def _font(self):
        px = SZ["lab"] - 2 if self.kind == "primary" else SZ["body"]
        if self._in_drawer():
            px -= 2                     # the settings panel uses a smaller type scale
        return ui_font("head", px)

    def sizeHint(self):
        sc = UI_SCALE
        if self.glyph:
            g = 48 if self.glyph == "menu" else (32 if self.glyph in ("sun", "moon") else 40)
            return QSize(int(g * sc), int(g * sc))
        dr = self._in_drawer()
        fm = QFontMetrics(self._font())
        h = int((48 if self.kind == "primary" else 40) * sc * (0.80 if dr else 1.0))
        pad = int((48 if self.kind == "primary" else 32) * sc * (0.75 if dr else 1.0))
        w = max(h, fm.horizontalAdvance(self.text()) + pad)
        if self.min_w is not None:
            w = max(w, int(self.min_w()))
        return QSize(w, h)

    def minimumSizeHint(self):
        return self.sizeHint()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        c = min(4, max(2, h // 8))   # small, clean corner cut - keeps the HUD look minimal
        poly = QPolygonF([QPointF(c, 0.8), QPointF(w - 0.8, 0.8), QPointF(w - 0.8, h - c),
                          QPointF(w - c, h - 0.8), QPointF(0.8, h - 0.8), QPointF(0.8, c)])
        acc, pan = THEME["accent"], THEME["panel"]
        hov = self.underMouse() and self.isEnabled()
        dn = self.isDown()
        if self.kind == "primary":
            f = 0.22 + (0.12 if hov else 0) + (0.15 if dn else 0) + (0.22 if self.on else 0)
            fill, border, tcol = mix(acc, pan, f), acc, THEME["text"]
            if self.on:
                p.setBrush(Qt.NoBrush)
                p.setPen(QPen(qc(THEME["glow"], 60), 7)); p.drawPolygon(poly)
        elif self.kind == "ghost":
            fill = mix(acc, pan, 0.16 if hov else 0.0) if (hov or dn) else "transparent"
            border, tcol = mix(acc, pan, 0.6 if hov else 0.0), acc
            if not hov and not dn:
                border = "transparent"
        else:
            f = 0.06 + (0.14 if hov else 0) + (0.12 if dn else 0) + (0.2 if self.on else 0)
            fill = mix(acc, pan, f)
            border = acc if (hov or self.on) else mix(acc, pan, 0.5)
            tcol = acc
        p.setBrush(QBrush(QColor(0, 0, 0, 0)) if fill == "transparent" else QBrush(QColor(fill)))
        p.setPen(QPen(QColor(0, 0, 0, 0) if border == "transparent" else QColor(border), 1.6))
        p.drawPolygon(poly)
        if self.glyph == "menu":
            pen = QPen(QColor(THEME["glow"] if hov else tcol), 3)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            half = w * 0.20
            for dy in (-9, 0, 9):
                p.drawLine(QPointF(w / 2 - half, h / 2 + dy), QPointF(w / 2 + half, h / 2 + dy))
            return
        if self.glyph in ("sun", "moon"):
            col = QColor(THEME["glow"] if hov else tcol)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(col)
            r = min(w, h) * 0.21
            if self.glyph == "sun":
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(col, 2.0))
                p.drawEllipse(QPointF(w / 2, h / 2), r * 0.62, r * 0.62)
                for i in range(8):
                    a = math.pi * i / 4.0
                    p.drawLine(QPointF(w / 2 + (r * 0.95) * math.cos(a), h / 2 + (r * 0.95) * math.sin(a)),
                               QPointF(w / 2 + (r * 1.45) * math.cos(a), h / 2 + (r * 1.45) * math.sin(a)))
            else:
                full = QPainterPath(); full.addEllipse(QPointF(w / 2, h / 2), r, r)
                cut = QPainterPath()
                cut.addEllipse(QPointF(w / 2 + r * 0.62, h / 2 - r * 0.34), r * 0.86, r * 0.86)
                p.setBrush(col)
                p.drawPath(full.subtracted(cut))
            return
        if self.glyph == "close":
            pen = QPen(QColor(THEME["glow"] if hov else tcol), 2.6)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            k = min(w, h) * 0.17
            p.drawLine(QPointF(w / 2 - k, h / 2 - k), QPointF(w / 2 + k, h / 2 + k))
            p.drawLine(QPointF(w / 2 - k, h / 2 + k), QPointF(w / 2 + k, h / 2 - k))
            return
        p.setFont(self._font())
        p.setPen(QColor(tcol))
        p.drawText(QRectF(0, 0, w, h), Qt.AlignCenter, self.text())


class HudSlider(QSlider):
    """Slider that paints its own track. Qt fills the groove from the *left* edge even
    in a right-to-left layout, which made the Persian UI show the filled and the empty
    part swapped; here the fill always grows from the start edge of the layout."""

    def __init__(self):
        super().__init__(Qt.Orientation.Horizontal)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        gh = max(4, int(5 * UI_SCALE))
        hr = max(6.0, 7.5 * UI_SCALE)
        y = (h - gh) / 2.0
        lo, hi = self.minimum(), self.maximum()
        t = 0.0 if hi <= lo else (self.value() - lo) / float(hi - lo)
        l, r = hr + 1.0, w - hr - 1.0
        rtl = self.layoutDirection() == Qt.LayoutDirection.RightToLeft
        hx = (r - t * (r - l)) if rtl else (l + t * (r - l))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(THEME["line_soft"]))
        p.drawRoundedRect(QRectF(l, y, r - l, gh), gh / 2, gh / 2)
        edge = r if rtl else l
        if abs(hx - edge) > 1:
            p.setBrush(QColor(mix(THEME["accent"], THEME["panel"], 0.55)))
            p.drawRoundedRect(QRectF(min(hx, edge), y, abs(edge - hx), gh), gh / 2, gh / 2)
        p.setBrush(QColor(THEME["glow"] if self.underMouse() else THEME["accent"]))
        p.drawEllipse(QPointF(hx, h / 2.0), hr, hr)


class ColorSwatch(QPushButton):
    """A colour value row: a small colour chip plus the hex code on a calm surface.
    It replaces the old solid colour bar, which shouted over the rest of the panel."""

    def __init__(self, color, cb):
        super().__init__()
        self.color = color
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setFixedHeight(int(26 * UI_SCALE))
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.clicked.connect(cb)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        hov = self.underMouse() and self.isEnabled()
        p.setBrush(QColor(THEME["surface"]))
        p.setPen(QPen(QColor(THEME["accent"] if hov else THEME["line"]), 1.4 if hov else 1.1))
        p.drawRoundedRect(QRectF(0.7, 0.7, w - 1.4, h - 1.4), 6, 6)
        chip = int(15 * UI_SCALE)
        rtl = self.layoutDirection() == Qt.LayoutDirection.RightToLeft
        cx = w - 7 - chip if rtl else 7
        p.setBrush(QColor(self.color))
        p.setPen(QPen(QColor(mix(THEME["text"], THEME["panel"], 0.42)), 1))
        p.drawRoundedRect(QRectF(cx, (h - chip) / 2.0, chip, chip), 4, 4)
        p.setFont(ui_font("body", SZ["cap"] - 1))
        p.setPen(QColor(THEME["text"]))
        txt = "\u202a" + self.color.upper() + "\u202c"      # hex codes stay LTR in RTL layouts
        tw = p.fontMetrics().horizontalAdvance(txt)
        x = (w - 7 - chip - 8 - tw) if rtl else (7 + chip + 8)
        p.drawText(QRectF(x, 0, tw + 6, h), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, txt)


class ColorDot(QPushButton):
    def __init__(self, color, selected=False):
        super().__init__()
        self.color = color
        self.selected = selected
        self.setFixedSize(int(24 * UI_SCALE), int(24 * UI_SCALE))
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(THEME["accent"]) if self.selected else qc(THEME["text"], 90),
                      3 if self.selected else 1.2))
        p.setBrush(QColor(self.color))
        p.drawEllipse(QRectF(2, 2, self.width() - 4, self.height() - 4))


class ThemeDot(QPushButton):
    """One theme of the theme row: a coloured circle, or - for name "custom" - a small
    colour wheel that stands for the user's own colours.

    The disc runs from the theme's bright glow colour into the accent the theme really
    uses in the current mode (dark / light), so every circle shows what a click on it
    gives. The theme in use gets a ring in its own colour, a hovered one a faint ring."""

    def __init__(self, name, cb):
        super().__init__()
        self.name = name
        self.selected = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.clicked.connect(lambda _=False: cb(self.name))
        self.apply_scale()

    def apply_scale(self):
        d = max(18, int(round(THEME_DOT * UI_SCALE)))
        self.setFixedSize(d, d)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        c = QPointF(w / 2.0, h / 2.0)
        pw = max(1.4, 1.8 * UI_SCALE)                         # ring width
        ring_r = min(w, h) / 2.0 - pw / 2.0 - 0.6
        disc_r = ring_r - pw / 2.0 - max(1.6, 2.2 * UI_SCALE)  # a clear gap inside the ring
        hov = self.underMouse() and self.isEnabled()
        if self.name == "custom":
            g = QConicalGradient(c, 90)
            for i in range(13):
                g.setColorAt(i / 12.0, QColor.fromHsvF((i / 12.0) % 1.0, 0.72, 0.97))
            ring = QColor(THEME["accent"])
        else:
            a, glow = PRESETS[self.name]
            acc = palette(a, glow, MODE)["accent"]
            g = QLinearGradient(QPointF(c.x() - disc_r, c.y() - disc_r),
                                QPointF(c.x() + disc_r, c.y() + disc_r))
            g.setColorAt(0.0, QColor(mix(glow, "#ffffff", 0.80)))
            g.setColorAt(1.0, QColor(mix(acc, "#000000", 0.86)))
            ring = QColor(acc)
        if self.selected or hov:
            if not self.selected:
                ring.setAlpha(110)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(ring, pw))
            p.drawEllipse(c, ring_r, ring_r)
        r = disc_r + (0.8 if hov and not self.selected else 0.0)
        p.setBrush(QBrush(g))
        p.setPen(QPen(qc("#000000", 48 if MODE == "light" else 90), 1.0))
        p.drawEllipse(c, r, r)


class ThemeBar(QWidget):
    """The theme switch under the START EMULATION button.

    One coloured circle per preset plus the colour wheel for custom colours. The row
    is exactly as wide as the button it belongs to (it follows the button whenever its
    text or the UI scale changes), and the circles are spread over that width, so the
    button and its theme row read as one block. A click applies the theme at once."""

    def __init__(self, win, anchor):
        super().__init__(win)
        self.win, self.anchor = win, anchor
        self.dots = [ThemeDot(n, win.pick_theme) for n in list(PRESETS) + ["custom"]]
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        for k, d in enumerate(self.dots):
            if k:
                lay.addStretch(1)
            lay.addWidget(d, 0, Qt.AlignmentFlag.AlignVCenter)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        anchor.installEventFilter(self)
        self.retranslate()
        self.sync()

    def eventFilter(self, obj, ev):
        # the button got a new size or place (START <-> STOP, language, UI scale): follow it
        if obj is self.anchor and ev.type() in (QEvent.Type.Resize, QEvent.Type.Move, QEvent.Type.Show):
            self.updateGeometry()
            self.win._snug_theme_bar()
        return False

    def sizeHint(self):
        need = theme_row_width(len(self.dots))
        return QSize(max(need, self.anchor.sizeHint().width()), self.dots[0].height())

    def minimumSizeHint(self):
        return self.sizeHint()

    def apply_scale(self):
        for d in self.dots:
            d.apply_scale()
        self.updateGeometry()

    def retranslate(self):
        for d in self.dots:
            d.setToolTip(theme_name(d.name))

    def sync(self):
        """Mark the theme in use (and repaint: the circles follow dark / light mode)."""
        cur = current_preset(self.win.cfg)
        for d in self.dots:
            d.selected = d.name == cur
            d.update()


class LogoWidget(QWidget):
    def __init__(self, size=48):
        super().__init__()
        self.setFixedSize(size, size)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        pm = tinted_logo()
        if not pm.isNull():
            sc = pm.scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio,
                           Qt.TransformationMode.SmoothTransformation)
            p.drawPixmap((self.width() - sc.width()) // 2, (self.height() - sc.height()) // 2, sc)
        else:
            draw_mark(p, QRectF(self.rect()), QColor(THEME["accent"]))


class Led(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(18, 18)
        self.on = False
        self.phase = 0.0

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        if self.on:
            a = 110 + 145 * (0.5 + 0.5 * math.sin(self.phase))
            p.setBrush(qc(THEME["accent"], a / 3)); p.drawEllipse(0, 0, 18, 18)
            p.setBrush(qc(THEME["accent"], a)); p.drawEllipse(4, 4, 10, 10)
        else:
            p.setBrush(QColor(110, 120, 110, 160)); p.drawEllipse(4, 4, 10, 10)


class Backdrop(QWidget):
    show_slashes = True

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        bg = THEME["bg"]
        g = QLinearGradient(0, 0, 0, self.height())
        g.setColorAt(0, QColor(bg))
        g.setColorAt(1, QColor(mix("#000000", bg, 0.45 if MODE == "dark" else 0.07)))
        p.fillRect(self.rect(), g)
        if not self.show_slashes:
            return
        w, h = self.width(), self.height()
        for x, a in ((w * 0.62, 22), (w * 0.74, 17), (w * 0.86, 12)):
            poly = QPolygonF([QPointF(x, -10), QPointF(x + 70, -10),
                              QPointF(x - 160, h + 10), QPointF(x - 230, h + 10)])
            p.setPen(Qt.NoPen); p.setBrush(qc(THEME["accent"], a)); p.drawPolygon(poly)
            p.setPen(QPen(qc(THEME["accent"], a * 3), 1.2)); p.drawLine(QPointF(x, -10), QPointF(x - 230, h + 10))


def _plane_parts(size):
    """The two halves of a paper plane (nose up-right) in a `size` box.
    `upper` is the lit top wing, `lower` the folded underside - the edge they
    share is the crease, which is what makes the shape read as paper."""
    n = float(size)

    def P(x, y):
        return QPointF(n * x, n * y)

    nose, ltip, notch = P(0.995, 0.015), P(0.005, 0.520), P(0.450, 0.705)
    tail, trail = P(0.660, 0.995), P(0.815, 0.545)
    return QPolygonF([nose, ltip, notch]), QPolygonF([notch, tail, trail, nose])


class GlowBox(QFrame):
    """Telegram card: the title, the @handle underneath, a big paper plane drawn
    behind them and a light running around the border. The whole card is one
    button, so the handle is all the user needs to read - no URL to copy."""

    def __init__(self):
        super().__init__()
        self.setFixedHeight(92)
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.hov = False
        lay = QHBoxLayout(self)
        lay.setContentsMargins(24, 10, 24, 10)
        lay.setSpacing(int(10 * UI_SCALE))
        col = QVBoxLayout(); col.setSpacing(3)
        col.addStretch(1)
        self.t1 = QLabel(); self.t1.setObjectName("gl1")
        self.t2 = QLabel(); self.t2.setObjectName("gl2")
        self.t2.setLayoutDirection(Qt.LayoutDirection.LeftToRight)   # a handle is always latin
        col.addWidget(self.t1); col.addWidget(self.t2)
        col.addStretch(1)
        lay.addLayout(col, 1)
        # reserves the lane the plane is painted in
        lay.addSpacing(int(96 * UI_SCALE))
        self.retranslate()

    def retranslate(self):
        self.t1.setText(tr("tg_title"))
        self.t2.setText(tr("tg_sub"))

    def enterEvent(self, e):
        self.hov = True
        self.update()

    def leaveEvent(self, e):
        self.hov = False
        self.update()

    def mousePressEvent(self, e):
        webbrowser.open(TELEGRAM_URL)

    def _paint_plane(self, p, r):
        """A big, calm paper plane sitting BEHIND the text. It lives in the half of
        the card the text leaves free, and follows the reading direction (right side
        in English, left side in Persian)."""
        rtl = self.layoutDirection() == Qt.LayoutDirection.RightToLeft
        s = min(r.height() * 0.90, 150 * UI_SCALE, r.width() * 0.34)
        gap = int(14 * UI_SCALE)
        x = (r.left() + gap) if rtl else (r.right() - s - gap)
        y = r.center().y() - s * 0.50
        upper, lower = _plane_parts(s)
        upper.translate(x, y)
        lower.translate(x, y)

        acc, glw = THEME["accent"], THEME["glow"]
        up_alpha = (206 if self.hov else 172)
        dn_alpha = (132 if self.hov else 104)

        p.save()
        # rounded clip: the halo can never leak outside the card
        clip = QPainterPath()
        clip.addRoundedRect(r, 16, 16)
        p.setClipPath(clip)
        p.setPen(Qt.NoPen)
        # soft halo so the plane sits ON the card instead of floating over it
        halo = QRadialGradient(QPointF(x + s * 0.40, y + s * 0.46), s * 0.85)
        halo.setColorAt(0.00, qc(acc, 60 if self.hov else 42))
        halo.setColorAt(0.55, qc(acc, 20))
        halo.setColorAt(1.00, qc(acc, 0))
        p.setBrush(QBrush(halo))
        p.drawEllipse(QPointF(x + s * 0.40, y + s * 0.46), s * 0.88, s * 0.88)

        # lit top wing
        g = QLinearGradient(QPointF(x + s, y), QPointF(x, y + s))
        g.setColorAt(0.00, qc(acc, up_alpha))
        g.setColorAt(0.55, qc(mix(acc, glw, 0.55), up_alpha))
        g.setColorAt(1.00, qc(glw, int(up_alpha * 0.72)))
        p.setBrush(QBrush(g))
        p.drawPolygon(upper)

        # folded underside (darker -> the shared edge becomes the crease)
        g2 = QLinearGradient(QPointF(x + s, y + s * 0.3), QPointF(x + s * 0.3, y + s))
        g2.setColorAt(0.00, qc(glw, dn_alpha))
        g2.setColorAt(1.00, qc(acc, int(dn_alpha * 0.62)))
        p.setBrush(QBrush(g2))
        p.drawPolygon(lower)

        # crisp crease + outline, so the shape stays sharp behind the text
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(qc(mix(acc, "#ffffff", 0.35), 230 if self.hov else 190), max(1.0, s * 0.011)))
        p.drawPolygon(QPolygonF([lower[0], lower[3]]))
        p.restore()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(3, 3, -3, -3)
        p.setBrush(qc(mix(THEME["accent"], THEME["panel"], 0.14 if self.hov else 0.07), 255))
        p.setPen(Qt.NoPen)
        p.drawRoundedRect(r, 16, 16)
        self._paint_plane(p, r)
        ang = (time.time() * (160 if self.hov else 90)) % 360
        acc, glw = THEME["accent"], THEME["glow"]
        for width, k in ((9, 0.18), (3, 1.0)):
            g = QConicalGradient(r.center(), ang)
            g.setColorAt(0.00, qc(acc, 255 * k))
            g.setColorAt(0.16, qc(acc, 0))
            g.setColorAt(0.50, qc(glw, 255 * k))
            g.setColorAt(0.66, qc(glw, 0))
            g.setColorAt(1.00, qc(acc, 255 * k))
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QBrush(g), width))
            p.drawRoundedRect(r, 16, 16)


class CreditNote(QWidget):
    """The credit note at the bottom of the settings panel.

    The text is centred between two sparkling marks that breathe in opposite
    phase - a slow, soft pulse whose only job is to catch the eye. The marks are
    painted, not typed, so they look identical in both languages and at any size."""

    def __init__(self):
        super().__init__()
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.MinimumExpanding)
        self.note = QLabel(); self.note.setObjectName("credit")
        self.note.setWordWrap(True)
        self.note.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.note.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        self.left_pic, self.right_pic = Sparkle(0.0), Sparkle(math.pi)
        g = QGridLayout(self)
        g.setContentsMargins(int(7 * UI_SCALE), 9, int(7 * UI_SCALE), 0)   # room for the glow
        g.setHorizontalSpacing(int(6 * UI_SCALE))
        g.setColumnStretch(1, 1)
        g.addWidget(self.left_pic, 0, 0, Qt.AlignmentFlag.AlignVCenter)
        g.addWidget(self.note, 0, 1)
        g.addWidget(self.right_pic, 0, 2, Qt.AlignmentFlag.AlignVCenter)
        self.retranslate()

    def retranslate(self):
        self.note.setText(tr("credit"))

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(qc(THEME["line_soft"]), 1))
        p.drawLine(1, 0, self.width() - 1, 0)
        # one soft glow behind each mark, breathing with it
        for pic in (self.left_pic, self.right_pic):
            c = pic.geometry().center()
            g = QRadialGradient(QPointF(c), 15 * UI_SCALE)
            g.setColorAt(0.0, qc(THEME["accent"], int((80 if MODE == "dark" else 52) * pic.pulse)))
            g.setColorAt(1.0, qc(THEME["accent"], 0))
            p.setBrush(QBrush(g)); p.setPen(Qt.NoPen)
            p.drawEllipse(QPointF(c), 15 * UI_SCALE, 15 * UI_SCALE)


class Sparkle(QWidget):
    """A four-point star with a slow bloom - the eye-catcher at the sides of the note."""

    def __init__(self, phase):
        super().__init__()
        self.phase = phase
        self.pulse = 0.0
        d = int(16 * UI_SCALE)
        self.setFixedSize(d, d)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        c = QRectF(self.rect()).center()
        r = min(self.width(), self.height()) * 0.5
        k = 0.45 + 0.55 * self.pulse                  # never fully disappears
        acc = THEME["accent"]
        # on a light theme a pale glow would vanish, so the mark itself carries the colour
        glw = THEME["glow"] if MODE == "dark" else acc
        star = mix(acc, "#ffffff", 0.42) if MODE == "dark" else acc
        # a faint halo ring, so it glints instead of just changing colour
        p.setBrush(qc(glw, int(78 * k)))
        p.drawEllipse(c, r * (0.70 + 0.40 * k), r * (0.70 + 0.40 * k))
        # four-point star: the two long points breathe with the pulse
        long_r, thin = r * (1.00 + 0.10 * k), r * 0.22
        path = QPainterPath()
        path.moveTo(c.x(), c.y() - long_r)
        path.quadTo(c.x() + thin, c.y() - thin, c.x() + long_r, c.y())
        path.quadTo(c.x() + thin, c.y() + thin, c.x(), c.y() + long_r)
        path.quadTo(c.x() - thin, c.y() + thin, c.x() - long_r, c.y())
        path.quadTo(c.x() - thin, c.y() - thin, c.x(), c.y() - long_r)
        p.setBrush(qc(star, int(150 + 105 * k)))
        p.drawPath(path)


class PanelArea(QWidget):
    """The strip of the window that holds the player panels.

    Normally it is just the grid. With ONE controller the single panel must keep the
    size it has in the two-player view and sit exactly in the middle - a QGridLayout
    would stretch it across the whole width - so in that case it is positioned by hand
    (and re-positioned on every resize / reload).
    """

    def __init__(self, win):
        super().__init__(win)
        self.win = win
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._place_single()

    def _place_single(self):
        """Center the only panel, at the size it would have next to a second one."""
        pn = getattr(self.win, "panels", None)
        if not pn or len(pn) != 1:
            return
        pn = pn[0]
        # the width one panel gets in the two-player view: this area is already inside
        # the window margins, exactly like the grid, so two panels + the gap are the
        # reference - one panel is half of that, and it is centred in the same area.
        gap = self.grid.spacing()
        avail = self.width()
        one_w = max(240, int((avail - gap) / 2)) if avail > 320 else max(240, avail - 16)
        pn.setGeometry((self.width() - one_w) // 2, 0, one_w, self.height())
        pn.raise_()


class Panel(QFrame):
    def __init__(self, idx, win):
        super().__init__()
        self.idx, self.win = idx, win
        self.cfg = win.cfg["slots"][idx]
        self.wiz = None
        self.detecting = False
        self.compact = False
        v = QVBoxLayout(self)
        v.setContentsMargins(26, 18, 26, 18)
        v.setSpacing(10)
        self._v = v

        h = QHBoxLayout()
        h.setSpacing(16)
        self.ptitle = QLabel(); self.ptitle.setObjectName("ptitle")
        self.combo = QComboBox(); self.combo.setMinimumWidth(190)
        self.combo.currentIndexChanged.connect(self.pick_dev)
        # Two pads of the same model cannot be told apart by the driver, so the user
        # points at the right one: press this, press a button on the pad, done.
        self.detb = GButton(kind="ghost"); self.detb.clicked.connect(self.start_detect)
        h.addWidget(self.ptitle); h.addWidget(self.combo, 1); h.addWidget(self.detb, 0)
        v.addLayout(h)

        self.view = ControllerView(lambda: self.cfg["map"], win.cfg)
        self.apply_scale()
        self.view.bind_requested.connect(self.bind_one)
        self.view.clear_requested.connect(self.clear)
        self.view.info_changed.connect(self.on_info)
        v.addWidget(self.view, 1)

        self.info = QLabel(); self.info.setObjectName("info"); self.info.setAlignment(Qt.AlignCenter)
        self.info.setWordWrap(True)
        v.addWidget(self.info)
        self.raw = QLabel("..."); self.raw.setObjectName("raw")
        v.addWidget(self.raw)

        # The default map is detected automatically per pad, so the "bind all / reset" row
        # is not shown any more. The widgets (and all their methods) are kept intact.
        self.wizb = GButton(); self.wizb.clicked.connect(self.toggle_wizard)
        self.skip = GButton(); self.skip.clicked.connect(self.wizard_skip)
        self.rsb = GButton(kind="ghost"); self.rsb.clicked.connect(self.reset)
        for b in (self.wizb, self.skip, self.rsb):
            b.setParent(self)
            b.hide()
        self.retranslate()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h, c = self.width() - 1, self.height() - 1, 18
        poly = QPolygonF([QPointF(c, 0), QPointF(w, 0), QPointF(w, h - c), QPointF(w - c, h),
                          QPointF(0, h), QPointF(0, c)])
        pan = QColor(THEME["panel"])
        pan.setAlpha(225 if MODE == "dark" else 240)
        p.setBrush(pan)
        p.setPen(QPen(qc(THEME["accent"], 55), 1.2))
        p.drawPolygon(poly)
        p.setPen(QPen(QColor(THEME["accent"]), 2.6))
        p.drawLine(QPointF(c, 0), QPointF(c + 34, 0)); p.drawLine(QPointF(0, c), QPointF(0, c + 34))
        p.drawLine(QPointF(w - c - 34, h), QPointF(w - c, h)); p.drawLine(QPointF(w, h - c - 34), QPointF(w, h - c))

    def apply_scale(self):
        """Minimum sizes of the fixed pieces follow the responsive UI scale."""
        k = 0.72 if self.compact else 1.0
        self.combo.setMinimumWidth(int(190 * UI_SCALE * k))
        self.view.setMinimumSize(int(320 * UI_SCALE * k), int(250 * UI_SCALE * k))
        m = int((14 if self.compact else 26) * UI_SCALE)
        self._v.setContentsMargins(m, int((10 if self.compact else 18) * UI_SCALE), m,
                                   int((10 if self.compact else 18) * UI_SCALE))
        self._v.setSpacing(int((6 if self.compact else 10) * UI_SCALE))

    def set_compact(self, on):
        self.compact = bool(on)
        self.ptitle.setVisible(not self.compact or True)   # title stays, it names the player
        self.raw.setVisible(bool(self.win.cfg.get("monitor")) and not self.compact)
        self.apply_scale()
        self.updateGeometry()

    def retranslate(self):
        self.ptitle.setText(tr("player", self.idx + 1))
        if not self.cfg.get("enabled", True):
            self.info.setText(tr("empty"))
        self.detb.setText(tr("detect_wait") if self.detecting else tr("detect"))
        self.detb.updateGeometry()
        self.wizb.setText(tr("stopw") if self.wiz is not None else tr("bindall"))
        self.skip.setText(tr("skip"))
        self.rsb.setText(tr("reset"))
        self.raw.setVisible(bool(self.win.cfg.get("monitor")))
        self.set_devices(self.win.names)
        self.view.refresh_info()
        for b in (self.wizb, self.skip, self.rsb):
            b.updateGeometry()

    def on_info(self, text, waiting):
        self.info.setText(text)
        self.info.setProperty("wait", waiting)
        self.info.style().unpolish(self.info)
        self.info.style().polish(self.info)

    def start_detect(self):
        if self.detecting:                 # second click = cancel
            self.stop_detect()
            return
        if not self.win.engine.begin_detect():
            self.on_info(tr("detect_none"), False)
            return
        self.detecting = True
        self.detb.setText(tr("detect_wait"))
        self.detb.updateGeometry()
        self.on_info(tr("detect_hint"), True)

    def stop_detect(self):
        self.detecting = False
        self.win.engine.cancel_detect()
        self.detb.setText(tr("detect"))
        self.detb.updateGeometry()
        self.on_info("", False)

    def detected(self, i):
        """The engine saw a button on pad #i - that is THIS player's pad."""
        if not self.detecting:
            return
        self.detecting = False
        self.detb.setText(tr("detect"))
        self.detb.updateGeometry()
        if self.win.engine.bind_slot_to_index(self.idx, i):
            self.win.save()
            # the order is what numbers the lists, so it has to be refreshed *before*
            # the panels rebuild theirs
            self.win.refresh_pad_order()
            self.win.on_devices(self.win.names)
            self.win.check_same()
            # if this pad belonged to somebody else, that player was moved to a free
            # pad - tell him, whichever of the (up to four) panels he is
            for other in self.win.panels:
                if other is not self:
                    other.on_info("", False)
            self.on_info(tr("detect_ok", self.idx + 1), False)
        else:
            self.on_info(tr("detect_none"), False)

    def pick_dev(self, i):
        """The user chose an entry from the list: bind this player to THAT pad.

        `i` is a position in the list as the user sees it, so it has to be translated
        through the same display order the list was built from - using it as a raw
        device index would grab whichever pad happens to sit at that position.
        """
        if i < 0:
            return
        order = getattr(self, "_order", None) or []
        if i < len(order):
            src = order[i]
        elif not order and i < len(self.win.engine.joys_keys):
            src = i
        else:
            return
        eng = self.win.engine
        if not (0 <= src < len(eng.joys_keys)):
            return
        key = eng.joys_keys[src]
        sl = eng.slots[self.idx]
        if sl.joy_want == key and sl.joy is eng.joys[src]:
            return                                   # already there, nothing to do
        if not eng.bind_slot_to_index(self.idx, src):
            return
        self.win.save()
        self.win.refresh_pad_order()
        self.win.on_devices(self.win.names)
        self.win.check_same()

    def set_devices(self, names):
        """Show the pads in the app's own numbering: the pad of PLAYER 1 is #1, the pad
        of PLAYER 2 is #2, and anything else follows.

        The driver's own numbering is deliberately not used: both pads of one USB
        receiver are the same model, so the driver may list them either way. Numbering
        them by "which player owns it" is the only numbering that always matches what
        the user sees on screen.
        """
        order = list(getattr(self.win, "pad_order", []) or [])
        if not order and names:
            order = list(range(len(names)))
        self._order = order
        eng = self.win.engine
        own = -1
        if self.idx < len(eng.slots) and eng.slots[self.idx].joy_key:
            own = eng.pad_index_of(eng.slots[self.idx].joy_key)     # what is really bound
        if own < 0 and self.cfg.get("pad_key"):
            own = eng.pad_index_of(self.cfg["pad_key"])
        if own < 0:
            own = self.cfg.get("device", -1)
        self.combo.blockSignals(True)
        self.combo.clear()
        if order:
            self.combo.addItems([f"#{k + 1}  {names[i]}" for k, i in enumerate(order)])
            self.combo.setCurrentIndex(order.index(own) if own in order else 0)
        else:
            self.combo.addItem(tr("nopad"))
            self.combo.setCurrentIndex(-1)
        self.combo.blockSignals(False)

    def reset(self):
        self.stop_wizard()
        sl = self.win.engine.slots[self.idx]
        sl.joy_want = None
        self.win.engine.refresh = True
        self.cfg["map"] = copy.deepcopy(DEFAULT_MAP)
        self.win.save()
        self.view.refresh_info()

    def clear(self, key):
        keys = {"LSTICK": ["LX", "LY", "L3"], "RSTICK": ["RX", "RY", "R3"]}.get(key, [key])
        for k in keys:
            self.cfg["map"][k] = None
        self.win.save()
        self.view.refresh_info()
        self.view.update()

    # ---- binding
    def start_learn(self, key):
        self.view.set_waiting(key, prompt_for(key))
        self.win.engine.begin_learn(self.idx, key)

    def end_learn(self):
        self.view.set_waiting(None)
        self.win.engine.cancel_learn(self.idx)

    def bind_one(self, key):
        self.stop_wizard()
        self.start_learn(key)

    def on_learned(self, key, b):
        self.cfg["map"][key] = b
        self.win.save()
        self.view.set_waiting(None)
        if self.wiz is not None:
            QTimer.singleShot(450, self.wizard_next)

    def toggle_wizard(self):
        if self.wiz is not None:
            self.stop_wizard()
            return
        self.wiz = -1
        self.wizb.setText(tr("stopw"))
        self.skip.show()
        self.wizard_next()

    def wizard_next(self):
        if self.wiz is None:
            return
        self.wiz += 1
        if self.wiz >= len(TARGETS):
            self.stop_wizard()
            return
        self.start_learn(TARGETS[self.wiz][0])

    def wizard_skip(self):
        self.end_learn()
        self.wizard_next()

    def stop_wizard(self):
        self.wiz = None
        self.end_learn()
        self.wizb.setText(tr("bindall"))
        self.skip.hide()


# ------------------------------------------------------------------ settings drawer
class Scrim(QWidget):
    def __init__(self, win):
        super().__init__(win)
        self.setObjectName("drawer")
        self.win = win

    def paintEvent(self, e):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(0, 0, 0, 130 if MODE == "dark" else 90))

    def mousePressEvent(self, e):
        self.win.close_settings()


class FadeEdge(QWidget):
    """A soft shadow along the lower edge of the scrolling settings list.

    The list is long, so its last row is usually cut in half by the bottom edge of the
    frame; the fade makes that read as "there is more below" instead of as a glitch."""

    def paintEvent(self, e):
        p = QPainter(self)
        base = QColor(mix(THEME["panel"], THEME["bg"], 0.86))
        top, bot = QColor(base), QColor(base)
        top.setAlpha(0)
        bot.setAlpha(185)        # a hint, not a blackout: the cut row stays readable
        g = QLinearGradient(QPointF(0, 0), QPointF(0, self.height()))
        g.setColorAt(0.0, top)
        g.setColorAt(1.0, bot)
        p.fillRect(self.rect(), QBrush(g))


class Drawer(QFrame):
    EDGE_STYLES = ["comet", "twin", "chase", "breathe", "rainbow"]
    BAR_EFFECTS = ["rainbow", "cycle", "breathe", "chase", "static"]

    def __init__(self, win):
        super().__init__(win)
        self.win = win
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        head = QWidget()
        hl = QHBoxLayout(head)
        hl.setContentsMargins(16, 6, 10, 3)
        self.title = QLabel(); self.title.setObjectName("h1")
        self.closeb = GButton("", "ghost")
        self.closeb.glyph = "close"
        self.closeb.clicked.connect(win.close_settings)
        hl.addWidget(self.title, 1); hl.addWidget(self.closeb)
        v.addWidget(head)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        v.addWidget(self.scroll, 1)
        self.fade = FadeEdge(self)
        self.fade.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.scroll.verticalScrollBar().valueChanged.connect(self._place_fade)
        foot = QWidget()
        fl = QVBoxLayout(foot)
        fl.setContentsMargins(16, 6, 16, 10)
        self.glow = GlowBox()
        fl.addWidget(self.glow)
        self.credit = CreditNote()
        fl.addWidget(self.credit)
        v.addWidget(foot)
        self.build()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        QTimer.singleShot(0, self._place_fade)   # after the layouts have settled

    def _place_fade(self):
        """Sit exactly on the lower edge of the scrolling list, and only while there is
        something left to scroll to."""
        f, sa = getattr(self, "fade", None), getattr(self, "scroll", None)
        if f is None or sa is None:
            return
        h = int(22 * UI_SCALE)
        f.setGeometry(1, sa.y() + sa.height() - h, max(0, self.width() - 2), h)
        f.setVisible(sa.verticalScrollBar().value() < sa.verticalScrollBar().maximum())
        f.raise_()

    def paintEvent(self, e):
        p = QPainter(self)
        c = QColor(mix(THEME["panel"], THEME["bg"], 0.86))
        c.setAlpha(250)
        p.fillRect(self.rect(), c)
        p.setPen(QPen(QColor(THEME["accent"]), 2))
        x = 0 if LANG == "fa" else self.width() - 1
        p.drawLine(x, 0, x, self.height())

    # ---- builders
    def _sect(self, lay, key, widget=None):
        """Section header. `widget` (e.g. an On/Off checkbox) sits on the same line,
        which keeps the panel compact."""
        self._flush()
        if getattr(self, "_sects", 0):
            lay.addSpacing(4)
            sep = QFrame(); sep.setObjectName("sep"); sep.setFixedHeight(1)
            sep.setFrameShape(QFrame.Shape.NoFrame)
            lay.addWidget(sep)
            lay.addSpacing(1)
        self._sects = getattr(self, "_sects", 0) + 1
        row = QHBoxLayout(); row.setSpacing(8)
        lb = QLabel(tr(key)); lb.setObjectName("sect"); lb.setToolTip(tr(key))
        if widget is None:
            row.addWidget(lb, 1)
        elif isinstance(widget, QCheckBox) or getattr(widget, "glyph", None):
            # On/Off switch sits at the far end of the header line, the title at the other
            row.addWidget(lb, 1); row.addWidget(widget, 0)
        else:
            # a real control (mode segment, language combo) fills the header line
            row.addWidget(lb, 0); row.addWidget(widget, 1)
        lay.addLayout(row)

    def _row(self, lay, text, widget):
        """One setting line: a label column and a control that fills the rest of the
        line, so no dead space is left between a label and its control."""
        h = QHBoxLayout()
        h.setSpacing(8)
        lb = text if isinstance(text, QWidget) else QLabel(text)
        if isinstance(lb, QLabel):
            lb.setObjectName("rowlbl")
            lb.setWordWrap(True)
            self._pend.append((lb, text))
        h.addWidget(lb, 0)
        h.addWidget(widget, 1)
        lay.addLayout(h)

    def _flush(self, dw=None):
        """Size the label column of the section that just ended: exactly as wide as its
        longest label. A label is never allowed to wrap - one that does makes the row
        two lines tall, so the line either gets the room it needs or the text is cut
        with an ellipsis (the tooltip still shows it in full)."""
        rows, self._pend = getattr(self, "_pend", []), []
        if not rows:
            return
        need = 0
        for lb, text in rows:
            lb.ensurePolished()
            need = max(need, lb.fontMetrics().horizontalAdvance(text))
        lw = int(need + 6)
        for lb, text in rows:
            # ... and if the drawer is too narrow for that, the label gives way: it is
            # shortened here instead of being wrapped by Qt into a second line
            lb.setWordWrap(False)
            if dw:
                room = int(dw * 0.52)
                if lw > room:
                    lb.setText(lb.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight,
                                                           room - 2))
            lb.setFixedWidth(lw)
            lb.setToolTip(text)

    def _slider(self, lo, hi, val, cb, fmt="{}%"):
        box = QWidget()
        h = QHBoxLayout(box)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(8)
        s = HudSlider()
        s.setRange(lo, hi); s.setValue(int(val))
        s.setMinimumHeight(16)
        lb = QLabel(dig(fmt.format(int(val)))); lb.setObjectName("val")
        lb.setFixedWidth(int(58 * UI_SCALE)); lb.setAlignment(Qt.AlignmentFlag.AlignCenter)

        def ch(x):
            lb.setText(dig(fmt.format(x)))
            cb(x)
        s.valueChanged.connect(ch)
        h.addWidget(s, 1); h.addWidget(lb, 0)
        return box

    def _swatch(self, color, cb):
        return ColorSwatch(color, cb)

    def build(self):
        old = self.scroll.takeWidget()
        if old is not None:
            old.deleteLater()
        w, cfg = self.win, self.win.cfg
        self.title.setText(tr("set_title"))
        self.glow.retranslate()
        self.credit.retranslate()
        inner = QWidget(); inner.setObjectName("sc")
        v = QVBoxLayout(inner)
        v.setContentsMargins(16, 0, 16, 8)
        v.setSpacing(5)
        self._sects = 0
        self._pend = []

        # ---- appearance
        mb = GButton("", "ghost")
        mb.glyph = "moon" if MODE == "dark" else "sun"
        mb.setToolTip("حالت روشن / تیره" if LANG == "fa" else "Light / dark mode")
        mb.clicked.connect(lambda _=False: w.switch_mode("light" if MODE == "dark" else "dark"))
        self._sect(v, "sec_appearance", mb)

        # The theme presets are not chosen here any more: they are the coloured circles
        # right under the START EMULATION button (always in reach). The colour wheel at
        # the end of that row switches to custom colours and opens this panel - the five
        # colour rows below only appear while such a custom theme is in use; with a
        # ready-made preset selected they stay out of the way.
        custom = current_preset(cfg) == "custom"
        if custom:
            for key in ("bg", "panel", "accent", "text", "glow"):
                self._row(v, tr("c_" + key), self._swatch(
                    THEME[key], lambda _=False, k=key: self.pick_theme_color(k)))

        dots = QHBoxLayout(); dots.setSpacing(0)
        lb = QLabel(tr("pad_color")); lb.setObjectName("rowlbl")
        cur = cfg["pad_color"].lower()
        items = []
        for col in PAD_COLORS:
            d = ColorDot(col, cur == col)
            d.clicked.connect(lambda _=False, c=col: w.set_pad_color(c))
            items.append(d)
        cb = GButton(tr("pc_custom"), "ghost")
        cb.clicked.connect(self.pick_pad_color)
        items.append(cb)
        # the label shares the line with the dots when it fits, otherwise it goes above
        lb.ensurePolished()
        dw = self.win._drawer_w() if hasattr(self.win, "_drawer_w") else self.width()
        need = lb.fontMetrics().horizontalAdvance(tr("pad_color")) + 20 \
            + len(PAD_COLORS) * int(24 * UI_SCALE) + cb.sizeHint().width()
        if need <= dw - 40:
            dots.addWidget(lb, 0)
        else:
            v.addWidget(lb)
        for it in items:                      # spread over the whole line, no leftover hole
            dots.addStretch(1); dots.addWidget(it, 0)
        v.addLayout(dots)

        # ---- edge light
        ed = cfg["edge"]
        c1 = QCheckBox(tr("on")); c1.setChecked(ed["on"])
        c1.toggled.connect(lambda x: self.set_opt("edge", "on", x))
        self._sect(v, "sec_edge", c1)
        st = QComboBox()
        st.addItems([tr("es_" + s) for s in self.EDGE_STYLES])
        st.setCurrentIndex(self.EDGE_STYLES.index(ed["style"]) if ed["style"] in self.EDGE_STYLES else 0)
        st.currentIndexChanged.connect(lambda i: self.set_opt("edge", "style", self.EDGE_STYLES[i]))
        self._row(v, tr("edge_style"), st)
        self._row(v, tr("edge_color"), self._swatch(ed["color"], lambda: self.pick_opt_color("edge")))
        self._row(v, tr("speed"), self._slider(10, 100, ed["speed"], lambda x: self.set_opt("edge", "speed", x)))
        self._row(v, tr("thickness"), self._slider(3, 20, ed["width"], lambda x: self.set_opt("edge", "width", x), "{}"))

        # ---- ARGB bar
        br = cfg["bar"]
        c2 = QCheckBox(tr("on")); c2.setChecked(br["on"])
        c2.toggled.connect(lambda x: self.set_opt("bar", "on", x))
        self._sect(v, "sec_bar", c2)
        ef = QComboBox()
        ef.addItems([tr("be_" + s) for s in self.BAR_EFFECTS])
        ef.setCurrentIndex(self.BAR_EFFECTS.index(br["effect"]) if br["effect"] in self.BAR_EFFECTS else 0)
        ef.currentIndexChanged.connect(lambda i: self.set_opt("bar", "effect", self.BAR_EFFECTS[i]))
        self._row(v, tr("effect"), ef)
        self._row(v, tr("bar_color"), self._swatch(br["color"], lambda: self.pick_opt_color("bar")))
        self._row(v, tr("speed"), self._slider(10, 100, br["speed"], lambda x: self.set_opt("bar", "speed", x)))
        self._row(v, tr("brightness"), self._slider(10, 100, br["brightness"],
                                                    lambda x: self.set_opt("bar", "brightness", x)))
        ps = QComboBox()
        ps.addItems([tr("pos_top"), tr("pos_bottom")])
        ps.setCurrentIndex(0 if br["pos"] == "top" else 1)
        ps.currentIndexChanged.connect(lambda i: self.set_opt("bar", "pos", "top" if i == 0 else "bottom"))
        self._row(v, tr("position"), ps)

        # ---- language
        lg = QComboBox()
        lg.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        lg.setMinimumContentsLength(6)      # English / فارسی / ... never squeezed away
        lg.addItems(["English", "فارسی"])
        lg.setCurrentIndex(1 if LANG == "fa" else 0)
        lg.currentIndexChanged.connect(lambda i: w.set_lang("fa" if i == 1 else "en"))
        self._sect(v, "sec_lang", lg)

        # ---- players
        # the number of controllers is NOT here any more: it sits in the middle of the
        # top bar of the window (always visible, even with the settings closed)
        n = len(cfg["slots"])
        self._sect(v, "sec_players")
        for i in range(n):
            sl = cfg["slots"][i]
            self._row(v, tr("player", i + 1),
                      self._slider(0, 30, int(sl["deadzone"] * 100),
                                   lambda x, ii=i: w.set_deadzone(ii, x)))
        groups = []
        if n >= 2:     # swapping needs two players
            groups.append(((tr("swap"), w.swap_players), (tr("refresh"), w.rescan)))
        else:
            groups.append(((tr("refresh"), w.rescan),))
        groups.append(((tr("driver_btn"), w.install_driver),))
        for group in groups:
            row = QHBoxLayout(); row.setSpacing(8)
            for text, fn in group:
                bt = GButton(text); bt.clicked.connect(fn)
                row.addWidget(bt, 1)
            v.addLayout(row)

        # ---- display
        self._sect(v, "sec_display")
        for key, txt in (("show_labels", "show_labels"), ("slashes", "show_slashes"), ("monitor", "show_monitor")):
            ck = QCheckBox(tr(txt)); ck.setChecked(bool(cfg.get(key)))
            ck.toggled.connect(lambda x, k=key: w.set_flag(k, x))
            v.addWidget(ck)

        # ---- tips
        self._sect(v, "sec_tips")
        tp = QLabel(rtl_lines(tr("tips"))); tp.setObjectName("tips"); tp.setWordWrap(True)
        tp.setTextFormat(Qt.TextFormat.PlainText)   # the steps are separated by real
        # the steps read in the direction of their own language: right-aligned in
        # Persian, left-aligned in English (never centred, never mismatched). The base
        # direction of the block is pinned too, so the "1." of a step lands on the same
        # side the sentence starts from instead of jumping to the far edge.
        # NOTE: AlignAbsolute is needed on purpose. Without it Qt mirrors Left/Right
        # in a right-to-left widget, so "AlignRight" would land on the visual LEFT.
        if LANG == "fa":
            tp.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
            tp.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop
                            | Qt.AlignmentFlag.AlignAbsolute)
        else:
            tp.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
            tp.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop
                            | Qt.AlignmentFlag.AlignAbsolute)

        v.addWidget(tp)
        v.addStretch(1)
        # the width the drawer really needs: the inner margins (16 + 16) plus the widest
        # line. The rows are NOT wrapped, so this is the true content width and the
        # drawer can be made as slim as it - and never slimmer.
        self._flush(dw=getattr(self.win, "_drawer_need", 0) or self.win.width())
        self.scroll.setWidget(inner)
        need = int(inner.minimumSizeHint().width()) + 24
        need = min(need, int(self.win.width() * 0.62))
        if need != getattr(self.win, "_drawer_need", 0):
            self.win._drawer_need = need
            QTimer.singleShot(0, self.win._relayout_drawer)
        QTimer.singleShot(0, self._place_fade)

    # ---- callbacks
    def set_opt(self, grp, key, val):
        self.win.cfg[grp][key] = val
        self.win.save()
        self.win.refresh_visuals()

    def pick_opt_color(self, grp):
        c = pick_color(QColor(self.win.cfg[grp]["color"]), self, tr("edge_color"))
        if c is not None:
            self.win.cfg[grp]["color"] = c.name()
            self.win.save()
            self.win.refresh_visuals()
            self.build()

    def set_custom(self):
        """Switch to custom colours (same as the colour wheel under START EMULATION)."""
        self.win.apply_custom()

    def pick_theme_color(self, key):
        c = pick_color(QColor(THEME[key]), self, tr("c_" + key))
        if c is not None:
            THEME[key] = c.name()
            self.win.cfg["preset"] = "custom"
            self.win.theme_changed()
            self.build()

    def pick_pad_color(self):
        c = pick_color(QColor(self.win.cfg["pad_color"]), self, tr("pad_color"))
        if c is not None:
            self.win.set_pad_color(c.name())


class ElideLabel(QLabel):
    """QLabel that paints an ellipsis instead of a hard cut when its text does not fit.
    Its size hints are computed from the FULL text, so the layout still reserves the
    room the text really needs; only the painted string gets shortened."""
    def __init__(self, text="", parent=None):
        super().__init__(parent)
        self._full = ""
        self.setText(text)

    def setText(self, text):
        self._full = text or ""
        self._refresh()

    def text(self):
        return getattr(self, "_full", "")

    def sizeHint(self):
        fm = self.fontMetrics()
        m = self.contentsMargins()
        return QSize(fm.horizontalAdvance(getattr(self, "_full", "")) + m.left() + m.right(),
                     fm.height() + m.top() + m.bottom())

    def minimumSizeHint(self):
        return QSize(1, self.sizeHint().height())

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._refresh()

    def _refresh(self):
        full = getattr(self, "_full", "")
        w = self.contentsRect().width()
        if w <= 0:
            QLabel.setText(self, full)
            return
        el = self.fontMetrics().elidedText(full, Qt.TextElideMode.ElideRight, w)
        if QLabel.text(self) != el:
            QLabel.setText(self, el)


class TitleLabel(QLabel):
    """The app title. Its height always follows the *actual* metrics of the (stylesheet)
    font plus padding, so a DPI-scaled or differently-hinted font can never have its
    descenders clipped by the label rect."""
    def sizeHint(self):
        s = super().sizeHint()
        return QSize(s.width(), max(s.height(), self.fontMetrics().height() + 12))
    def minimumSizeHint(self):
        # the title keeps its full width (never squeezed -> no clipped last glyph)
        # and its height follows the real font metrics (never clipped descenders)
        s = super().minimumSizeHint()
        return QSize(s.width(), max(s.height(), self.fontMetrics().height() + 12))


# ------------------------------------------------------------------ main window
class Window(Backdrop):
    def __init__(self, cfg):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.resize(1240, 800)
        n0 = len(cfg["slots"])
        self.setMinimumSize(980, 660) if n0 <= 2 else self.setMinimumSize(1100, 720)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.cfg = cfg
        Backdrop.show_slashes = cfg["slashes"]
        self.names = []
        self._status = ("idle", "", False)
        self.drawer_open = False
        self.engine = Engine(cfg["slots"])
        self.pad_order = []
        self.engine.set_saved_pads([sl.get("pad_key") for sl in cfg["slots"]])
        self._set_icon()

        root = QVBoxLayout(self)
        root.setContentsMargins(32, 24, 32, 24)
        root.setSpacing(16)
        self._root = root

        head = QHBoxLayout()
        head.setSpacing(12)
        self._head = head
        self.gear = GButton("", "normal")
        self.gear.glyph = "menu"
        self.gear.clicked.connect(self.open_settings)
        head.addWidget(self.gear)
        self.logo = LogoWidget(48)
        head.addWidget(self.logo)
        tl = QVBoxLayout(); tl.setSpacing(0)
        self.t = TitleLabel(APP_NAME); self.t.setObjectName("title")
        self.t.setContentsMargins(6, 3, 6, 5)   # breathing room: no clipped glyph or descender
        self.t.setMinimumWidth(int(60 * UI_SCALE))   # may shrink: the status line keeps the room
        tl.addWidget(self.t)
        head.addLayout(tl)
        head.addStretch(1)
        # ---- number of controllers: in the middle of the top bar, always in reach
        self.count_bar = QWidget()
        cb = QHBoxLayout(self.count_bar)
        cb.setContentsMargins(0, 0, 0, 0)
        cb.setSpacing(6)
        self.count_lbl = QLabel(); self.count_lbl.setObjectName("rowlbl")
        self.count_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        cb.addWidget(self.count_lbl, 0)
        self.count_btns = []
        # a thin separator between the label and the numbers, so the group reads as one
        # control ("CONTROLLERS | 1 2 3 4") instead of five loose buttons
        cb.addSpacing(2)
        for k in range(MIN_SLOTS, MAX_SLOTS + 1):
            bt = GButton(str(k))
            bt.setCheckable(True)
            bt.set_on(k == len(cfg["slots"]))
            bt.clicked.connect(lambda _=False, kk=k: self.set_player_count(kk))
            cb.addWidget(bt, 0)
            self.count_btns.append(bt)
        head.addWidget(self.count_bar, 0)
        head.addStretch(1)
        self.led = Led()
        self.stat = ElideLabel(); self.stat.setObjectName("status")
        self.go = GButton(kind="primary"); self.go.clicked.connect(self.toggle)
        # never narrower than the theme row under it, so the two form one clean block
        # (the Persian label is shorter than the seven circles)
        self.go.min_w = lambda: theme_row_width(len(PRESETS) + 1)
        head.addWidget(self.led); head.addWidget(self.stat)
        head.addSpacing(8)
        head.addWidget(self.go)
        # ---- theme: a row of coloured circles right under START EMULATION (one per
        # preset + a colour wheel for custom colours). It is a slim second line of the
        # header, as wide as the button, so the main line keeps its height and alignment.
        top = QVBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(7)              # fine-tuned in _snug_theme_bar()
        self._top = top
        top.addLayout(head)
        sub = QHBoxLayout()
        sub.setContentsMargins(0, 0, 0, 0)
        sub.setSpacing(0)
        sub.addStretch(1)
        self.theme_bar = ThemeBar(self, self.go)
        sub.addWidget(self.theme_bar, 0)
        top.addLayout(sub)
        root.addLayout(top)

        self.warn = QLabel(); self.warn.setObjectName("warn"); self.warn.hide()
        self.warn.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(self.warn)

        # ---- player panels: one row for 2 players, a 2x2 grid for 4, and a single
        # panel that keeps its two-player size in the middle of the window
        self.pa = PanelArea(self)
        self.grid = self.pa.grid
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(22 if UI_SCALE < 1.3 else 24)
        self.panels = []
        self.build_panels()
        root.addWidget(self.pa, 1)

        # ---- footer hint: how to number the pads correctly. One line of small text,
        # with the button name highlighted, so it reads as a step and not as a warning.
        self.hint = QLabel(); self.hint.setObjectName("hint")
        self.hint.setWordWrap(True)
        self.hint.setTextFormat(Qt.TextFormat.RichText)
        self.hint.setOpenExternalLinks(False)
        self.hint.setContentsMargins(4, 0, 4, 0)
        root.addWidget(self.hint)

        self.scrim = Scrim(self); self.scrim.hide()
        self.drawer = Drawer(self); self.drawer.hide()

        # ---- responsive scale: the whole UI follows the window width
        self._scale_timer = QTimer(self)
        self._scale_timer.setSingleShot(True)
        self._scale_timer.setInterval(90)          # debounce: only after the drag settles
        self._scale_timer.timeout.connect(self._apply_scale)
        self._in_scale = False
        self._apply_scale(force=True)

        self.engine.live.connect(self.on_live)
        self.engine.learned.connect(self.on_learned)
        self.engine.status.connect(self.on_status)
        self.engine.devices.connect(self.on_devices)
        self.engine.pad_detected.connect(self.on_pad_detected)
        self.retranslate()
        self.engine.start()

        self.pulse = QTimer(self)
        self.pulse.timeout.connect(self.tick)
        self.pulse.start(40)

    def _set_icon(self):
        self.setWindowIcon(make_icon())

    def save(self, bump_count=False):
        """Write the config.

        `bump_count` marks the moment the USER changed the number of controllers: from
        then on a saved file exists, so the next start keeps that count instead of
        falling back to the one-controller first-run default.
        """
        if bump_count:
            self.cfg["count_set"] = True
        save_cfg(self.cfg)

    # ---- language / theme / options
    def build_panels(self):
        """(Re)create the player panels for the current number of players.

        Two players stay side by side exactly as before; four players get a 2x2 grid.
        """
        for pn in getattr(self, "panels", []):
            self.grid.removeWidget(pn)      # a single panel is not in the grid at all
            pn.setParent(None)
            pn.deleteLater()
        n = len(self.cfg["slots"])
        self.panels = [Panel(i, self) for i in range(n)]
        if n == 3:
            # player 1 gets the tall panel on one side, players 2 and 3 are stacked next
            # to it - the same height, so all three look equally big
            self.grid.addWidget(self.panels[0], 0, 0, 2, 1)
            self.grid.addWidget(self.panels[1], 0, 1)
            self.grid.addWidget(self.panels[2], 1, 1)
        elif n == 1:
            # one controller: the SAME panel, the same size as in the two-player view,
            # only in the middle of the window. It is not put in the grid at all - the
            # grid would stretch it to the whole width - it is placed by hand in
            # PanelArea._place_single() (also called on every resize).
            self.panels[0].setParent(self.pa)
            self.panels[0].show()
        else:
            for i, pn in enumerate(self.panels):
                if n == 4:      # 2 x 2
                    self.grid.addWidget(pn, i // 2, i % 2)
                else:           # 2: side by side, exactly as before
                    self.grid.addWidget(pn, 0, i)
        cols = 3 if n == 1 else 2
        for col in range(cols):
            self.grid.setColumnStretch(col, 1 if col < max(n, 2) else 0)
        for row in range(2):
            self.grid.setRowStretch(row, 1 if (n > 2 or row == 0) else 0)
        self.panels_compact(n > 1)
        if n == 1:
            self.pa._place_single()
        # The panels are children of the window and therefore are drawn ON TOP of
        # everything added before them - including the settings drawer, which then shows
        # through the half-transparent panels ("the menu fades out and goes under the
        # controllers"). Re-stacking here keeps the drawer above the panels no matter
        # how often the player area is rebuilt.
        self._stack_overlays()

    def _stack_overlays(self):
        """Keep the scrim and the settings drawer above the player panels."""
        for ov in (getattr(self, "scrim", None), getattr(self, "drawer", None)):
            if ov is not None:
                ov.raise_()

    def _restack_later(self):
        """Re-stack the overlays once Qt has finished the current layout pass."""
        QTimer.singleShot(0, self._stack_overlays)

    def panels_compact(self, compact):
        """With four panels on screen everything shrinks a little so the controllers
        still fit in one window."""
        for pn in self.panels:
            pn.set_compact(compact)
        self._restack_later()
        self.on_devices(self.names)
        self.check_same()

    def set_player_count(self, n):
        """Turn the 4-player mode on/off and rebuild the player area accordingly."""
        n = max(MIN_SLOTS, min(MAX_SLOTS, int(n)))
        if n == len(self.cfg["slots"]):
            return
        had_emulation = self.engine.emulate
        # `max_slots` is what is USED; the four slot configs stay in the file, so going
        # back to 2 and then to 4 again returns players 3 and 4 exactly as they were
        # (their pad, mapping and dead zone are not thrown away).
        parked = getattr(self, "_parked", {})   # slot number -> its own settings
        while len(self.cfg["slots"]) < n:
            i = len(self.cfg["slots"])
            # a player who was parked on the way down comes back exactly as he was -
            # keyed by his own slot number, so 4 -> 3 -> 1 -> 4 cannot shuffle players
            self.cfg["slots"].append(parked.get(i) or default_slot(i))
        if n < len(self.cfg["slots"]):
            parked = dict(parked)
            for i, sl in enumerate(self.cfg["slots"][n:], start=n):
                parked[i] = sl        # not thrown away, just parked
        self._parked = parked
        for sl in self.cfg["slots"][:n]:
            sl["enabled"] = True        # every player that is shown is a player in play
        self.engine.set_player_count(n, self.cfg["slots"])
        self.cfg["max_slots"] = n
        self.save(bump_count=True)
        # ... and only the used part is handed to the rest of the app
        self.cfg["slots"] = self.cfg["slots"][:n]
        self.build_panels()
        self.retranslate()
        if had_emulation:                 # keep the running state the user had
            self.engine.emulate = True
        if getattr(self, "drawer_open", False):
            self.drawer.build()
        self._relayout_drawer()
        self._stack_overlays()
        self._apply_scale(force=True)

    def sync_count_bar(self):
        """The top-bar switch follows the current number of players and the language."""
        if not hasattr(self, "count_btns"):
            return
        n = len(self.cfg["slots"])
        for k, bt in zip(range(MIN_SLOTS, MAX_SLOTS + 1), self.count_btns):
            bt.set_on(k == n)
            bt.setEnabled(k != n)          # the one in use reads as "selected"
            bt.setToolTip(tr("player", k))
            bt.setText(str(k))
            bt.updateGeometry()
            bt.update()
        self.count_lbl.setText(tr("controllers"))
        self.count_lbl.updateGeometry()
        self.count_bar.updateGeometry()
        self._fit_header()

    def retranslate(self):
        self.hint.setText(hint_html())
        self.t.setText(tr("app_name"))
        self.setWindowTitle(tr("app_name"))
        self.go.setText(tr("stop") if self.engine.emulate else tr("start"))
        self.go.set_on(self.engine.emulate)
        self.theme_bar.retranslate()
        self.render_status()
        self.check_same()
        self.sync_count_bar()
        for pn in self.panels:
            pn.retranslate()
        for b in self.findChildren(GButton):
            b.updateGeometry()
            b.update()
        self._fit_header()
        QTimer.singleShot(0, self.drawer.build)

    def set_lang(self, code):
        global LANG
        LANG = code
        self.cfg["lang"] = code
        self.save()
        app = QApplication.instance()
        app.setLayoutDirection(Qt.RightToLeft if code == "fa" else Qt.LeftToRight)
        app.setFont(ui_font("body", SZ["body"]))
        app.setStyleSheet(make_qss())
        self.retranslate()
        if self.drawer_open:
            self.drawer.resize(self._drawer_w(), self.height())
            self.drawer.move(self._drawer_on())

    def switch_mode(self, m):
        set_mode(m)
        self.cfg["mode"] = m
        self.theme_changed()
        QTimer.singleShot(0, self.drawer.build)

    def pick_theme(self, name):
        """A circle of the theme row under START EMULATION was clicked."""
        if name == "custom":
            self.apply_custom()
        elif name in PRESETS and name != current_preset(self.cfg):
            self.apply_preset(name)

    def apply_preset(self, name):
        if current_preset(self.cfg) == "custom":
            # leaving the user's own colours: keep them aside instead of losing them,
            # so the colour wheel brings them back exactly as they were
            self.cfg["custom_themes"] = copy.deepcopy(STORE)
        a, g = PRESETS[name]
        STORE["dark"] = palette(a, g, "dark")
        STORE["light"] = palette(a, g, "light")
        set_mode(MODE)
        self.cfg["preset"] = name
        self.theme_changed()
        QTimer.singleShot(0, self.drawer.build)

    def apply_custom(self):
        """The colour wheel: switch to the user's own colours and open the settings
        panel, where the colour rows (background, panels, buttons ...) are shown."""
        if current_preset(self.cfg) != "custom":
            saved = self.cfg.get("custom_themes")
            if isinstance(saved, dict) and all(isinstance(saved.get(m), dict) for m in ("dark", "light")):
                for m in ("dark", "light"):
                    pal = dict(STORE[m])
                    pal.update({k: v for k, v in saved[m].items() if k in pal})
                    STORE[m] = pal
                set_mode(MODE)
            # with nothing saved yet, the colours on screen are the starting point
            self.cfg["preset"] = "custom"
            self.theme_changed()
            QTimer.singleShot(0, self.drawer.build)
        if not self.drawer_open:
            self.open_settings()

    def theme_changed(self):
        self.save()
        QApplication.instance().setStyleSheet(make_qss())
        self._set_icon()          # window/taskbar icon follows the theme too
        self.hint.setText(hint_html())   # its highlighted words carry the theme colour
        self.refresh_visuals()

    def set_pad_color(self, col):
        self.cfg["pad_color"] = col
        self.save()
        self.refresh_visuals()
        QTimer.singleShot(0, self.drawer.build)

    def set_flag(self, key, val):
        self.cfg[key] = val
        if key == "slashes":
            Backdrop.show_slashes = val
        self.save()
        self.refresh_visuals()
        for pn in self.panels:
            pn.raw.setVisible(bool(self.cfg.get("monitor")))

    def set_slot_enabled(self, i, v, box=None):
        """Switch one player on/off. At least one player always stays on: a window with
        every player off looks like a dead app, and that is never what the user meant."""
        if not v and not any(sl["enabled"] for k, sl in enumerate(self.cfg["slots"]) if k != i):
            if box is not None:                 # put the tick back, without a new signal
                box.blockSignals(True)
                box.setChecked(True)
                box.blockSignals(False)
            return
        self.cfg["slots"][i]["enabled"] = v
        self.save()
        self.check_same()

    def set_deadzone(self, i, v):
        self.cfg["slots"][i]["deadzone"] = v / 100.0
        self.save()

    def refresh_visuals(self):
        self.update()
        self.led.update()
        if hasattr(self, "logo"):
            self.logo.update()
        if hasattr(self, "theme_bar"):
            self.theme_bar.sync()
        for pn in self.panels:
            pn.update()
            pn.view.update()
        self.drawer.update()
        self.drawer.glow.update()

    # ---- settings drawer
    def _drawer_w(self):
        # a slimmer panel than before (it only has to hold one label + one control per
        # line); it never gets narrower than what its content really needs.
        w = max(340, min(int(392 * UI_SCALE), int(self.width() * 0.32)))
        return max(w, int(getattr(self, "_drawer_need", 0)))

    def _relayout_drawer(self):
        """The panel follows the width its content really needs (fonts differ per machine)."""
        if getattr(self, "drawer_open", False):
            self.drawer.resize(self._drawer_w(), self.height())
            self.drawer.move(self._drawer_on())

    def _drawer_on(self):
        w = self._drawer_w()
        return QPoint(self.width() - w, 0) if LANG == "fa" else QPoint(0, 0)

    def _drawer_off(self):
        w = self._drawer_w()
        return QPoint(self.width(), 0) if LANG == "fa" else QPoint(-w, 0)

    def _anim_drawer(self, opening):
        self.drawer.resize(self._drawer_w(), self.height())
        if opening:
            self.drawer.move(self._drawer_off())
            self.scrim.setGeometry(self.rect())
            self.scrim.show(); self.scrim.raise_()
            self.drawer.show(); self.drawer.raise_()
            a0, a1 = self._drawer_off(), self._drawer_on()
        else:
            a0, a1 = self.drawer.pos(), self._drawer_off()
        anim = QPropertyAnimation(self.drawer, b"pos", self)
        anim.setDuration(280)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.setStartValue(a0)
        anim.setEndValue(a1)
        if not opening:
            anim.finished.connect(self._after_close)
        self._anim = anim
        anim.start()

    def _after_close(self):
        if not self.drawer_open:
            self.drawer.hide()
            self.scrim.hide()

    def open_settings(self):
        if self.drawer_open:
            self.close_settings()
            return
        self.drawer_open = True
        self._anim_drawer(True)

    def close_settings(self):
        if not self.drawer_open:
            return
        self.drawer_open = False
        self._anim_drawer(False)

    def _scale_for(self, w):
        """UI factor for a window width. 1240px is the design width: below it the whole
        interface shrinks (min window 980px -> 0.80), above it it grows a little."""
        if w <= 1240:
            s = max(0.74, w / 1240.0)
        else:
            s = min(1.15, 1.0 + (w - 1240) / 1240.0 * 0.30)
        return round(s / 0.02) * 0.02          # quantised -> few stylesheet rebuilds

    def _apply_scale(self, force=False):
        """Re-render the UI at the scale that matches the current window width."""
        s = self._scale_for(self.width())
        if not force and abs(s - UI_SCALE) < 1e-6:
            return
        if self._in_scale:
            return
        self._in_scale = True
        try:
            set_ui_scale(s)
            QApplication.instance().setStyleSheet(make_qss())
            # fixed-size pieces follow the scale
            self.logo.setFixedSize(int(48 * s), int(48 * s))
            self.t.setMinimumWidth(int(60 * s))
            self.count_lbl.setFont(ui_font("body", SZ["body"] - 2))
            # the header's own margins/spacing shrink with the UI, so a 980px window
            # still has room for the full title (it used to be squeezed by a few px)
            self._root.setContentsMargins(int(32 * s), int(24 * s), int(32 * s), int(24 * s))
            self._head.setSpacing(max(6, int(12 * s)))
            self.theme_bar.apply_scale()
            self._snug_theme_bar()
            for pn in self.panels:
                pn.apply_scale()
            self._fit_header()
            self.drawer.build()          # sliders / swatches are rebuilt at the new size
            self._relayout_drawer()
            self.update()
        finally:
            self._in_scale = False

    def _snug_theme_bar(self):
        """The theme circles keep the same small gap under START EMULATION in both
        languages. The header line can be taller than the button (the Persian title font
        is) and the button sits centred in it, so the spacing above the circles takes
        that extra room off again - they never drift away from their button."""
        if not hasattr(self, "_top") or not hasattr(self, "go"):
            return
        want = max(4, int(round(7 * UI_SCALE)))
        extra = max(0, self._head.geometry().bottom() - self.go.geometry().bottom())
        sp = max(0, want - extra)
        if self._top.spacing() != sp:
            self._top.setSpacing(sp)

    def _fit_header(self):
        """Narrow windows: the app title always keeps its full width (it must never be
        cut), while the status line only gets the room that is left and ellipsises
        instead of being hard-clipped mid-word."""
        if not hasattr(self, "stat"):
            return
        cbw = self.count_bar.sizeHint().width() if hasattr(self, "count_bar") else 0
        fixed = (self.gear.sizeHint().width() + self.logo.width() + self.t.sizeHint().width()
                 + self.led.width() + self.go.sizeHint().width() + cbw
                 + self._head.spacing() * 8 + 8
                 + self._root.contentsMargins().left() + self._root.contentsMargins().right())
        room = max(int(90 * UI_SCALE), self.width() - fixed)
        self.stat.setMinimumWidth(int(90 * UI_SCALE))
        self.stat.setMaximumWidth(room)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._fit_header()
        if hasattr(self, "_scale_timer"):
            self._scale_timer.start()      # re-scale once the resize settles
        if not hasattr(self, "drawer"):
            return
        self.scrim.setGeometry(self.rect())
        if self.drawer_open:
            self.drawer.resize(self._drawer_w(), self.height())
            self.drawer.move(self._drawer_on())

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape and self.drawer_open:
            self.close_settings()
            return
        super().keyPressEvent(e)

    # ---- ARGB light bar (drawn over the window background)
    def paintEvent(self, e):
        Backdrop.paintEvent(self, e)
        b = self.cfg.get("bar", {})
        if not b.get("on", True):
            return
        p = QPainter(self)
        w, h = self.width(), self.height()
        n, th = 120, 5
        sw = w / n
        top = b.get("pos", "top") == "top"
        y = 0 if top else h - th
        t = time.time() * 0.3 * (b.get("speed", 50) / 50.0)
        br = b.get("brightness", 80) / 100.0
        base = QColor(b.get("color", "#7CFF00"))
        eff = b.get("effect", "rainbow")
        for i in range(n):
            f = i / n
            if eff == "rainbow":
                c = QColor.fromHsvF((f + t) % 1.0, 0.95, br)
            elif eff == "cycle":
                c = QColor.fromHsvF(t % 1.0, 0.95, br)
            elif eff == "breathe":
                k = (0.25 + 0.75 * (0.5 + 0.5 * math.sin(t * 12.566))) * br
                c = QColor(int(base.red() * k), int(base.green() * k), int(base.blue() * k))
            elif eff == "chase":
                d = (f - (t * 1.5) % 1.0) % 1.0
                k = max(0.0, 1.0 - d * 6.0) if d < 1 / 6 else 0.0
                k = max(k, 0.10) * br
                c = QColor(int(base.red() * k), int(base.green() * k), int(base.blue() * k))
            else:
                c = QColor(int(base.red() * br), int(base.green() * br), int(base.blue() * br))
            x = i * sw
            p.fillRect(QRectF(x, y, sw + 1, th), c)
            for gh, ga in ((th + 8, 50), (th + 18, 22)):
                gc = QColor(c)
                gc.setAlpha(ga)
                gy = y + th if top else y - (gh - th)
                p.fillRect(QRectF(x, gy, sw + 1, gh - th), gc)

    # ---- slots
    def tick(self):
        self.led.phase += 0.2
        self.led.update()
        for pn in self.panels:
            pn.view.phase += 0.2
            pn.view.update()
        if self.cfg.get("bar", {}).get("on", True):
            if self.cfg["bar"].get("pos", "top") == "top":
                self.update(0, 0, self.width(), 40)
            else:
                self.update(0, self.height() - 40, self.width(), 40)
        if self.drawer_open:
            self.drawer.glow.update()
            cn = getattr(self.drawer, "credit", None)
            if cn is not None:
                t = time.time()
                cn.left_pic.pulse = 0.5 + 0.5 * math.sin(t * 2.1)
                cn.right_pic.pulse = 0.5 + 0.5 * math.sin(t * 2.1 + math.pi)
                cn.left_pic.update(); cn.right_pic.update(); cn.update()

    def on_live(self, idx, out, raw):
        if not (0 <= idx < len(self.panels)):     # a signal sent just before a slot
            return                               # was removed - nothing to draw
        pn = self.panels[idx]
        pn.view.state = out
        if self.cfg.get("monitor"):
            pn.raw.setText(raw if raw else tr("rawno"))

    def on_learned(self, idx, key, b):
        if 0 <= idx < len(self.panels):
            self.panels[idx].on_learned(key, b)

    def on_status(self, code, extra, ok):
        self._status = (code, extra, ok)
        self.render_status()
        self.go.setText(tr("stop") if self.engine.emulate else tr("start"))
        self.go.set_on(self.engine.emulate)

    def render_status(self):
        code, extra, ok = self._status
        text = {"idle": tr("idle"), "driver": tr("driver"), "pygame": tr("pygame")}.get(code)
        if code == "pads":
            text = tr("pads") + "  " + extra
        elif code == "driver" and extra:
            text = tr("driver") + "  [" + extra + "]"
        elif code == "error":
            text = tr("error") + ": " + extra
        self.stat.setText(text or code)
        self.led.on = ok

    def on_pad_detected(self, i):
        for pn in self.panels:
            if pn.detecting:
                pn.detected(i)
                return

    def refresh_pad_order(self):
        """Numbering: player 1's pad is #1, player 2's is #2, anything else follows."""
        order, used = [], set()
        for sl in self.engine.slots:
            i = self.engine.pad_index_of(sl.joy_key) if sl.joy_key else -1
            if 0 <= i < len(self.names) and i not in used:
                used.add(i); order.append(i)
        order += [i for i in range(len(self.names)) if i not in used]
        self.pad_order = order
        return order

    def on_devices(self, names):
        self.names = names
        # keep the identity of each player's pad in the config, so a restart - or a
        # driver that renumbers the two pads - cannot swap the players any more
        for st, key in zip(self.cfg["slots"], self.engine.saved_pads()):
            st["pad_key"] = key
        self.refresh_pad_order()
        for pn in self.panels:
            pn.set_devices(names)
        if getattr(self.engine, "cfg_dirty", False):
            self.engine.cfg_dirty = False
            self.save()

    def swap_players(self):
        """Exchange the pads of the two players who share a screen.

        With two players that is simply player 1 <-> player 2. With four players the
        two pairs sit side by side (1 with 2, 3 with 4), so each pair swaps inside
        itself - that covers both "2 vs 2" and "2 + 1" setups.
        """
        n = len(self.cfg["slots"])
        pairs = [(0, 1), (2, 3)] if n > 2 else [(0, 1)]
        for i, j in pairs:
            if j >= n:
                continue
            a, b = self.cfg["slots"][i], self.cfg["slots"][j]
            a["device"], b["device"] = b["device"], a["device"]
            # the pins are what make the swap stick: without this the engine would hand
            # each player straight back the pad it already owned
            sa, sb = self.engine.slots[i], self.engine.slots[j]
            sa.joy_want, sb.joy_want = sb.joy_want, sa.joy_want
            sa.joy, sb.joy = sb.joy, sa.joy
            sa.joy_key, sb.joy_key = sb.joy_key, sa.joy_key
        self.save()
        self.engine.refresh = True
        self.on_devices(self.names)
        self.check_same()

    def check_same(self):
        """Warn only about players who would drive the SAME physical pad."""
        dupes = []
        seen = {}
        for i, sl in enumerate(self.engine.slots):
            if not sl.cfg["enabled"]:
                continue
            ident = sl.joy if sl.joy is not None else ("idx", sl.cfg.get("device", i))
            key = id(ident) if sl.joy is not None else ident
            if key in seen:
                dupes.append((seen[key], i))
            else:
                seen[key] = i
        if dupes:
            a, b = dupes[0]
            txt = tr("same").replace("{a}", dig(a + 1)).replace("{b}", dig(b + 1))
        else:
            txt = ""
        self.warn.setText(txt)
        self.warn.setVisible(bool(txt))

    def rescan(self):
        self.engine.refresh = True

    def toggle(self):
        self.engine.emulate = not self.engine.emulate
        self.engine._last_state = None     # rebuild every virtual pad for the new state
        self.go.setText(tr("stop") if self.engine.emulate else tr("start"))
        self.go.set_on(self.engine.emulate)

    def install_driver(self):
        """Settings > INSTALL DRIVER.

        1. the official ViGEmBus setup that ships with the app: driver\\ next to the
           exe (installed app and portable zip) or redist\\ (source folder);
        2. else the (older) setup inside the vgamepad package;
        3. else the download page."""
        here = app_dir()
        found = []
        for sub in ("driver", "redist", ""):
            found += sorted(glob.glob(os.path.join(here, sub, "ViGEmBus*.exe")), reverse=True)
        if not found:
            try:
                # locate vgamepad WITHOUT importing it: the import itself fails
                # while the driver is missing - exactly when this button is needed
                import importlib.util
                spec = importlib.util.find_spec("vgamepad")
                for base in (spec.submodule_search_locations or []) if spec else []:
                    found += glob.glob(os.path.join(base, "**", "*.msi"), recursive=True)
            except Exception:
                pass
        for path in found:
            try:
                if path.lower().endswith(".exe"):
                    os.startfile(path, "runas")   # Windows asks for admin rights (UAC)
                else:
                    os.startfile(path)            # .msi: msiexec asks by itself
                log(f"driver setup started: {path}")
                return
            except OSError as ex:
                if getattr(ex, "winerror", None) == 1223:   # "No" on the UAC prompt
                    return
                log(f"could not start {path}: {ex!r}")
            except Exception as ex:
                log(f"could not start {path}: {ex!r}")
        webbrowser.open("https://github.com/nefarius/ViGEmBus/releases")

    def closeEvent(self, e):
        self.engine.emulate = False
        self.engine.stop()
        self.save()
        super().closeEvent(e)


if __name__ == "__main__":
    try:
        # An Inno Setup installer is a self-extracting exe: starting THIS file never
        # runs the app. Only mention it when the exe is a small self-extractor, so a
        # normal (already installed) run is not interrupted.
        if getattr(sys, "frozen", False) and os.name == "nt" and \
                os.path.getsize(sys.executable) < 40 * 1024 * 1024 and \
                "SYREX_Setup" in os.path.basename(sys.executable):
            import ctypes
            ctypes.windll.user32.MessageBoxW(
                None,
                "این فایل، نصب‌کننده‌ی SYREX SIMULATE است، نه خود برنامه.\n"
                "روی Next بزن تا نصب شود، بعد از منوی استارت یا آیکن دسکتاپ بازش کن.\n\n"
                "This is the SYREX SIMULATE installer, not the app.\n"
                "Click Next to install it, then start it from the Start menu.",
                "SYREX SIMULATE - installer", 0x40)
            sys.exit(0)
    except SystemExit:
        raise
    except Exception:
        pass
    try:  # own taskbar identity, so Windows shows OUR icon (not the Python / bootloader one)
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("SYREX.SIMULATE.App.1")
    except Exception:
        pass
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    load_fonts()
    _cfg = load_cfg()
    app.setLayoutDirection(Qt.RightToLeft if LANG == "fa" else Qt.LeftToRight)
    app.setFont(ui_font("body", SZ["body"]))
    app.setStyleSheet(make_qss())
    app.setWindowIcon(make_icon())
    w = Window(_cfg)
    w.show()
    sys.exit(app.exec())
