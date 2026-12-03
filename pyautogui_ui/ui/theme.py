"""Tema escuro centralizado, seleção de fontes portável (Windows/Linux) e estilos ttk."""

from __future__ import annotations

import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk
from typing import Any


class Theme:
    # Paleta oficial (PRD v1.1)
    BG_ROOT = "#111317"
    BG_PANEL = "#181B21"
    BG_CARD = "#20242C"
    BG_CARD_HOVER = "#272C36"
    BG_CARD_SELECTED = "#253042"
    BG_CARD_RUNNING = "#1B2D48"
    BG_INPUT = "#14171D"
    BG_BUTTON = "#262B36"
    BG_BUTTON_HOVER = "#323846"

    BORDER_SUBTLE = "#2D333F"
    BORDER_SELECTED = "#4B6A9B"
    BORDER_RUNNING = "#60A5FA"

    TEXT_PRIMARY = "#F3F4F6"
    TEXT_SECONDARY = "#9CA3AF"
    TEXT_MUTED = "#6B7280"

    ACCENT_MOUSE = "#3B82F6"
    ACCENT_MOUSE_HOVER = "#2563EB"
    ACCENT_MOUSE_BG = "#1A2740"

    ACCENT_TEXT = "#10B981"
    ACCENT_TEXT_HOVER = "#059669"
    ACCENT_TEXT_BG = "#132E26"

    ACCENT_KEY = "#A855F7"
    ACCENT_KEY_HOVER = "#9333EA"
    ACCENT_KEY_BG = "#2A1B3D"

    ACCENT_WAIT = "#F59E0B"
    ACCENT_WAIT_HOVER = "#D97706"
    ACCENT_WAIT_BG = "#332612"

    ACCENT_DANGER = "#EF4444"
    ACCENT_DANGER_HOVER = "#DC2626"
    ACCENT_DANGER_BG = "#3B191C"

    # Dimensões padrão
    WINDOW_WIDTH = 1220
    WINDOW_HEIGHT = 740
    WINDOW_MIN_WIDTH = 1000
    WINDOW_MIN_HEIGHT = 640
    PALETTE_WIDTH = 215
    RIGHT_PANEL_WIDTH = 365

    # Famílias de fontes resolvidas dinamicamente no boot
    FONT_UI = "TkDefaultFont"
    FONT_MONO = "TkFixedFont"


BLOCK_VISUALS: dict[str, dict[str, str]] = {
    "click": {"badge": "CLIQUE", "color": Theme.ACCENT_MOUSE, "bg": Theme.ACCENT_MOUSE_BG, "icon": "click"},
    "move": {"badge": "MOVER", "color": Theme.ACCENT_MOUSE, "bg": Theme.ACCENT_MOUSE_BG, "icon": "move"},
    "drag": {"badge": "ARRASTAR", "color": Theme.ACCENT_MOUSE, "bg": Theme.ACCENT_MOUSE_BG, "icon": "drag"},
    "scroll": {"badge": "ROLAGEM", "color": Theme.ACCENT_MOUSE, "bg": Theme.ACCENT_MOUSE_BG, "icon": "scroll"},
    "type_text": {"badge": "TEXTO", "color": Theme.ACCENT_TEXT, "bg": Theme.ACCENT_TEXT_BG, "icon": "type_text"},
    "hotkey": {"badge": "ATALHO", "color": Theme.ACCENT_KEY, "bg": Theme.ACCENT_KEY_BG, "icon": "hotkey"},
    "wait": {"badge": "ESPERA", "color": Theme.ACCENT_WAIT, "bg": Theme.ACCENT_WAIT_BG, "icon": "wait"},
}


def init_fonts(root: tk.Misc) -> None:
    """Seleciona dinamicamente fontes portáveis para Windows e Linux."""
    try:
        available = set(tkfont.families(root))
    except tk.TclError:
        available = set()

    for candidate in ("Segoe UI", "Ubuntu", "DejaVu Sans", "Liberation Sans", "Helvetica", "Arial"):
        if candidate in available:
            Theme.FONT_UI = candidate
            break
    else:
        Theme.FONT_UI = "TkDefaultFont"

    for candidate in ("Consolas", "DejaVu Sans Mono", "Ubuntu Mono", "Liberation Mono", "Courier New"):
        if candidate in available:
            Theme.FONT_MONO = candidate
            break
    else:
        Theme.FONT_MONO = "TkFixedFont"


def ui_font(size: int = 10, weight: str = "normal") -> tuple[str, int, str]:
    return (Theme.FONT_UI, size, weight)


def mono_font(size: int = 10, weight: str = "normal") -> tuple[str, int, str]:
    return (Theme.FONT_MONO, size, weight)


def configure_ttk_styles(root: tk.Misc) -> None:
    """Configura tema escuro coeso para widgets ttk usando 'clam' (Windows e Linux)."""
    init_fonts(root)
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    style.configure(
        "Dark.TCombobox",
        fieldbackground=Theme.BG_INPUT,
        background=Theme.BG_BUTTON,
        foreground=Theme.TEXT_PRIMARY,
        arrowcolor=Theme.TEXT_PRIMARY,
        bordercolor=Theme.BORDER_SUBTLE,
        lightcolor=Theme.BORDER_SUBTLE,
        darkcolor=Theme.BORDER_SUBTLE,
        selectbackground=Theme.ACCENT_MOUSE,
        selectforeground=Theme.TEXT_PRIMARY,
    )
    style.map(
        "Dark.TCombobox",
        fieldbackground=[("readonly", Theme.BG_INPUT), ("disabled", Theme.BG_PANEL)],
        foreground=[("readonly", Theme.TEXT_PRIMARY), ("disabled", Theme.TEXT_MUTED)],
        background=[("active", Theme.BG_BUTTON_HOVER)],
    )

    # Popup dropdown colors para ttk.Combobox
    root.option_add("*TCombobox*Listbox.background", Theme.BG_CARD)
    root.option_add("*TCombobox*Listbox.foreground", Theme.TEXT_PRIMARY)
    root.option_add("*TCombobox*Listbox.selectBackground", Theme.ACCENT_MOUSE)
    root.option_add("*TCombobox*Listbox.selectForeground", "#FFFFFF")

    style.configure(
        "Dark.Vertical.TScrollbar",
        background=Theme.BG_BUTTON,
        troughcolor=Theme.BG_PANEL,
        bordercolor=Theme.BG_PANEL,
        arrowcolor=Theme.TEXT_SECONDARY,
        relief="flat",
    )
    style.map(
        "Dark.Vertical.TScrollbar",
        background=[("active", Theme.BG_BUTTON_HOVER), ("pressed", Theme.ACCENT_MOUSE)],
    )

    style.configure(
        "Dark.Horizontal.TScrollbar",
        background=Theme.BG_BUTTON,
        troughcolor=Theme.BG_PANEL,
        bordercolor=Theme.BG_PANEL,
        arrowcolor=Theme.TEXT_SECONDARY,
        relief="flat",
    )

    style.configure(
        "Dark.Treeview",
        background=Theme.BG_INPUT,
        foreground=Theme.TEXT_PRIMARY,
        fieldbackground=Theme.BG_INPUT,
        bordercolor=Theme.BORDER_SUBTLE,
        rowheight=22,
        font=ui_font(9),
    )
    style.configure(
        "Dark.Treeview.Heading",
        background=Theme.BG_CARD,
        foreground=Theme.TEXT_SECONDARY,
        bordercolor=Theme.BORDER_SUBTLE,
        relief="flat",
        font=ui_font(9, "bold"),
    )
    style.map(
        "Dark.Treeview",
        background=[("selected", Theme.BG_CARD_SELECTED)],
        foreground=[("selected", Theme.TEXT_PRIMARY)],
    )


def style_entry(entry: tk.Entry, **overrides: Any) -> tk.Entry:
    opts: dict[str, Any] = {
        "bg": Theme.BG_INPUT,
        "fg": Theme.TEXT_PRIMARY,
        "insertbackground": Theme.TEXT_PRIMARY,
        "disabledbackground": Theme.BG_PANEL,
        "disabledforeground": Theme.TEXT_MUTED,
        "highlightthickness": 1,
        "highlightbackground": Theme.BORDER_SUBTLE,
        "highlightcolor": Theme.ACCENT_MOUSE,
        "relief": "flat",
        "font": ui_font(10),
    }
    opts.update(overrides)
    entry.configure(**opts)
    return entry
