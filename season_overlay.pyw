# -*- coding: utf-8 -*-
"""
Сезонное настроение для рабочего стола Windows
==============================================
Зима   - падает снег, оседает сугробами на панели задач и на верхних краях окон
Весна  - дождик со снегом, снег тает, капает и брызгает
Лето   - бабочки садятся на окна, светлячки, пух одуванчиков
Осень  - листья, порывы ветра и желуди; листья ложатся на окна и панель задач

Запуск:   pip install PySide6   ->   python season_overlay.py
Закрыл окно - программа уходит в трей и продолжает работать.
Только для Windows 10/11.
"""
import sys
import os
import json
import math
import random
import time
import ctypes
import tempfile
from datetime import date

# Чтобы координаты Qt совпадали с координатами окон Windows (физические пиксели)
os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "0")

if sys.platform != "win32":
    print("Эта программа работает только в Windows.")
    sys.exit(1)

from ctypes import wintypes

from PySide6.QtCore import Qt, QTimer, QPointF, QLineF, QRect, QRectF, QLockFile, QDir
from PySide6.QtGui import (QPainter, QColor, QPen, QBrush, QPainterPath, QPolygonF, QPixmap,
                           QRadialGradient, QLinearGradient, QIcon, QFont, QAction,
                           QActionGroup, QGuiApplication)
from PySide6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                               QSlider, QCheckBox, QSystemTrayIcon, QMenu, QButtonGroup, QComboBox,
                               QFrame, QMessageBox)

APP_NAME = "SeasonOverlay"
VERSION = "1.0.0"

# =====================================================================
#  Win32
# =====================================================================
user32 = ctypes.windll.user32
dwmapi = ctypes.windll.dwmapi


class RECT(ctypes.Structure):
    _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                ("right", ctypes.c_long), ("bottom", ctypes.c_long)]


WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
user32.EnumWindows.argtypes = [WNDENUMPROC, wintypes.LPARAM]
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.IsIconic.argtypes = [wintypes.HWND]
user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(RECT)]
user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
user32.GetWindowLongW.restype = ctypes.c_long
user32.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_long]
user32.SetWindowLongW.restype = ctypes.c_long
user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
user32.GetForegroundWindow.restype = wintypes.HWND
user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                ctypes.c_int, ctypes.c_int, wintypes.UINT]
dwmapi.DwmGetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
dwmapi.DwmSetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]

GWL_STYLE = -16
GWL_EXSTYLE = -20
WS_CAPTION = 0x00C00000
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_LAYERED = 0x00080000
WS_EX_NOACTIVATE = 0x08000000
TASKBAR_CLASSES = ("Shell_TrayWnd", "Shell_SecondaryTrayWnd")


def class_name(hwnd):
    buf = ctypes.create_unicode_buffer(128)
    user32.GetClassNameW(hwnd, buf, 128)
    return buf.value


def get_windows(own_hwnd):
    """Список видимых окон сверху вниз: (hwnd, l, t, r, b, это_панель_задач)."""
    out = []
    rect = RECT()
    cloak = ctypes.c_int(0)

    def cb(hwnd, _lp):
        try:
            if hwnd is None or hwnd == own_hwnd:
                return True
            if not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd):
                return True
            cls = class_name(hwnd)
            if cls in ("Progman", "WorkerW"):
                return True
            task = cls in TASKBAR_CLASSES
            if not task:
                ex = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
                if ex & (WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE):
                    return True
                if user32.GetWindowTextLengthW(hwnd) == 0:
                    return True
            cloak.value = 0
            dwmapi.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(cloak), 4)  # DWMWA_CLOAKED
            if cloak.value:
                return True
            if dwmapi.DwmGetWindowAttribute(hwnd, 9, ctypes.byref(rect), ctypes.sizeof(rect)) != 0:
                user32.GetWindowRect(hwnd, ctypes.byref(rect))  # без тени окна
            l, t, r, b = rect.left, rect.top, rect.right, rect.bottom
            if r - l < 2 or b - t < 2:
                return True
            if not task and (r - l < 120 or b - t < 50):
                return True
            out.append((hwnd, l, t, r, b, task))
        except Exception:
            pass
        return True

    user32.EnumWindows(WNDENUMPROC(cb), 0)
    return out


_rect_buf = RECT()


def get_rect(hwnd):
    """Текущий прямоугольник одного окна (быстро, вызывается каждые 10 мс)."""
    try:
        if dwmapi.DwmGetWindowAttribute(hwnd, 9, ctypes.byref(_rect_buf), ctypes.sizeof(_rect_buf)) != 0:
            if not user32.GetWindowRect(hwnd, ctypes.byref(_rect_buf)):
                return None
        return (_rect_buf.left, _rect_buf.top, _rect_buf.right, _rect_buf.bottom)
    except Exception:
        return None


def is_fullscreen_app(screen_rects, own_hwnd):
    """Игра / видео на весь экран (окно без заголовка, закрывающее монитор)."""
    try:
        fg = user32.GetForegroundWindow()
        if not fg or fg == own_hwnd or not user32.IsWindowVisible(fg):
            return False
        if class_name(fg) in ("Progman", "WorkerW") + TASKBAR_CLASSES:
            return False
        rect = RECT()
        user32.GetWindowRect(fg, ctypes.byref(rect))
        style = user32.GetWindowLongW(fg, GWL_STYLE)
        if (style & WS_CAPTION) == WS_CAPTION:
            return False
        for (l, t, r, b) in screen_rects:
            if rect.left <= l and rect.top <= t and rect.right >= r and rect.bottom >= b:
                return True
    except Exception:
        pass
    return False


def visible_segments(x1, x2, y, higher):
    """Какие куски верхней кромки окна не закрыты окнами, лежащими выше."""
    segs = [(x1, x2)]
    for (l, t, r, b) in higher:
        if t <= y < b and r > x1 and l < x2:
            new = []
            for (a, c) in segs:
                if r <= a or l >= c:
                    new.append((a, c))
                    continue
                if l > a:
                    new.append((a, l))
                if r < c:
                    new.append((r, c))
            segs = new
            if not segs:
                break
    return [s for s in segs if s[1] - s[0] > 6]


AUTOSTART_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def get_autostart():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, AUTOSTART_KEY, 0, winreg.KEY_READ) as k:
            winreg.QueryValueEx(k, APP_NAME)
            return True
    except Exception:
        return False


def set_autostart(enabled):
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, AUTOSTART_KEY, 0, winreg.KEY_SET_VALUE) as k:
            if enabled:
                exe = sys.executable
                if getattr(sys, "frozen", False):
                    cmd = '"%s" --hidden' % exe
                else:
                    pyw = os.path.join(os.path.dirname(exe), "pythonw.exe")
                    if os.path.exists(pyw):
                        exe = pyw
                    cmd = '"%s" "%s" --hidden' % (exe, os.path.abspath(__file__))
                winreg.SetValueEx(k, APP_NAME, 0, winreg.REG_SZ, cmd)
            else:
                try:
                    winreg.DeleteValue(k, APP_NAME)
                except FileNotFoundError:
                    pass
    except Exception as e:
        print("autostart error:", e)


# =====================================================================
#  Настройки
# =====================================================================
SEASONS = [("winter", "Зима", "❄️"), ("spring", "Весна", "🌧️"), ("summer", "Лето", "☀️"),
           ("autumn", "Осень", "🍂"), ("off", "Выкл", "⏹️")]

DEFAULTS = {
    "season": "winter",
    "auto": False,            # сезон по дате
    "intensity": 50,          # 5..100
    "wind": 0,                # -100..100
    "fps": 30,
    "settle": True,           # оседает на окнах и панели задач
    "all_monitors": True,
    "pause_fullscreen": True,
    "minimize_to_tray": True,
    "tint": True,             # лёгкий цветовой оттенок
}


def settings_path():
    d = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), APP_NAME)
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, "settings.json")


def load_settings():
    s = dict(DEFAULTS)
    try:
        with open(settings_path(), "r", encoding="utf-8") as f:
            s.update(json.load(f))
    except Exception:
        pass
    return s


def save_settings(s):
    try:
        with open(settings_path(), "w", encoding="utf-8") as f:
            json.dump(s, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print("save error:", e)


def season_by_date(d=None):
    m = (d or date.today()).month
    if m in (12, 1, 2):
        return "winter"
    if m in (3, 4, 5):
        return "spring"
    if m in (6, 7, 8):
        return "summer"
    return "autumn"


def emoji_icon(ch):
    pm = QPixmap(64, 64)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    f = QFont("Segoe UI Emoji")
    f.setPixelSize(48)
    p.setFont(f)
    p.drawText(pm.rect(), Qt.AlignmentFlag.AlignCenter, ch)
    p.end()
    return QIcon(pm)


# =====================================================================
#  Движок эффектов
# =====================================================================
COL = 4  # ширина колонки сугроба в пикселях

LEAF_COLORS = [QColor(196, 52, 32), QColor(222, 118, 28), QColor(236, 176, 38),
               QColor(168, 98, 32), QColor(138, 62, 28), QColor(188, 74, 42), QColor(206, 148, 30)]

MELT = {"spring": (0.15, 0.0), "summer": (0.5, 0.8), "autumn": (0.4, 0.6)}  # (k*h + c) px/сек

# Летом и осенью экран не затемняется и не подкрашивается
TINTS = {"winter": QColor(170, 200, 255, 12), "spring": QColor(70, 90, 120, 28)}

BUTTERFLY_COLORS = [QColor(240, 150, 40), QColor(90, 150, 235), QColor(245, 220, 70),
                    QColor(245, 140, 190), QColor(250, 250, 245)]


class P:
    __slots__ = ("kind", "x", "y", "vx", "vy", "size", "phase", "rot", "spin", "freq", "col",
                 "life", "rest", "hwnd", "rel", "flip", "vflip", "shape", "t")

    def __init__(self):
        self.kind = ""
        self.x = self.y = self.vx = self.vy = 0.0
        self.size = 1.0
        self.phase = self.rot = self.spin = self.freq = 0.0
        self.col = 0
        self.life = self.rest = 0.0
        self.hwnd = 0
        self.rel = 0.0
        self.flip = self.vflip = 0.0
        self.shape = 0
        self.t = 0.0


class S:
    """Поверхность: верхняя кромка окна / панели задач."""
    __slots__ = ("hwnd", "left", "top", "w", "segs", "pile", "maxh")


class Engine:
    def __init__(self):
        self.season = "off"
        self.intensity = 50
        self.wind = 0.0
        self.settle = True
        self.tint = True
        self.ox = self.oy = 0
        self.W, self.H = 1920, 1080
        self.primary = (0, 0, 1920, 1080)
        self.dens = 1.0
        self.surfs = []
        self.by_hwnd = {}
        self.piles = {}
        self.groups = {}
        self.fx = []
        self.t = 0.0
        self.gw = 0.0          # текущий порыв ветра (осень)
        self.gust_t = 0.0
        self.gust_dur = 2.5
        self.gust_v = 0.0
        self.gust_cd = 8.0

        # кисти и перья
        self.snow_brush = QBrush(QColor(255, 255, 255, 235))
        self.snow_outline = QPen(QColor(140, 165, 200, 95), 0.8)
        self.flake_pen = QPen(QColor(255, 255, 255, 240), 1.3)
        self.flake_shadow = QPen(QColor(120, 150, 190, 70), 2.8)
        self.rain_pen = QPen(QColor(120, 170, 235, 170), 1.4)
        self.rain_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        self.sleet_brush = QBrush(QColor(228, 240, 252, 230))
        self.sleet_pen = QPen(QColor(110, 150, 205, 120), 0.8)
        self.pile_pen = QPen(QColor(140, 165, 200, 150), 1.0)

        # форма листьев (единичный размер)
        oval = QPainterPath()
        oval.moveTo(0, -1)
        oval.cubicTo(0.95, -0.5, 0.95, 0.5, 0, 1)
        oval.cubicTo(-0.95, 0.5, -0.95, -0.5, 0, -1)
        maple_pts = [(0, -1), (0.25, -0.55), (0.6, -0.72), (0.5, -0.2), (0.95, -0.08), (0.6, 0.22),
                     (0.7, 0.58), (0.2, 0.45), (0, 1), (-0.2, 0.45), (-0.7, 0.58), (-0.6, 0.22),
                     (-0.95, -0.08), (-0.5, -0.2), (-0.6, -0.72), (-0.25, -0.55)]
        maple = QPainterPath()
        maple.moveTo(*maple_pts[0])
        for pt in maple_pts[1:]:
            maple.lineTo(*pt)
        maple.closeSubpath()
        self.leaf_paths = [oval, maple]
        v0 = QPainterPath()
        v0.moveTo(0, -0.85)
        v0.lineTo(0, 1.35)
        v1 = QPainterPath()
        v1.moveTo(0, -0.85)
        v1.lineTo(0, 1.4)
        self.leaf_veins = [v0, v1]

        # спрайт светлячка
        self.glow = QPixmap(40, 40)
        self.glow.fill(Qt.GlobalColor.transparent)
        gp = QPainter(self.glow)
        gp.setRenderHint(QPainter.RenderHint.Antialiasing)
        g = QRadialGradient(QPointF(20, 20), 20)
        g.setColorAt(0.0, QColor(255, 255, 190, 255))
        g.setColorAt(0.18, QColor(235, 255, 110, 210))
        g.setColorAt(0.45, QColor(190, 255, 70, 70))
        g.setColorAt(1.0, QColor(190, 255, 70, 0))
        gp.setPen(Qt.PenStyle.NoPen)
        gp.setBrush(QBrush(g))
        gp.drawEllipse(QPointF(20, 20), 20, 20)
        gp.end()

    # ---------------- общая часть ----------------
    def set_area(self, ox, oy, W, H, primary_global):
        self.ox, self.oy, self.W, self.H = ox, oy, W, H
        px, py, pw, ph = primary_global
        self.primary = (px - ox, py - oy, pw, ph)
        self.dens = max(0.6, min(2.2, (W * H) / (1920.0 * 1080.0)))
        self.groups.clear()
        self.fx.clear()

    def set_season(self, s):
        if s != self.season:
            self.season = s
            self.gw = 0.0
            self.gust_t = 0.0
            self.gust_cd = 8.0
            self.groups.clear()
            self.fx.clear()
            if s == "off":
                self.piles.clear()

    def clear_piles(self):
        for p in self.piles.values():
            for i in range(len(p)):
                p[i] = 0.0

    def targets(self):
        i = self.intensity * self.dens
        s = self.season
        if s == "winter":
            return {"snow": int(3.2 * i)}
        if s == "spring":
            return {"rain": int(2.8 * i), "sleet": int(2.2 * i)}
        if s == "summer":
            return {"butterfly": int(0.08 * i) + 1, "firefly": int(0.45 * i), "fluff": int(0.5 * i)}
        if s == "autumn":
            return {"leaf": int(0.85 * i), "acorn": int(0.1 * i)}
        return {}

    def track(self, get_rect):
        """Сдвигает уже известные поверхности вслед за окнами. True, если что-то сдвинулось."""
        moved = False
        ox, oy = self.ox, self.oy
        for sf in self.surfs:
            r = get_rect(sf.hwnd)
            if not r or r[0] < -20000:
                continue
            nl, nt = r[0] - ox, r[1] - oy
            dx, dy = nl - sf.left, nt - sf.top
            if dx or dy:
                sf.left, sf.top = nl, nt
                if dx:
                    sf.segs = [(a + dx, c + dx) for (a, c) in sf.segs]
                moved = True
        return moved

    def update_surfaces(self, wins):
        surfs, higher = [], []
        ox, oy, W, H = self.ox, self.oy, self.W, self.H
        for (hwnd, l, t, r, b, task) in wins:
            top = t - oy
            if 8 <= top < H - 1 and r > ox and l < ox + W:
                segs = []
                for (a, c) in visible_segments(l, r, t, higher):
                    a = max(a - ox, 0)
                    c = min(c - ox, W)
                    if c - a > 6:
                        segs.append((a, c))
                if segs:
                    w = r - l
                    n = int(w / COL) + 2
                    pile = self.piles.get(hwnd)
                    if pile is None:
                        pile = self.piles[hwnd] = [0.0] * n
                    elif len(pile) < n:
                        pile.extend([0.0] * (n - len(pile)))
                    elif len(pile) > n:
                        del pile[n:]
                    s = S()
                    s.hwnd, s.left, s.top, s.w = hwnd, l - ox, top, w
                    s.segs, s.pile = segs, pile
                    s.maxh = 8.0 if task else 13.0
                    surfs.append(s)
            higher.append((l, t, r, b))
        alive = {w[0] for w in wins}
        for h in list(self.piles):
            if h not in alive:
                del self.piles[h]
        self.surfs = surfs
        self.by_hwnd = {s.hwnd: s for s in surfs}

    # ---------------- частицы ----------------
    def init_particle(self, q, kind):
        q.kind = kind
        r = random.random
        if kind == "snow":
            q.size = 1.4 + r() * r() * 3.8
            q.vy = 28 + q.size * 16 + random.uniform(0, 14)
            q.vx = random.uniform(8, 30)
            q.freq = random.uniform(0.6, 1.6)
            q.phase = random.uniform(0, 6.28)
            q.rot = random.uniform(0, 6.28)
            q.spin = random.uniform(-1.2, 1.2)
        elif kind == "sleet":
            q.size = random.uniform(1.5, 3.1)
            q.vy = random.uniform(120, 210)
            q.vx = random.uniform(8, 22)
            q.freq = random.uniform(0.8, 1.8)
            q.phase = random.uniform(0, 6.28)
        elif kind == "rain":
            q.size = random.uniform(0.8, 1.4)
            q.vy = random.uniform(650, 1000)
            q.vx = random.uniform(-45, -15)
        elif kind == "leaf":
            q.size = random.uniform(9, 16)
            q.vy = random.uniform(42, 90)
            q.vx = random.uniform(30, 75)
            q.freq = random.uniform(0.7, 1.4)
            q.phase = random.uniform(0, 6.28)
            q.rot = random.uniform(0, 360)
            q.spin = random.uniform(-80, 80)
            q.flip = random.uniform(0, 6.28)
            q.vflip = random.uniform(1.5, 4.0)
            q.col = random.randrange(len(LEAF_COLORS))
            q.shape = random.randrange(2)
            q.hwnd = 0
            q.t = 0.0
        elif kind == "firefly":
            q.size = random.uniform(0.7, 1.3)
            q.vy = random.uniform(22, 50)
            q.rot = random.uniform(0, 6.28)
            q.spin = random.uniform(-1.5, 1.5)
            q.phase = random.uniform(0, 6.28)
            q.vflip = random.uniform(1.2, 3.0)
        elif kind == "fluff":
            q.size = random.uniform(3, 6)
            q.vx = random.uniform(10, 30)
            q.vy = -random.uniform(8, 22)
            q.freq = random.uniform(0.6, 1.4)
            q.phase = random.uniform(0, 6.28)
            q.rot = random.uniform(0, 6.28)
            q.spin = random.uniform(-0.8, 0.8)
        elif kind == "butterfly":
            q.size = random.uniform(11, 17)
            q.vy = random.uniform(40, 80)
            q.rot = random.uniform(0, 6.28)
            q.spin = random.uniform(-1.5, 1.5)
            q.phase = random.uniform(0, 6.28)
            q.vflip = random.uniform(11, 15)
            q.col = random.randrange(len(BUTTERFLY_COLORS))
            q.t = 0
            q.hwnd = 0
        elif kind == "acorn":
            q.size = random.uniform(0.9, 1.3)
            q.vy = random.uniform(60, 120)
            q.vx = random.uniform(-20, 20)
            q.t = 0
            q.life = 0.0
            q.rest = 0.0

    def spawn(self, kind, scatter):
        q = P()
        W, H = self.W, self.H
        q.x = random.uniform(-40, W + 40)
        if kind in ("firefly", "butterfly"):
            q.x = random.uniform(0, W)
            q.y = random.uniform(0, H)
        elif kind == "fluff":
            q.y = random.uniform(0, H) if scatter else H + random.uniform(5, 40)
        else:
            q.y = random.uniform(-10, H) if scatter else random.uniform(-60, -10)
        self.init_particle(q, kind)
        return q

    def respawn_top(self, q):
        q.x = random.uniform(-40, self.W + 40)
        q.y = random.uniform(-60, -10)
        self.init_particle(q, q.kind)

    def ensure(self):
        tg = self.targets()
        for k in list(self.groups):
            if k not in tg:
                del self.groups[k]
        for k, n in tg.items():
            if k not in self.groups:
                g = self.groups[k] = []
                scatter = True
            else:
                g = self.groups[k]
                scatter = False
            while len(g) < n:
                g.append(self.spawn(k, scatter))
            if len(g) > n:
                del g[n:]

    def hit(self, x, y, ny):
        for s in self.surfs:
            rel = x - s.left
            if rel < 0 or rel >= s.w:
                continue
            col = int(rel / COL)
            h = s.pile[col] if col < len(s.pile) else 0.0
            top = s.top - h
            if y <= top <= ny:
                for (a, b) in s.segs:
                    if a <= x <= b:
                        return s, col, top
        return None

    def add_snow(self, s, col, total):
        p = s.pile
        n = len(p)
        mx = s.maxh
        for k, wgt in enumerate((0.1, 0.2, 0.4, 0.2, 0.1)):
            i = col + k - 2
            if 0 <= i < n:
                p[i] = min(mx, p[i] + total * wgt)
        for i in (col - 1, col, col + 1):
            if not 0 <= i < n:
                continue
            for d in (-1, 1):
                j = i + d
                if 0 <= j < n:
                    diff = p[i] - p[j]
                    if diff > 2.5:
                        mv = (diff - 2.5) * 0.35
                        p[i] -= mv
                        p[j] += mv

    # ---------------- шаг симуляции ----------------
    def step(self, dt):
        self.t += dt
        self.update_gust(dt)
        self.ensure()
        self.melt(dt)
        for kind, g in list(self.groups.items()):
            getattr(self, "u_" + kind)(g, dt)
        self.update_fx(dt)
        if self.season == "spring":
            self.make_drips(dt)

    def update_gust(self, dt):
        if self.season != "autumn":
            self.gw = 0.0
            return
        if self.gust_t > 0:
            self.gust_t -= dt
            ph = 1.0 - max(self.gust_t, 0.0) / self.gust_dur
            self.gw = self.gust_v * math.sin(math.pi * ph)
        else:
            self.gw = 0.0
            self.gust_cd -= dt
            if self.gust_cd <= 0:
                self.gust_t = self.gust_dur
                self.gust_v = random.choice((-1, 1)) * random.uniform(220, 380)
                self.gust_cd = random.uniform(15, 35)

    def melt(self, dt):
        m = MELT.get(self.season)
        if not m:
            return
        k, c = m
        for p in self.piles.values():
            if not any(p):
                continue
            for i, h in enumerate(p):
                if h > 0:
                    h -= (k * h + c) * dt
                    p[i] = h if h > 0.05 else 0.0

    def make_drips(self, dt):
        for s in self.surfs:
            if random.random() < 1.5 * dt:
                p = s.pile
                col = random.randrange(len(p))
                if p[col] > 0.9:
                    x = s.left + col * COL
                    if any(a <= x <= b for (a, b) in s.segs):
                        q = P()
                        q.kind = "drip"
                        q.x, q.y, q.vx, q.vy, q.life = x, s.top, 0.0, 20.0, 0.5
                        self.fx.append(q)

    def update_fx(self, dt):
        keep = []
        for q in self.fx:
            q.life -= dt
            if q.life <= 0:
                continue
            q.vy += (700 if q.kind == "splash" else 900) * dt
            q.x += q.vx * dt
            q.y += q.vy * dt
            keep.append(q)
        self.fx = keep

    def splash(self, x, y):
        if len(self.fx) > 260:
            return
        for _ in range(3):
            q = P()
            q.kind = "splash"
            q.x, q.y = x, y
            q.vx = random.uniform(-70, 70)
            q.vy = -random.uniform(60, 150)
            q.life = 0.25
            self.fx.append(q)

    def u_snow(self, g, dt):
        t, wind, W, H = self.t, self.wind, self.W, self.H
        for q in g:
            nx = q.x + (wind + math.sin(t * q.freq + q.phase) * q.vx) * dt
            ny = q.y + q.vy * dt
            if self.settle:
                h = self.hit(nx, q.y, ny)
                if h:
                    self.add_snow(h[0], h[1], q.size * 1.3)
                    self.respawn_top(q)
                    continue
            q.x, q.y = nx, ny
            q.rot += q.spin * dt
            if q.y > H + 10 or q.x < -60 or q.x > W + 60:
                self.respawn_top(q)

    def u_sleet(self, g, dt):
        t, wind, W, H = self.t, self.wind, self.W, self.H
        for q in g:
            nx = q.x + (wind * 0.8 - 20 + math.sin(t * q.freq + q.phase) * q.vx) * dt
            ny = q.y + q.vy * dt
            if self.settle:
                h = self.hit(nx, q.y, ny)
                if h:
                    self.add_snow(h[0], h[1], q.size * 1.3 * 1.3)
                    self.respawn_top(q)
                    continue
            q.x, q.y = nx, ny
            if q.y > H + 10 or q.x < -80 or q.x > W + 80:
                self.respawn_top(q)

    def u_rain(self, g, dt):
        wind, W, H = self.wind, self.W, self.H
        for q in g:
            nx = q.x + (q.vx + wind * 0.8) * dt
            ny = q.y + q.vy * dt
            if self.settle:
                h = self.hit(nx, q.y, ny)
                if h:
                    s, col, top = h
                    self.splash(nx, top)
                    if col < len(s.pile) and s.pile[col] > 0:
                        s.pile[col] = max(0.0, s.pile[col] - 0.15)
                    self.respawn_top(q)
                    continue
            q.x, q.y = nx, ny
            if q.y > H + 10 or q.x < -120 or q.x > W + 120:
                self.respawn_top(q)

    def u_leaf(self, g, dt):
        t, wind, W, H = self.t, self.wind + self.gw, self.W, self.H
        resting = sum(1 for q in g if q.hwnd)
        for q in g:
            if q.hwnd:
                s = self.by_hwnd.get(q.hwnd)
                x = 0.0
                ok = False
                if s is not None and self.settle:
                    x = s.left + q.rel
                    for (a, b) in s.segs:
                        if a <= x <= b:
                            ok = True
                            break
                if ok:
                    col = int(q.rel / COL)
                    h = s.pile[col] if 0 <= col < len(s.pile) else 0.0
                    q.x = x
                    q.y = s.top - h - q.size * 0.18
                    q.rest -= dt
                    if q.rest > 0 and abs(self.gw) < 90:
                        continue
                    q.life = random.choice((-1, 1)) * random.uniform(90, 170)  # порыв ветра
                    q.t = 1.2
                    q.y = s.top + 4
                q.hwnd = 0
                resting -= 1
            gust = 0.0
            if q.t > 0:
                q.t -= dt
                gust = q.life * max(q.t, 0.0) / 1.2
            nx = q.x + (wind + gust + math.sin(t * q.freq + q.phase) * q.vx) * dt
            ny = q.y + q.vy * dt
            q.rot += q.spin * dt
            q.flip += q.vflip * dt
            if self.settle and resting < 70:
                h = self.hit(nx, q.y, ny)
                if h and h[0].hwnd:
                    s, col, top = h
                    q.hwnd = s.hwnd
                    q.rel = nx - s.left
                    q.rest = random.uniform(6, 18)
                    q.rot = random.uniform(-25, 25)
                    q.x, q.y = nx, top - q.size * 0.18
                    resting += 1
                    continue
            q.x, q.y = nx, ny
            if q.y > H + 30 or q.x < -80 or q.x > W + 80:
                self.respawn_top(q)

    def u_acorn(self, g, dt):
        wind, W, H = self.wind + self.gw, self.W, self.H
        for q in g:
            if q.life > 0:  # лежит и исчезает
                q.life -= dt
                if q.life <= 0:
                    self.respawn_top(q)
                continue
            q.vy = min(q.vy + 900 * dt, 800)
            nx = q.x + (q.vx + wind * 0.3) * dt
            ny = q.y + q.vy * dt
            if self.settle and q.vy > 0:
                h = self.hit(nx, q.y, ny)
                if h:
                    top = h[2]
                    q.x, q.y = nx, top
                    if q.t >= 2 or q.vy < 120:
                        q.life = 1.4
                    else:
                        q.t += 1
                        q.vy = -q.vy * 0.38
                        q.vx *= 0.6
                    continue
            q.x, q.y = nx, ny
            if q.y > H + 20 or q.x < -80 or q.x > W + 80:
                self.respawn_top(q)

    def u_butterfly(self, g, dt):
        t, W, H = self.t, self.W, self.H
        for q in g:
            q.flip += (1.4 if q.t == 2 else q.vflip) * dt
            if q.t in (1, 2):
                s = self.by_hwnd.get(q.hwnd)
                ok = False
                tx = ty = 0.0
                if s is not None and self.settle:
                    tx = s.left + q.rel
                    ty = s.top - q.size * 0.4
                    ok = any(a <= tx <= b for (a, b) in s.segs)
                if not ok:
                    q.t = 0
                    q.hwnd = 0
                elif q.t == 2:
                    q.x, q.y = tx, ty
                    q.rest -= dt
                    if q.rest <= 0:
                        q.t = 0
                        q.hwnd = 0
                        q.rot = random.uniform(-2.6, -0.5)
                    continue
                else:
                    dx, dy = tx - q.x, ty - q.y
                    d = math.hypot(dx, dy)
                    if d < 4:
                        q.t = 2
                        q.rest = random.uniform(4, 10)
                        continue
                    q.rot = math.atan2(dy, dx)
                    step = min(d, q.vy * dt)
                    q.x += dx / d * step
                    q.y += dy / d * step
                    continue
            if random.random() < 1.2 * dt:
                q.spin = random.uniform(-2.5, 2.5)
            q.rot += q.spin * dt
            q.x += math.cos(q.rot) * q.vy * dt
            q.y += (math.sin(q.rot) * q.vy + math.sin(t * 5 + q.phase) * 22) * dt
            if q.x < -30:
                q.x = W + 20
            elif q.x > W + 30:
                q.x = -20
            if q.y < -30:
                q.y = H + 20
            elif q.y > H + 30:
                q.y = -20
            if self.settle and self.surfs and random.random() < 0.05 * dt:
                s = random.choice(self.surfs)
                a, b = random.choice(s.segs)
                if b - a > 30:
                    q.hwnd = s.hwnd
                    q.rel = random.uniform(a + 10, b - 10) - s.left
                    q.t = 1

    def u_firefly(self, g, dt):
        W, H = self.W, self.H
        for q in g:
            if random.random() < 0.8 * dt:
                q.spin = random.uniform(-1.8, 1.8)
            q.rot += q.spin * dt
            q.x += math.cos(q.rot) * q.vy * dt + self.wind * 0.1 * dt
            q.y += math.sin(q.rot) * q.vy * dt
            if q.x < -20:
                q.x = W + 10
            elif q.x > W + 20:
                q.x = -10
            if q.y < -20:
                q.y = H + 10
            elif q.y > H + 20:
                q.y = -10

    def u_fluff(self, g, dt):
        t, wind, W, H = self.t, self.wind, self.W, self.H
        for q in g:
            q.x += (q.vx + wind * 0.6) * dt
            q.y += (q.vy + math.cos(t * q.freq + q.phase) * 12) * dt
            q.rot += q.spin * dt
            if q.y < -20 or q.x > W + 30 or q.x < -60:
                q.x = random.uniform(-40, W)
                q.y = H + random.uniform(5, 40)

    # ---------------- рисование ----------------
    def paint(self, p):
        s = self.season
        if s == "off":
            return
        if self.tint and s in TINTS:
            p.fillRect(QRectF(0, 0, self.W, self.H), TINTS[s])
        self.paint_piles(p)
        for kind, g in self.groups.items():
            getattr(self, "p_" + kind)(p, g)
        self.paint_fx(p)

    def paint_piles(self, p):
        s = self.season
        fill = QColor(246, 250, 255, 245) if s == "winter" else QColor(212, 226, 240, 225)
        p.setBrush(QBrush(fill))
        p.setPen(self.pile_pen)
        for sf in self.surfs:
            pile = sf.pile
            if max(pile) <= 0.4:
                continue
            n = len(pile)
            right = sf.left + sf.w
            for (a, b) in sf.segs:
                path = QPainterPath()
                path.moveTo(a, sf.top)
                i0 = max(0, int((a - sf.left) / COL))
                i1 = min(n - 1, int((b - sf.left) / COL) + 1)
                for i in range(i0, i1 + 1):
                    x = sf.left + i * COL
                    edge = max(0.0, min(1.0, (x - sf.left) / 14.0, (right - x) / 14.0))
                    path.lineTo(min(max(x, a), b), sf.top - pile[i] * edge)
                path.lineTo(b, sf.top)
                path.closeSubpath()
                p.drawPath(path)

    def p_snow(self, p, g):
        p.setPen(self.snow_outline)
        p.setBrush(self.snow_brush)
        big = []
        for q in g:
            if q.size > 3.4:
                big.append(q)
            else:
                r = q.size * 0.8
                p.drawEllipse(QPointF(q.x, q.y), r, r)
        for q in big:
            r = q.size * 1.5
            for pen in (self.flake_shadow, self.flake_pen):
                p.setPen(pen)
                for k in range(3):
                    a = q.rot + k * math.pi / 3
                    dx, dy = r * math.cos(a), r * math.sin(a)
                    p.drawLine(QLineF(q.x - dx, q.y - dy, q.x + dx, q.y + dy))

    def p_sleet(self, p, g):
        p.setPen(self.sleet_pen)
        p.setBrush(self.sleet_brush)
        for q in g:
            p.drawEllipse(QPointF(q.x, q.y), q.size * 0.85, q.size * 0.7)

    def p_rain(self, p, g):
        p.setPen(self.rain_pen)
        k = 0.022
        wv = self.wind * 0.8
        for q in g:
            vx = q.vx + wv
            p.drawLine(QLineF(q.x - vx * k, q.y - q.vy * k, q.x, q.y))

    def p_leaf(self, p, g):
        for q in g:
            col = LEAF_COLORS[q.col]
            p.setBrush(QBrush(col))
            outline = QPen(col.darker(150), 1.0)
            outline.setCosmetic(True)
            p.setPen(outline)
            p.save()
            p.translate(q.x, q.y)
            if q.hwnd:
                p.scale(1.0, 0.38)
                p.rotate(90 + q.rot)
                p.scale(q.size, q.size)
            else:
                p.rotate(q.rot)
                p.scale(q.size * (0.3 + 0.7 * abs(math.cos(q.flip))), q.size)
            p.drawPath(self.leaf_paths[q.shape])
            vein = QPen(col.darker(190), 1.0)
            vein.setCosmetic(True)
            p.setPen(vein)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(self.leaf_veins[q.shape])
            p.restore()

    def p_firefly(self, p, g):
        t = self.t
        for q in g:
            a = 0.5 + 0.5 * math.sin(t * q.vflip + q.phase)
            p.setOpacity(0.08 + 0.92 * a * a)
            sz = 26 * q.size
            p.drawPixmap(QRectF(q.x - sz / 2, q.y - sz / 2, sz, sz), self.glow, QRectF(0, 0, 40, 40))
        p.setOpacity(1.0)

    def p_fluff(self, p, g):
        shadow = QPen(QColor(90, 90, 90, 60), 1.0)
        pen = QPen(QColor(255, 253, 240, 230), 1.0)
        for q in g:
            r = q.size
            for pn, off in ((shadow, 1.0), (pen, 0.0)):
                p.setPen(pn)
                for k in range(8):
                    a = q.rot + k * math.pi / 4
                    p.drawLine(QLineF(q.x + off, q.y + off,
                                      q.x + off + r * math.cos(a), q.y + off + r * math.sin(a)))
            p.setBrush(QBrush(QColor(255, 253, 240, 240)))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QPointF(q.x, q.y), 1.3, 1.3)

    def p_butterfly(self, p, g):
        for q in g:
            col = BUTTERFLY_COLORS[q.col]
            s = q.size
            if q.t == 2:
                f = 0.22 + 0.12 * abs(math.cos(q.flip))
                ang = -math.pi / 2
            else:
                f = 0.12 + 0.88 * abs(math.cos(q.flip))
                ang = q.rot
            p.save()
            p.translate(q.x, q.y)
            p.rotate(math.degrees(ang) + 90)
            pen = QPen(col.darker(220), 0.9)
            pen.setCosmetic(True)
            p.setPen(pen)
            p.setBrush(QBrush(col))
            for sign in (-1, 1):
                p.save()
                p.scale(sign * f, 1.0)
                p.drawEllipse(QPointF(0.55 * s, -0.25 * s), 0.6 * s, 0.42 * s)
                p.setBrush(QBrush(col.darker(115)))
                p.drawEllipse(QPointF(0.4 * s, 0.38 * s), 0.38 * s, 0.3 * s)
                p.restore()
            p.setBrush(QBrush(QColor(40, 30, 30)))
            p.drawEllipse(QPointF(0, 0), 0.09 * s, 0.55 * s)
            p.restore()

    def p_acorn(self, p, g):
        p.setPen(Qt.PenStyle.NoPen)
        for q in g:
            if q.life > 0:
                p.setOpacity(min(1.0, q.life / 0.6))
            s = q.size
            p.setBrush(QBrush(QColor(156, 100, 44)))
            p.drawEllipse(QPointF(q.x, q.y - 4.4 * s), 3.4 * s, 4.6 * s)
            p.setBrush(QBrush(QColor(98, 62, 30)))
            p.drawEllipse(QPointF(q.x, q.y - 8.2 * s), 4.0 * s, 2.4 * s)
            p.setOpacity(1.0)

    def paint_fx(self, p):
        p.setPen(Qt.PenStyle.NoPen)
        for q in self.fx:
            if q.kind == "splash":
                a = int(200 * min(1.0, q.life / 0.2))
                p.setBrush(QBrush(QColor(190, 220, 250, a)))
                p.drawEllipse(QPointF(q.x, q.y), 1.2, 1.2)
            else:  # drip
                a = int(210 * min(1.0, q.life / 0.25))
                p.setBrush(QBrush(QColor(140, 190, 240, a)))
                p.drawEllipse(QPointF(q.x, q.y), 1.4, 2.4)


# =====================================================================
#  Прозрачное окно поверх всего
# =====================================================================
class Overlay(QWidget):
    def __init__(self, engine):
        flags = (Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint |
                 Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowTransparentForInput |
                 Qt.WindowType.WindowDoesNotAcceptFocus | Qt.WindowType.NoDropShadowWindowHint)
        super().__init__(None, flags)
        self.engine = engine
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def hwnd(self):
        return int(self.winId())

    def harden(self):
        h = self.hwnd()
        ex = user32.GetWindowLongW(h, GWL_EXSTYLE)
        user32.SetWindowLongW(h, GWL_EXSTYLE,
                              ex | WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE)
        self.to_top()

    def to_top(self):
        # HWND_TOPMOST, SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE
        user32.SetWindowPos(self.hwnd(), -1, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        self.engine.paint(p)
        p.end()


# =====================================================================
#  Окно настроек
# =====================================================================
STYLE = """
QWidget#root { background: #12151c; }
QWidget { color: #e6eaf2; font-family: 'Segoe UI'; font-size: 10pt; }
QLabel#title { font-size: 16pt; font-weight: 700; }
QLabel#sub { color: #8a94a8; }
QLabel#section { color: #7c879c; font-size: 8pt; font-weight: 700; }
QLabel#value { color: #9fb0cf; }
QFrame#card { background: #1a1f2b; border: 1px solid #262d3d; border-radius: 0.8em; }
QFrame#card QLabel, QFrame#card QCheckBox { background: transparent; }
QPushButton { background: #1f2533; border: 1px solid #2b3347; border-radius: 0.6em; padding: 0.5em 0.8em; }
QPushButton:hover { background: #272f42; }
QPushButton#season { padding: 0.7em 0.2em; }
QPushButton#season:checked { color: #ffffff; border-color: transparent; }
QPushButton#season[season="winter"]:checked { background: #3b82f6; }
QPushButton#season[season="spring"]:checked { background: #14a38b; }
QPushButton#season[season="summer"]:checked { background: #e08a00; }
QPushButton#season[season="autumn"]:checked { background: #d9541e; }
QPushButton#season[season="off"]:checked { background: #475569; }
QPushButton#danger:hover { background: #7f1d1d; border-color: #b91c1c; }
QCheckBox { spacing: 0.6em; background: transparent; }
QCheckBox::indicator { width: 1.15em; height: 1.15em; border-radius: 0.3em; border: 1px solid #3b455e; background: #141822; }
QCheckBox::indicator:checked { background: #3b82f6; border-color: #3b82f6; }
QSlider::groove:horizontal { height: 0.4em; background: #2b3347; border-radius: 0.2em; }
QSlider::sub-page:horizontal { background: #3b82f6; border-radius: 0.2em; }
QSlider::handle:horizontal { background: #ffffff; width: 1.1em; margin: -0.4em 0; border-radius: 0.55em; }
QComboBox { background: #1f2533; border: 1px solid #2b3347; border-radius: 0.5em; padding: 0.35em 0.6em; }
QComboBox QAbstractItemView { background: #1f2533; selection-background-color: #3b82f6; border: 1px solid #2b3347; }
"""


class SettingsWindow(QWidget):
    def __init__(self, ctl):
        super().__init__()
        self.ctl = ctl
        self.setObjectName("root")
        self.setWindowTitle("Сезонное настроение")
        self.setWindowIcon(emoji_icon("❄️"))
        fm = self.fontMetrics()
        m = fm.height()
        self.setMinimumWidth(fm.horizontalAdvance("M") * 46)

        root = QVBoxLayout(self)
        root.setContentsMargins(m, m, m, m)
        root.setSpacing(int(m * 0.7))

        title = QLabel("Сезонное настроение")
        title.setObjectName("title")
        sub = QLabel("Снег, дождь, бабочки и листья поверх рабочего стола Windows")
        sub.setObjectName("sub")
        root.addWidget(title)
        root.addWidget(sub)

        # --- сезон
        root.addWidget(self._section("СЕЗОН"))
        row = QHBoxLayout()
        row.setSpacing(int(m * 0.5))
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.btns = {}
        for key, name, emoji in SEASONS:
            b = QPushButton("%s\n%s" % (emoji, name))
            b.setObjectName("season")
            b.setProperty("season", key)
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setMinimumHeight(m * 3)
            b.clicked.connect(lambda _=False, k=key: ctl.choose_season(k))
            self.group.addButton(b)
            self.btns[key] = b
            row.addWidget(b)
        root.addLayout(row)
        self.cb_auto = QCheckBox("Выбирать сезон автоматически по дате")
        self.cb_auto.toggled.connect(lambda v: ctl.set("auto", v))
        root.addWidget(self.cb_auto)

        # --- эффекты
        root.addWidget(self._section("ЭФФЕКТЫ"))
        card, cl = self._card(m)
        self.sl_int, self.lb_int = self._slider(cl, "Количество", 5, 100, "intensity", lambda v: "%d%%" % v)
        self.sl_wind, self.lb_wind = self._slider(cl, "Ветер", -100, 100, "wind", self._wind_text)
        r = QHBoxLayout()
        r.addWidget(QLabel("Плавность"))
        self.cmb_fps = QComboBox()
        for v in (20, 30, 45, 60):
            self.cmb_fps.addItem("%d кадров/с" % v, v)
        self.cmb_fps.currentIndexChanged.connect(lambda _i: ctl.set("fps", self.cmb_fps.currentData()))
        r.addWidget(self.cmb_fps, 1)
        cl.addLayout(r)
        self.cb_settle = self._check(cl, "Снег и листья оседают на окнах и панели задач", "settle")
        self.cb_tint = self._check(cl, "Лёгкий оттенок экрана (зима и весна)", "tint")
        root.addWidget(card)

        # --- система
        root.addWidget(self._section("СИСТЕМА"))
        card2, cl2 = self._card(m)
        self.cb_all = self._check(cl2, "Показывать на всех мониторах", "all_monitors")
        self.cb_fs = self._check(cl2, "Прятать эффекты в играх и полноэкранном видео", "pause_fullscreen")
        self.cb_tray = self._check(cl2, "При закрытии окна сворачивать в трей", "minimize_to_tray")
        self.cb_auto_start = QCheckBox("Запускать вместе с Windows (сразу в трей)")
        self.cb_auto_start.toggled.connect(ctl.toggle_autostart)
        cl2.addWidget(self.cb_auto_start)
        root.addWidget(card2)

        btns = QHBoxLayout()
        b1 = QPushButton("Свернуть в трей")
        b1.clicked.connect(self.hide)
        b2 = QPushButton("Выйти полностью")
        b2.setObjectName("danger")
        b2.clicked.connect(ctl.quit)
        btns.addWidget(b1)
        btns.addWidget(b2)
        root.addLayout(btns)

        foot = QLabel("v%s" % VERSION)
        foot.setObjectName("sub")
        foot.setAlignment(Qt.AlignmentFlag.AlignRight)
        root.addWidget(foot)

        self.setStyleSheet(STYLE)

    @staticmethod
    def _section(text):
        lb = QLabel(text)
        lb.setObjectName("section")
        return lb

    @staticmethod
    def _card(m):
        card = QFrame()
        card.setObjectName("card")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(m, int(m * 0.8), m, int(m * 0.8))
        lay.setSpacing(int(m * 0.7))
        return card, lay

    @staticmethod
    def _wind_text(v):
        if v == 0:
            return "нет"
        return ("→ %d" % v) if v > 0 else ("← %d" % -v)

    def _slider(self, lay, label, lo, hi, key, fmt):
        r = QHBoxLayout()
        r.addWidget(QLabel(label))
        sl = QSlider(Qt.Orientation.Horizontal)
        sl.setRange(lo, hi)
        lb = QLabel("")
        lb.setObjectName("value")
        lb.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        lb.setMinimumWidth(self.fontMetrics().horizontalAdvance("M") * 6)

        def changed(v):
            lb.setText(fmt(v))
            self.ctl.set(key, v)

        sl.valueChanged.connect(changed)
        r.addWidget(sl, 1)
        r.addWidget(lb)
        lay.addLayout(r)
        sl._fmt = fmt
        return sl, lb

    def _check(self, lay, text, key):
        cb = QCheckBox(text)
        cb.toggled.connect(lambda v: self.ctl.set(key, v))
        lay.addWidget(cb)
        return cb

    def sync(self, s, active_season):
        widgets = [self.cb_auto, self.sl_int, self.sl_wind, self.cmb_fps, self.cb_settle, self.cb_all,
                   self.cb_fs, self.cb_tint, self.cb_tray, self.cb_auto_start]
        for w in widgets:
            w.blockSignals(True)
        self.cb_auto.setChecked(s["auto"])
        self.sl_int.setValue(s["intensity"])
        self.lb_int.setText(self.sl_int._fmt(s["intensity"]))
        self.sl_wind.setValue(s["wind"])
        self.lb_wind.setText(self.sl_wind._fmt(s["wind"]))
        i = self.cmb_fps.findData(s["fps"])
        self.cmb_fps.setCurrentIndex(i if i >= 0 else 1)
        self.cb_settle.setChecked(s["settle"])
        self.cb_all.setChecked(s["all_monitors"])
        self.cb_fs.setChecked(s["pause_fullscreen"])
        self.cb_tint.setChecked(s["tint"])
        self.cb_tray.setChecked(s["minimize_to_tray"])
        self.cb_auto_start.setChecked(get_autostart())
        for w in widgets:
            w.blockSignals(False)
        for key, b in self.btns.items():
            b.setChecked(key == active_season)

    def showEvent(self, e):
        super().showEvent(e)
        try:  # тёмный заголовок окна (Windows 10 2004+/11)
            v = ctypes.c_int(1)
            dwmapi.DwmSetWindowAttribute(int(self.winId()), 20, ctypes.byref(v), 4)
        except Exception:
            pass

    def closeEvent(self, e):
        if self.ctl.settings["minimize_to_tray"]:
            e.ignore()
            self.hide()
            self.ctl.tray_hint()
        else:
            e.accept()
            self.ctl.quit()


# =====================================================================
#  Контроллер приложения
# =====================================================================
class Controller:
    def __init__(self, app, start_hidden):
        self.app = app
        self.settings = load_settings()
        self.paused = False
        self.fullscreen = False
        self.hint_shown = False
        self.last = time.perf_counter()
        self.geom_key = None

        self.engine = Engine()
        self.overlay = Overlay(self.engine)
        self.window = SettingsWindow(self)

        # трей
        self.tray = QSystemTrayIcon(emoji_icon("❄️"), app)
        self.tray.setToolTip("Сезонное настроение")
        self.menu = QMenu()
        self.act_open = self.menu.addAction("Открыть настройки")
        self.act_open.triggered.connect(self.show_window)
        self.menu.addSeparator()
        self.season_group = QActionGroup(self.menu)
        self.season_actions = {}
        for key, name, emoji in SEASONS:
            a = self.menu.addAction("%s  %s" % (emoji, name))
            a.setCheckable(True)
            self.season_group.addAction(a)
            a.triggered.connect(lambda _=False, k=key: self.choose_season(k))
            self.season_actions[key] = a
        self.menu.addSeparator()
        self.act_pause = self.menu.addAction("Пауза")
        self.act_pause.triggered.connect(self.toggle_pause)
        self.menu.addSeparator()
        self.act_quit = self.menu.addAction("Выход")
        self.act_quit.triggered.connect(self.quit)
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(self.on_tray)
        self.tray.show()

        # таймеры
        self.save_timer = QTimer()
        self.save_timer.setSingleShot(True)
        self.save_timer.timeout.connect(lambda: save_settings(self.settings))

        self.frame_timer = QTimer()
        self.frame_timer.timeout.connect(self.tick)
        self.frame_timer.setTimerType(Qt.TimerType.PreciseTimer)

        # слежение за перетаскиванием окон: чаще, чем кадры анимации
        self.track_timer = QTimer()
        self.track_timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.track_timer.setInterval(10)
        self.track_timer.timeout.connect(self.track)
        self.track_timer.start()

        self.win_timer = QTimer()
        self.win_timer.setInterval(40)
        self.win_timer.timeout.connect(self.poll_windows)
        self.win_timer.start()

        self.watch_timer = QTimer()
        self.watch_timer.setInterval(500)
        self.watch_timer.timeout.connect(self.watchdog)
        self.watch_timer.start()

        app.screenAdded.connect(lambda _s: self.apply())
        app.screenRemoved.connect(lambda _s: self.apply())
        app.primaryScreenChanged.connect(lambda _s: self.apply())
        app.aboutToQuit.connect(self.cleanup)

        self.apply()
        if not start_hidden:
            self.show_window()

    # ---------- настройки ----------
    def effective_season(self):
        return season_by_date() if self.settings["auto"] else self.settings["season"]

    def set(self, key, value):
        self.settings[key] = value
        self.save_timer.start(500)
        self.apply()

    def choose_season(self, key):
        self.settings["auto"] = False
        self.settings["season"] = key
        self.save_timer.start(500)
        self.apply()

    def toggle_autostart(self, v):
        set_autostart(v)

    def toggle_pause(self):
        self.paused = not self.paused
        self.act_pause.setText("Продолжить" if self.paused else "Пауза")
        self.refresh_visibility()

    # ---------- применение ----------
    def apply(self):
        s = self.settings
        season = self.effective_season()
        self.engine.set_season(season)
        self.engine.intensity = s["intensity"]
        self.engine.wind = float(s["wind"])
        self.engine.settle = s["settle"]
        self.engine.tint = s["tint"]
        if not s["settle"]:
            self.engine.clear_piles()
        self.frame_timer.start(max(8, int(1000 / max(5, s["fps"]))))
        self.refresh_geometry()
        self.refresh_visibility()
        self.window.sync(s, "off" if season == "off" else season)
        emoji = {k: e for k, _n, e in SEASONS}[season]
        self.tray.setIcon(emoji_icon(emoji))
        self.window.setWindowIcon(emoji_icon(emoji))
        self.season_actions[season].setChecked(True)

    def screens_global(self):
        return [(g.left(), g.top(), g.left() + g.width(), g.top() + g.height())
                for g in (sc.geometry() for sc in QGuiApplication.screens())]

    def refresh_geometry(self):
        screens = QGuiApplication.screens()
        primary = QGuiApplication.primaryScreen()
        if self.settings["all_monitors"]:
            rect = QRect()
            for sc in screens:
                rect = rect.united(sc.geometry())
        else:
            rect = primary.geometry()
        pg = primary.geometry()
        key = (rect.x(), rect.y(), rect.width(), rect.height(), pg.x(), pg.y(), pg.width(), pg.height())
        if key != self.geom_key:
            self.geom_key = key
            self.overlay.setGeometry(rect)
            self.engine.set_area(rect.x(), rect.y(), rect.width(), rect.height(),
                                 (pg.x(), pg.y(), pg.width(), pg.height()))

    def refresh_visibility(self):
        want = (self.engine.season != "off" and not self.paused and not self.fullscreen)
        if want and not self.overlay.isVisible():
            self.overlay.show()
            self.overlay.harden()
        elif not want and self.overlay.isVisible():
            self.overlay.hide()

    # ---------- таймеры ----------
    def tick(self):
        now = time.perf_counter()
        dt = min(now - self.last, 0.06)
        self.last = now
        if not self.overlay.isVisible():
            return
        self.engine.step(dt)
        self.overlay.update()

    def track(self):
        if self.overlay.isVisible() and self.engine.track(get_rect):
            self.overlay.update()

    def poll_windows(self):
        if not self.overlay.isVisible():
            return
        self.engine.update_surfaces(get_windows(self.overlay.hwnd()))

    def watchdog(self):
        fs = False
        if self.settings["pause_fullscreen"] and self.engine.season != "off":
            fs = is_fullscreen_app(self.screens_global(), self.overlay.hwnd())
        if fs != self.fullscreen:
            self.fullscreen = fs
            self.refresh_visibility()
        if self.overlay.isVisible():
            self.overlay.to_top()  # чтобы панель задач не перекрывала снег
        if self.settings["auto"] and self.effective_season() != self.engine.season:
            self.apply()

    # ---------- окно / трей ----------
    def show_window(self):
        self.window.sync(self.settings, self.effective_season())
        self.window.show()
        self.window.raise_()
        self.window.activateWindow()

    def on_tray(self, reason):
        if reason in (QSystemTrayIcon.ActivationReason.DoubleClick,
                      QSystemTrayIcon.ActivationReason.Trigger):
            self.show_window()

    def tray_hint(self):
        if not self.hint_shown:
            self.hint_shown = True
            self.tray.showMessage("Работаю в трее",
                                  "Эффекты продолжаются. Клик по значку в трее — настройки.",
                                  QSystemTrayIcon.MessageIcon.Information, 3000)

    def cleanup(self):
        save_settings(self.settings)
        self.tray.hide()
        self.overlay.hide()

    def quit(self):
        self.cleanup()
        self.app.quit()


def main():
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName(APP_NAME)
    app.setStyle("Fusion")

    lock = QLockFile(QDir.temp().filePath("season_overlay.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(100):
        QMessageBox.information(None, "Сезонное настроение",
                                "Программа уже запущена — ищи её значок в трее.")
        return 0

    if not QSystemTrayIcon.isSystemTrayAvailable():
        QMessageBox.warning(None, "Сезонное настроение", "Системный трей недоступен.")

    ctl = Controller(app, start_hidden="--hidden" in sys.argv)
    code = app.exec()
    lock.unlock()
    return code


if __name__ == "__main__":
    sys.exit(main())
