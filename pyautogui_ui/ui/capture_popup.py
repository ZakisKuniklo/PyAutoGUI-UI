"""Popup modal de captura interativa de coordenadas (X, Y) em tempo real."""

from __future__ import annotations

import tkinter as tk
from typing import Callable

from .icons import draw_icon
from .theme import Theme, mono_font, ui_font
from .widgets import RoundedButton


class CoordinateCapturePopup(tk.Toplevel):
    """Janela compacta (-topmost apenas enquanto aberta) com polling de 30ms das coordenadas do mouse."""

    def __init__(
        self,
        parent: tk.Misc,
        get_position_fn: Callable[[], tuple[int, int]],
        title: str = "Capturar Posição do Mouse",
    ) -> None:
        super().__init__(parent)
        self._get_position_fn = get_position_fn
        self._after_id: str | None = None
        self._current_pos: tuple[int, int] = (0, 0)
        self.result: tuple[int, int] | None = None

        self.title(title)
        self.configure(bg=Theme.BG_PANEL)
        self.resizable(False, False)

        width, height = 370, 185
        self._center_window(width, height)

        # -topmost apenas enquanto este popup existir
        try:
            self.attributes("-topmost", True)
        except tk.TclError:
            pass
        self.transient(parent.winfo_toplevel())
        self.grab_set()

        # Conteúdo
        container = tk.Frame(self, bg=Theme.BG_PANEL, padx=16, pady=14)
        container.pack(fill="both", expand=True)

        header = tk.Frame(container, bg=Theme.BG_PANEL)
        header.pack(fill="x")
        icon_cv = tk.Canvas(header, width=22, height=22, bg=Theme.BG_PANEL, highlightthickness=0, bd=0)
        draw_icon(icon_cv, "target", 11, 11, size=16, color=Theme.ACCENT_MOUSE)
        icon_cv.pack(side="left", padx=(0, 8))

        tk.Label(
            header,
            text=title,
            bg=Theme.BG_PANEL,
            fg=Theme.TEXT_PRIMARY,
            font=ui_font(11, "bold"),
            anchor="w",
        ).pack(side="left", fill="x", expand=True)

        tk.Label(
            container,
            text=(
                "Posicione o cursor no ponto desejado e pressione\n"
                "Espaço ou Enter para confirmar (Esc para cancelar)."
            ),
            bg=Theme.BG_PANEL,
            fg=Theme.TEXT_SECONDARY,
            font=ui_font(9),
            justify="center",
        ).pack(pady=(8, 10))

        # Visor de coordenadas em destaque
        coord_box = tk.Frame(
            container,
            bg=Theme.BG_INPUT,
            highlightthickness=1,
            highlightbackground=Theme.ACCENT_MOUSE,
            padx=12,
            pady=8,
        )
        coord_box.pack(fill="x", pady=(0, 10))

        self._coord_label = tk.Label(
            coord_box,
            text="X:  0000    Y:  0000",
            bg=Theme.BG_INPUT,
            fg=Theme.BORDER_RUNNING,
            font=mono_font(18, "bold"),
        )
        self._coord_label.pack()

        btn_row = tk.Frame(container, bg=Theme.BG_PANEL)
        btn_row.pack(fill="x")
        RoundedButton(
            btn_row,
            text="Cancelar (Esc)",
            command=self._cancel,
            bg_color=Theme.BG_BUTTON,
            hover_color=Theme.BG_BUTTON_HOVER,
            height=30,
            width=130,
            font_size=9,
            parent_bg=Theme.BG_PANEL,
        ).pack(side="right")

        # Bindings multiplataforma (Windows e Linux)
        self.bind("<space>", self._confirm)
        self.bind("<Return>", self._confirm)
        self.bind("<KP_Enter>", self._confirm)
        self.bind("<Escape>", self._cancel)
        self.protocol("WM_DELETE_WINDOW", self._cancel)

        self.focus_force()
        self._poll()

    def _center_window(self, width: int, height: int) -> None:
        self.update_idletasks()
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        x = max(20, (sw - width) // 2)
        y = max(20, (sh - height) // 2)
        self.geometry(f"{width}x{height}+{x}+{y}")

    def _poll(self) -> None:
        try:
            x, y = self._get_position_fn()
            self._current_pos = (int(x), int(y))
            self._coord_label.configure(text=f"X: {x:>5d}    Y: {y:>5d}")
        except Exception:
            pass
        if self.winfo_exists():
            self._after_id = self.after(30, self._poll)

    def _cleanup(self) -> None:
        if self._after_id is not None:
            try:
                self.after_cancel(self._after_id)
            except tk.TclError:
                pass
            self._after_id = None
        try:
            self.grab_release()
        except tk.TclError:
            pass
        try:
            self.destroy()
        except tk.TclError:
            pass

    def _confirm(self, _event: tk.Event | None = None) -> None:
        self.result = self._current_pos
        self._cleanup()

    def _cancel(self, _event: tk.Event | None = None) -> None:
        self.result = None
        self._cleanup()


def capture_coordinates(
    parent: tk.Misc,
    get_position_fn: Callable[[], tuple[int, int]],
    title: str = "Capturar Posição do Mouse",
) -> tuple[int, int] | None:
    """Abre o popup modal de captura e retorna (x, y) ou None se cancelado."""
    popup = CoordinateCapturePopup(parent, get_position_fn, title=title)
    parent.wait_window(popup)
    return popup.result
