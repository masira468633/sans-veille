"""Sans Veille — petite fenêtre qui empêche Windows de se mettre en veille.

Windows uniquement. Aucune dépendance : Python 3 + tkinter + ctypes.
"""
from __future__ import annotations

import ctypes
import math
import sys
import time
import tkinter as tk
from tkinter import font as tkfont
from tkinter import messagebox

# --- API Windows -----------------------------------------------------------

ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001
ES_DISPLAY_REQUIRED = 0x00000002

SPI_GETWORKAREA = 0x0030
SWP_NOSIZE = 0x0001
SWP_NOZORDER = 0x0004
SWP_NOACTIVATE = 0x0010

DWMWA_USE_IMMERSIVE_DARK_MODE = 20
DWMWA_WINDOW_CORNER_PREFERENCE = 33
DWMWA_BORDER_COLOR = 34
DWMWA_CAPTION_COLOR = 35
DWMWA_TEXT_COLOR = 36

_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_SetThreadExecutionState = _kernel32.SetThreadExecutionState
_SetThreadExecutionState.argtypes = [ctypes.c_uint]
_SetThreadExecutionState.restype = ctypes.c_uint

_user32 = ctypes.windll.user32
_dwmapi = ctypes.windll.dwmapi


def _set_execution_state(flags: int) -> bool:
    return bool(_SetThreadExecutionState(flags))


class _RECT(ctypes.Structure):
    _fields_ = [
        ("left", ctypes.c_long),
        ("top", ctypes.c_long),
        ("right", ctypes.c_long),
        ("bottom", ctypes.c_long),
    ]


# --- Charte graphique ------------------------------------------------------

BG = "#0a0c11"
SURFACE = "#12161f"
SURFACE_HI = "#181d29"
BORDER = "#232a3a"
TRACK = "#2b3345"
TEXT = "#eef1f6"
MUTED = "#8b93a7"
DIM = "#5b6475"
ACCENT = "#34d399"
DANGER = "#f87171"


def _mix(color_a: str, color_b: str, amount: float) -> str:
    """Mélange deux couleurs #rrggbb (amount 0 = a, 1 = b)."""
    ca = [int(color_a[i : i + 2], 16) for i in (1, 3, 5)]
    cb = [int(color_b[i : i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * amount):02x}" for x, y in zip(ca, cb))


def _colorref(color: str) -> int:
    r, g, b = (int(color[i : i + 2], 16) for i in (1, 3, 5))
    return r | (g << 8) | (b << 16)


def _enable_dpi_awareness() -> None:
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


class SansVeille(tk.Tk):
    W = 320          # largeur logique (96 dpi)
    H = 460          # hauteur logique
    PAD = 18
    REASSERT_EVERY = 30
    ACTIONS = ("power", "row_display", "row_auto", "minus", "plus")

    def __init__(self) -> None:
        super().__init__()
        self.title("Sans Veille")
        self.configure(bg=BG)
        self.resizable(False, False)
        self.attributes("-topmost", True)

        self.scale = max(1.0, self.winfo_fpixels("1i") / 96.0)

        self.active = False
        self.started_at: float | None = None
        self._elapsed = 0
        self.keep_display = tk.BooleanVar(value=False)
        self.auto_enabled = tk.BooleanVar(value=False)
        self.auto_after_min = tk.IntVar(value=30)
        self._ticks_since_assert = 0
        self._notice: str | None = None
        self._notice_job: str | None = None
        self._hover: str | None = None

        self._build_fonts()
        self._build_canvas()
        self._bind_events()
        self._apply_window_style()
        self._place_window()
        self._render()

        self.protocol("WM_DELETE_WINDOW", self._quit)
        self.after(1000, self._tick)

    # --- mise en place ----------------------------------------------------

    def px(self, value: float) -> int:
        return int(round(value * self.scale))

    def _build_fonts(self) -> None:
        families = set(tkfont.families())
        family = next(
            (f for f in ("Segoe UI Variable Display", "Segoe UI") if f in families),
            "TkDefaultFont",
        )

        def make(size: int, weight: str = "normal") -> tkfont.Font:
            return tkfont.Font(family=family, size=size, weight=weight)

        self.f_brand = make(11, "bold")
        self.f_timer = make(26, "bold")
        self.f_caption = make(10)
        self.f_label = make(10)
        self.f_value = make(10, "bold")
        self.f_pill = make(8, "bold")
        self.f_footer = make(8)

    def _build_canvas(self) -> None:
        self.canvas = tk.Canvas(
            self,
            width=self.px(self.W),
            height=self.px(self.H),
            bg=BG,
            highlightthickness=0,
            bd=0,
        )
        self.canvas.pack()
        try:
            self.iconphoto(True, self._make_icon())
        except Exception:
            pass

    def _make_icon(self) -> tk.PhotoImage:
        size = 32
        img = tk.PhotoImage(width=size, height=size)
        rows = []
        for y in range(size):
            row = []
            for x in range(size):
                dx, dy = x - 15.5, y - 15.5
                dist = math.hypot(dx, dy)
                angle = math.degrees(math.atan2(-dy, dx)) % 360
                if 9.5 <= dist <= 12.5 and not 58 <= angle <= 122:
                    row.append(ACCENT)
                elif dist <= 12.5:
                    row.append(SURFACE)
                else:
                    row.append(BG)
            rows.append("{" + " ".join(row) + "}")
        img.put(" ".join(rows))
        return img

    def _bind_events(self) -> None:
        self.canvas.bind("<Button-1>", self._on_click)
        self.canvas.bind("<Motion>", self._on_motion)
        self.canvas.bind("<Leave>", lambda _e: self._set_hover(None))
        self.bind("<space>", lambda _e: self.toggle())
        self.bind("<Return>", lambda _e: self.toggle())

    def _apply_window_style(self) -> None:
        self.update_idletasks()
        hwnd = self._hwnd()
        for index, value in (
            (DWMWA_USE_IMMERSIVE_DARK_MODE, 1),
            (DWMWA_WINDOW_CORNER_PREFERENCE, 2),
            (DWMWA_BORDER_COLOR, _colorref(BORDER)),
            (DWMWA_CAPTION_COLOR, _colorref(BG)),
            (DWMWA_TEXT_COLOR, _colorref(TEXT)),
        ):
            data = ctypes.c_int(value)
            try:
                _dwmapi.DwmSetWindowAttribute(hwnd, index, ctypes.byref(data), ctypes.sizeof(data))
            except Exception:
                pass

    def _place_window(self) -> None:
        self.update_idletasks()
        left, top, right, bottom = self._work_area()
        margin = 24
        rect = self._window_rect(self._hwnd())
        if rect is None:
            return
        x = max(left, right - (rect[2] - rect[0]) - margin)
        y = max(top, bottom - (rect[3] - rect[1]) - margin)
        _user32.SetWindowPos(
            self._hwnd(), 0, x, y, 0, 0, SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE
        )

    def _hwnd(self) -> int:
        return _user32.GetParent(self.winfo_id())

    def _window_rect(self, hwnd: int) -> tuple[int, int, int, int] | None:
        try:
            rect = _RECT()
            if _user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                return rect.left, rect.top, rect.right, rect.bottom
        except Exception:
            pass
        return None

    def _work_area(self) -> tuple[int, int, int, int]:
        """Zone utile de l'écran principal (barre des tâches exclue)."""
        try:
            rect = _RECT()
            if _user32.SystemParametersInfoW(SPI_GETWORKAREA, 0, ctypes.byref(rect), 0):
                return rect.left, rect.top, rect.right, rect.bottom
        except Exception:
            pass
        return 0, 0, self.winfo_screenwidth(), self.winfo_screenheight()

    # --- interactions -----------------------------------------------------

    def _hit(self, x: int, y: int) -> str | None:
        for item in reversed(self.canvas.find_overlapping(x, y, x, y)):
            for tag in self.canvas.gettags(item):
                if tag in self.ACTIONS:
                    return tag
        return None

    def _on_motion(self, event: tk.Event) -> None:
        self._set_hover(self._hit(event.x, event.y))

    def _set_hover(self, action: str | None) -> None:
        if action != self._hover:
            self._hover = action
            self.canvas.configure(cursor="hand2" if action else "")
            self._render()

    def _on_click(self, event: tk.Event) -> None:
        action = self._hit(event.x, event.y)
        handlers = {
            "power": self.toggle,
            "row_display": self._toggle_display,
            "row_auto": self._toggle_auto,
            "minus": lambda: self._bump(-5),
            "plus": lambda: self._bump(5),
        }
        handler = handlers.get(action)
        if handler is not None:
            handler()

    def toggle(self) -> None:
        self.set_active(not self.active)

    def _toggle_display(self) -> None:
        self.keep_display.set(not self.keep_display.get())
        if self.active:
            self._apply_flags()
        self._render()

    def _toggle_auto(self) -> None:
        self.auto_enabled.set(not self.auto_enabled.get())
        self._render()

    def _bump(self, delta: int) -> None:
        if not self.auto_enabled.get():
            return
        self.auto_after_min.set(max(5, min(720, self._auto_value() + delta)))
        if self.active and self._elapsed >= self._auto_minutes() * 60:
            self._on_auto_stop()
        else:
            self._render()

    # --- logique ----------------------------------------------------------

    def set_active(self, active: bool) -> None:
        if active == self.active:
            return
        if active:
            if not self._apply_flags():
                messagebox.showerror("Sans Veille", "Impossible de bloquer la mise en veille.")
                return
            self.started_at = time.monotonic()
            self._elapsed = 0
            self._ticks_since_assert = 0
            self._clear_notice()
        else:
            self._release()
            self.started_at = None
            self._elapsed = 0
        self.active = active
        self._render()

    def _flags(self) -> int:
        flags = ES_CONTINUOUS | ES_SYSTEM_REQUIRED
        if self.keep_display.get():
            flags |= ES_DISPLAY_REQUIRED
        return flags

    def _apply_flags(self) -> bool:
        return _set_execution_state(self._flags())

    def _release(self) -> None:
        _set_execution_state(ES_CONTINUOUS)

    def _tick(self) -> None:
        if self.active and self.started_at is not None:
            self._elapsed = int(time.monotonic() - self.started_at)
            self.canvas.itemconfigure("timer", text=self._fmt(self._elapsed))
            minutes = self._auto_minutes()
            if minutes and self._elapsed >= minutes * 60:
                self._on_auto_stop()
            else:
                self._ticks_since_assert += 1
                if self._ticks_since_assert >= self.REASSERT_EVERY:
                    self._ticks_since_assert = 0
                    self._apply_flags()
        self.after(1000, self._tick)

    def _auto_value(self) -> int:
        try:
            return max(5, min(720, int(self.auto_after_min.get())))
        except (tk.TclError, ValueError):
            return 30

    def _auto_minutes(self) -> int:
        return self._auto_value() if self.auto_enabled.get() else 0

    def _on_auto_stop(self) -> None:
        self.set_active(False)
        self._notice = "Arrêt automatique — veille réactivée"
        self._notice_job = self.after(6000, self._clear_notice)
        self._render()

    def _clear_notice(self) -> None:
        if self._notice_job is not None:
            try:
                self.after_cancel(self._notice_job)
            except tk.TclError:
                pass
            self._notice_job = None
        if self._notice is not None:
            self._notice = None
            self._render()

    def _quit(self) -> None:
        self._release()
        self.destroy()

    @staticmethod
    def _fmt(seconds: int) -> str:
        return f"{seconds // 3600:02d}:{seconds % 3600 // 60:02d}:{seconds % 60:02d}"

    # --- rendu ------------------------------------------------------------

    def _render(self) -> None:
        self.canvas.delete("all")
        self._draw_header()
        self._draw_hero()
        self._draw_rows()
        self._draw_footer()

    def _rounded(self, x1: float, y1: float, x2: float, y2: float, radius: float, **kw):
        r = self.px(radius)
        x1, y1, x2, y2 = self.px(x1), self.px(y1), self.px(x2), self.px(y2)
        points = [
            x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
            x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
            x1, y2, x1, y2 - r, x1, y1 + r, x1, y1,
        ]
        return self.canvas.create_polygon(points, smooth=True, **kw)

    def _draw_header(self) -> None:
        c = self.canvas
        w, pad = self.W, self.PAD
        c.create_text(self.px(pad), self.px(26), text="Sans Veille", anchor="w",
                      font=self.f_brand, fill=TEXT)

        x2 = w - pad
        x1 = x2 - 78
        y1, y2 = 14, 38
        if self.active:
            fill = _mix(SURFACE, ACCENT, 0.16)
            line = _mix(SURFACE, ACCENT, 0.38)
            fg = _mix(ACCENT, TEXT, 0.35)
        else:
            fill, line, fg = SURFACE, BORDER, MUTED
        self._rounded(x1, y1, x2, y2, 12, fill=fill, outline=line, width=self.px(1))
        c.create_oval(self.px(x1 + 11), self.px(23), self.px(x1 + 17), self.px(29),
                      fill=ACCENT if self.active else DIM, outline="")
        c.create_text(self.px(x1 + 23), self.px(26),
                      text="ACTIF" if self.active else "INACTIF", anchor="w",
                      font=self.f_pill, fill=fg)

    def _draw_hero(self) -> None:
        c = self.canvas
        w, pad = self.W, self.PAD
        self._rounded(pad, 48, w - pad, 272, 18, fill=SURFACE,
                      outline=BORDER, width=self.px(1))

        cx = w / 2
        c.create_text(self.px(cx), self.px(90), text=self._fmt(self._elapsed),
                      font=self.f_timer, fill=TEXT, tags="timer")
        c.create_text(self.px(cx), self.px(122),
                      text="Veille bloquée" if self.active else "Veille autorisée",
                      font=self.f_caption, fill=ACCENT if self.active else MUTED)
        self._draw_power(cx, 200, 42)

    def _draw_power(self, cx: float, cy: float, radius: float) -> None:
        c = self.canvas
        hovered = self._hover == "power"
        if self.active:
            for extra, amount in ((13, 0.05), (10, 0.09), (7, 0.15)):
                c.create_oval(
                    self.px(cx - radius - extra), self.px(cy - radius - extra),
                    self.px(cx + radius + extra), self.px(cy + radius + extra),
                    fill=_mix(SURFACE, ACCENT, amount), outline="",
                )
            fill = _mix(ACCENT, "#ffffff", 0.12) if hovered else ACCENT
            outline, glyph = "", BG
        else:
            fill = _mix(SURFACE_HI, TEXT, 0.08) if hovered else SURFACE_HI
            outline, glyph = BORDER, TEXT if hovered else MUTED

        c.create_oval(self.px(cx - radius), self.px(cy - radius),
                      self.px(cx + radius), self.px(cy + radius),
                      fill=fill, outline=outline, width=self.px(1), tags="power")

        gr = radius * 0.45
        c.create_arc(self.px(cx - gr), self.px(cy - gr),
                     self.px(cx + gr), self.px(cy + gr),
                     start=120, extent=300, style="arc",
                     outline=glyph, width=self.px(2.5), tags="power")
        c.create_line(self.px(cx), self.px(cy - gr - 4), self.px(cx), self.px(cy + 2),
                      fill=glyph, width=self.px(2.5), capstyle="round", tags="power")

    def _draw_rows(self) -> None:
        w, pad = self.W, self.PAD

        y1, y2 = 284, 326
        cy = (y1 + y2) / 2
        self._row_bg(y1, y2, "row_display", self._hover == "row_display")
        self._row_label(pad + 14, cy, "Garder l'écran allumé", "row_display")
        self._draw_toggle(w - pad - 14, cy, self.keep_display.get(), "row_display")

        y1, y2 = 334, 376
        cy = (y1 + y2) / 2
        self._row_bg(y1, y2, "row_auto", self._hover == "row_auto")
        self._row_label(pad + 14, cy, "Arrêt automatique", "row_auto")
        self._draw_toggle(w - pad - 14, cy, self.auto_enabled.get(), "row_auto")

        y1, y2 = 384, 426
        cy = (y1 + y2) / 2
        enabled = bool(self.auto_enabled.get())
        self._rounded(pad, y1, w - pad, y2, 12, fill=SURFACE,
                      outline=BORDER, width=self.px(1))
        self._row_label(pad + 14, cy, "Durée", None, dim=not enabled)
        self._draw_stepper(w - pad - 12, w - pad - 12 - 104, cy, enabled)

    def _row_bg(self, y1: float, y2: float, tag: str, hovered: bool) -> None:
        self._rounded(self.PAD, y1, self.W - self.PAD, y2, 12,
                      fill=SURFACE_HI if hovered else SURFACE,
                      outline=BORDER, width=self.px(1), tags=tag)

    def _row_label(self, x: float, cy: float, text: str, tag: str | None,
                   dim: bool = False) -> None:
        self.canvas.create_text(
            self.px(x), self.px(cy), text=text, anchor="w", font=self.f_label,
            fill=DIM if dim else TEXT, tags=tag or (),
        )

    def _draw_toggle(self, right: float, cy: float, on: bool, tag: str) -> None:
        width, height = 40, 22
        x1, x2 = right - width, right
        y1, y2 = cy - height / 2, cy + height / 2
        self._rounded(x1, y1, x2, y2, height / 2,
                      fill=ACCENT if on else TRACK, outline="", tags=tag)
        knob = 16
        kx = x2 - 3 - knob if on else x1 + 3
        self.canvas.create_oval(
            self.px(kx), self.px(cy - knob / 2),
            self.px(kx + knob), self.px(cy + knob / 2),
            fill="#ffffff", outline="", tags=tag,
        )

    def _draw_stepper(self, x2: float, x1: float, cy: float, enabled: bool) -> None:
        c = self.canvas
        y1, y2 = cy - 13, cy + 13
        self._rounded(x1, y1, x2, y2, 13, fill=BG,
                      outline=BORDER, width=self.px(1))
        c.create_text(self.px((x1 + x2) / 2), self.px(cy),
                      text=f"{self._auto_value()} min", font=self.f_value,
                      fill=TEXT if enabled else DIM)

        for tag, gx, glyph in (("minus", x1 + 18, "−"), ("plus", x2 - 18, "+")):
            hovered = enabled and self._hover == tag
            c.create_oval(self.px(gx - 11), self.px(cy - 11), self.px(gx + 11), self.px(cy + 11),
                          fill=_mix(BG, ACCENT, 0.22) if hovered else BG,
                          outline="", tags=tag)
            c.create_text(self.px(gx), self.px(cy), text=glyph, font=self.f_value,
                          fill=ACCENT if hovered else (TEXT if enabled else DIM), tags=tag)

    def _draw_footer(self) -> None:
        self.canvas.create_text(
            self.px(self.W / 2), self.px(446),
            text=self._notice or "Fermer la fenêtre libère la veille.",
            font=self.f_footer, fill=DANGER if self._notice else DIM,
        )


def main() -> None:
    _enable_dpi_awareness()
    app = SansVeille()
    if "--selftest" in sys.argv:
        app.set_active(True)
        app.after(1200, app.set_active, False)
        app.after(1600, app.destroy)
    app.mainloop()
    _set_execution_state(ES_CONTINUOUS)


if __name__ == "__main__":
    main()
