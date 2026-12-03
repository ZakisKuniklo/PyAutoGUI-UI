"""Diálogos modais de criação e edição para os 7 tipos de blocos de ação."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable

from ..models.blocks import (
    ActionBlock,
    ClickBlock,
    DragBlock,
    HotkeyBlock,
    MIN_ASCII_KEY_INTERVAL,
    MoveBlock,
    ScrollBlock,
    TypeTextBlock,
    WaitBlock,
    extract_placeholders,
    format_key_display,
    normalize_key_name,
)
from .capture_popup import capture_coordinates
from .theme import Theme, mono_font, style_entry, ui_font
from .widgets import RoundedButton


SINGLE_KEY_OPTIONS: list[str] = [
    "enter", "tab", "esc", "space", "backspace", "delete", "insert",
    "up", "down", "left", "right", "home", "end", "pageup", "pagedown",
    "f1", "f2", "f3", "f4", "f5", "f6", "f7", "f8", "f9", "f10", "f11", "f12",
    "printscreen", "capslock",
    *[chr(c) for c in range(ord("a"), ord("z") + 1)],
    *[str(d) for d in range(10)],
]

HOTKEY_PRESETS: list[tuple[str, list[str]]] = [
    ("Ctrl+C", ["ctrl", "c"]),
    ("Ctrl+V", ["ctrl", "v"]),
    ("Ctrl+A", ["ctrl", "a"]),
    ("Ctrl+S", ["ctrl", "s"]),
    ("Alt+Tab", ["alt", "tab"]),
]

WAIT_PRESETS: list[tuple[str, float, str]] = [
    ("100 ms", 100, "ms"),
    ("250 ms", 250, "ms"),
    ("500 ms", 500, "ms"),
    ("1 s", 1, "s"),
    ("2 s", 2, "s"),
    ("5 s", 5, "s"),
]


class _BaseBlockDialog(tk.Toplevel):
    """Base visual para diálogos modais de blocos com validação inline."""

    def __init__(self, parent: tk.Misc, title: str, width: int = 470, height: int = 340) -> None:
        super().__init__(parent)
        self.result: ActionBlock | None = None
        self.title(title)
        self.configure(bg=Theme.BG_PANEL)
        self.resizable(False, False)

        self.transient(parent.winfo_toplevel())
        self.grab_set()

        self._body = tk.Frame(self, bg=Theme.BG_PANEL, padx=18, pady=14)
        self._body.pack(fill="both", expand=True)

        self._title_lbl = tk.Label(
            self._body,
            text=title,
            bg=Theme.BG_PANEL,
            fg=Theme.TEXT_PRIMARY,
            font=ui_font(12, "bold"),
            anchor="w",
        )
        self._title_lbl.pack(fill="x", pady=(0, 10))

        self.form_frame = tk.Frame(self._body, bg=Theme.BG_PANEL)
        self.form_frame.pack(fill="both", expand=True)

        self._error_var = tk.StringVar(value="")
        self._error_lbl = tk.Label(
            self._body,
            textvariable=self._error_var,
            bg=Theme.BG_PANEL,
            fg=Theme.ACCENT_DANGER,
            font=ui_font(9),
            anchor="w",
            justify="left",
            wraplength=width - 40,
        )
        self._error_lbl.pack(fill="x", pady=(6, 8))

        footer = tk.Frame(self._body, bg=Theme.BG_PANEL)
        footer.pack(fill="x")

        RoundedButton(
            footer,
            text="Salvar Bloco",
            command=self._on_confirm,
            bg_color=Theme.ACCENT_TEXT,
            hover_color=Theme.ACCENT_TEXT_HOVER,
            fg_color="#052E16",
            border_color=Theme.ACCENT_TEXT,
            font_weight="bold",
            width=125,
            height=34,
            parent_bg=Theme.BG_PANEL,
        ).pack(side="right", padx=(8, 0))

        RoundedButton(
            footer,
            text="Cancelar",
            command=self._on_cancel,
            bg_color=Theme.BG_BUTTON,
            hover_color=Theme.BG_BUTTON_HOVER,
            width=100,
            height=34,
            parent_bg=Theme.BG_PANEL,
        ).pack(side="right")

        self.bind("<Escape>", lambda _e: self._on_cancel())
        self.protocol("WM_DELETE_WINDOW", self._on_cancel)

        self._center_over_parent(parent, width, height)

    def _center_over_parent(self, parent: tk.Misc, width: int, height: int) -> None:
        self.update_idletasks()
        top = parent.winfo_toplevel()
        px = top.winfo_rootx() + (top.winfo_width() - width) // 2
        py = top.winfo_rooty() + (top.winfo_height() - height) // 2
        px = max(20, px)
        py = max(20, py)
        self.geometry(f"{width}x{height}+{px}+{py}")

    def show_error(self, message: str) -> None:
        self._error_var.set(message)

    def _build_block(self) -> ActionBlock | None:
        raise NotImplementedError

    def _on_confirm(self) -> None:
        self._error_var.set("")
        block = self._build_block()
        if block is None:
            return
        errors = block.validate()
        if errors:
            self.show_error(errors[0])
            return
        self.result = block
        self._close()

    def _on_cancel(self) -> None:
        self.result = None
        self._close()

    def _close(self) -> None:
        try:
            self.grab_release()
        except tk.TclError:
            pass
        try:
            self.destroy()
        except tk.TclError:
            pass


def _parse_int(raw: str, label: str) -> int:
    try:
        return int(raw.strip())
    except ValueError as exc:
        raise ValueError(f"{label} deve ser um número inteiro válido.") from exc


def _parse_float(raw: str, label: str) -> float:
    try:
        return float(raw.strip().replace(",", "."))
    except ValueError as exc:
        raise ValueError(f"{label} deve ser um número válido.") from exc


def _make_label(parent: tk.Misc, text: str) -> tk.Label:
    return tk.Label(parent, text=text, bg=Theme.BG_PANEL, fg=Theme.TEXT_SECONDARY, font=ui_font(9, "bold"), anchor="w")


class ClickBlockDialog(_BaseBlockDialog):
    def __init__(
        self,
        parent: tk.Misc,
        get_pos_fn: Callable[[], tuple[int, int]],
        initial: ClickBlock | None = None,
    ) -> None:
        self._get_pos_fn = get_pos_fn
        title = "Editar Clique do Mouse" if initial else "Adicionar Clique do Mouse"
        super().__init__(parent, title, width=460, height=340)

        blk = initial or ClickBlock(x=0, y=0, click_type="left", duration=0.0)
        self._x_var = tk.StringVar(value=str(blk.x))
        self._y_var = tk.StringVar(value=str(blk.y))
        self._type_var = tk.StringVar(value=blk.click_type)
        self._dur_var = tk.StringVar(value=str(blk.duration))

        # Coordenadas + botão capturar
        _make_label(self.form_frame, "Coordenadas na Tela (aceita valores negativos em multi-monitor)").pack(fill="x")
        coord_row = tk.Frame(self.form_frame, bg=Theme.BG_PANEL)
        coord_row.pack(fill="x", pady=(4, 12))

        tk.Label(coord_row, text="X:", bg=Theme.BG_PANEL, fg=Theme.TEXT_PRIMARY, font=mono_font(10, "bold")).pack(side="left")
        x_entry = style_entry(tk.Entry(coord_row, textvariable=self._x_var, width=9, font=mono_font(10)))
        x_entry.pack(side="left", padx=(4, 12), ipady=4)

        tk.Label(coord_row, text="Y:", bg=Theme.BG_PANEL, fg=Theme.TEXT_PRIMARY, font=mono_font(10, "bold")).pack(side="left")
        y_entry = style_entry(tk.Entry(coord_row, textvariable=self._y_var, width=9, font=mono_font(10)))
        y_entry.pack(side="left", padx=(4, 12), ipady=4)

        RoundedButton(
            coord_row,
            text="Capturar Posição",
            icon="target",
            command=self._capture,
            bg_color=Theme.ACCENT_MOUSE,
            hover_color=Theme.ACCENT_MOUSE_HOVER,
            fg_color="#FFFFFF",
            border_color=Theme.ACCENT_MOUSE,
            height=30,
            width=155,
            font_size=9,
            font_weight="bold",
            parent_bg=Theme.BG_PANEL,
        ).pack(side="right")

        # Tipo de clique
        _make_label(self.form_frame, "Tipo de Clique").pack(fill="x")
        radio_row = tk.Frame(self.form_frame, bg=Theme.BG_PANEL)
        radio_row.pack(fill="x", pady=(4, 12))
        for val, lbl in (("left", "Esquerdo"), ("right", "Direito"), ("double_left", "Duplo Clique (Esquerdo)")):
            tk.Radiobutton(
                radio_row,
                text=lbl,
                variable=self._type_var,
                value=val,
                bg=Theme.BG_PANEL,
                fg=Theme.TEXT_PRIMARY,
                selectcolor=Theme.BG_INPUT,
                activebackground=Theme.BG_PANEL,
                activeforeground=Theme.TEXT_PRIMARY,
                font=ui_font(9),
            ).pack(side="left", padx=(0, 14))

        # Duração
        _make_label(self.form_frame, "Duração do movimento em segundos (opcional, padrão 0.0)").pack(fill="x")
        dur_entry = style_entry(tk.Entry(self.form_frame, textvariable=self._dur_var, width=12, font=mono_font(10)))
        dur_entry.pack(anchor="w", pady=(4, 0), ipady=4)

    def _capture(self) -> None:
        pos = capture_coordinates(self, self._get_pos_fn, title="Capturar Posição do Clique")
        if pos is not None:
            self._x_var.set(str(pos[0]))
            self._y_var.set(str(pos[1]))
        self.focus_force()

    def _build_block(self) -> ActionBlock | None:
        try:
            x = _parse_int(self._x_var.get(), "Coordenada X")
            y = _parse_int(self._y_var.get(), "Coordenada Y")
            duration = _parse_float(self._dur_var.get() or "0", "Duração")
        except ValueError as exc:
            self.show_error(str(exc))
            return None
        return ClickBlock(x=x, y=y, click_type=self._type_var.get(), duration=duration)  # type: ignore[arg-type]


class MoveBlockDialog(_BaseBlockDialog):
    def __init__(
        self,
        parent: tk.Misc,
        get_pos_fn: Callable[[], tuple[int, int]],
        initial: MoveBlock | None = None,
    ) -> None:
        self._get_pos_fn = get_pos_fn
        title = "Editar Mover Mouse" if initial else "Adicionar Mover Mouse (moveTo)"
        super().__init__(parent, title, width=460, height=280)

        blk = initial or MoveBlock(x=0, y=0, duration=0.2)
        self._x_var = tk.StringVar(value=str(blk.x))
        self._y_var = tk.StringVar(value=str(blk.y))
        self._dur_var = tk.StringVar(value=str(blk.duration))

        _make_label(self.form_frame, "Posição de Destino (X, Y)").pack(fill="x")
        coord_row = tk.Frame(self.form_frame, bg=Theme.BG_PANEL)
        coord_row.pack(fill="x", pady=(4, 12))

        tk.Label(coord_row, text="X:", bg=Theme.BG_PANEL, fg=Theme.TEXT_PRIMARY, font=mono_font(10, "bold")).pack(side="left")
        style_entry(tk.Entry(coord_row, textvariable=self._x_var, width=9, font=mono_font(10))).pack(side="left", padx=(4, 12), ipady=4)

        tk.Label(coord_row, text="Y:", bg=Theme.BG_PANEL, fg=Theme.TEXT_PRIMARY, font=mono_font(10, "bold")).pack(side="left")
        style_entry(tk.Entry(coord_row, textvariable=self._y_var, width=9, font=mono_font(10))).pack(side="left", padx=(4, 12), ipady=4)

        RoundedButton(
            coord_row,
            text="Capturar Posição",
            icon="target",
            command=self._capture,
            bg_color=Theme.ACCENT_MOUSE,
            hover_color=Theme.ACCENT_MOUSE_HOVER,
            fg_color="#FFFFFF",
            border_color=Theme.ACCENT_MOUSE,
            height=30,
            width=155,
            font_size=9,
            font_weight="bold",
            parent_bg=Theme.BG_PANEL,
        ).pack(side="right")

        _make_label(self.form_frame, "Duração do movimento em segundos (0 = imediato)").pack(fill="x")
        style_entry(tk.Entry(self.form_frame, textvariable=self._dur_var, width=12, font=mono_font(10))).pack(anchor="w", pady=(4, 0), ipady=4)

    def _capture(self) -> None:
        pos = capture_coordinates(self, self._get_pos_fn, title="Capturar Destino do Mouse")
        if pos is not None:
            self._x_var.set(str(pos[0]))
            self._y_var.set(str(pos[1]))
        self.focus_force()

    def _build_block(self) -> ActionBlock | None:
        try:
            x = _parse_int(self._x_var.get(), "Coordenada X")
            y = _parse_int(self._y_var.get(), "Coordenada Y")
            duration = _parse_float(self._dur_var.get() or "0", "Duração")
        except ValueError as exc:
            self.show_error(str(exc))
            return None
        return MoveBlock(x=x, y=y, duration=duration)


class DragBlockDialog(_BaseBlockDialog):
    def __init__(
        self,
        parent: tk.Misc,
        get_pos_fn: Callable[[], tuple[int, int]],
        initial: DragBlock | None = None,
    ) -> None:
        self._get_pos_fn = get_pos_fn
        title = "Editar Arrastar e Soltar" if initial else "Adicionar Arrastar e Soltar (dragTo)"
        super().__init__(parent, title, width=480, height=390)

        blk = initial or DragBlock(start_x=0, start_y=0, end_x=100, end_y=100, button="left", duration=0.4)
        self._sx_var = tk.StringVar(value=str(blk.start_x))
        self._sy_var = tk.StringVar(value=str(blk.start_y))
        self._ex_var = tk.StringVar(value=str(blk.end_x))
        self._ey_var = tk.StringVar(value=str(blk.end_y))
        self._btn_var = tk.StringVar(value=blk.button)
        self._dur_var = tk.StringVar(value=str(blk.duration))

        # Origem
        _make_label(self.form_frame, "Ponto de Origem (X1, Y1)").pack(fill="x")
        r1 = tk.Frame(self.form_frame, bg=Theme.BG_PANEL)
        r1.pack(fill="x", pady=(4, 10))
        tk.Label(r1, text="X1:", bg=Theme.BG_PANEL, fg=Theme.TEXT_PRIMARY, font=mono_font(10, "bold")).pack(side="left")
        style_entry(tk.Entry(r1, textvariable=self._sx_var, width=8, font=mono_font(10))).pack(side="left", padx=(4, 10), ipady=4)
        tk.Label(r1, text="Y1:", bg=Theme.BG_PANEL, fg=Theme.TEXT_PRIMARY, font=mono_font(10, "bold")).pack(side="left")
        style_entry(tk.Entry(r1, textvariable=self._sy_var, width=8, font=mono_font(10))).pack(side="left", padx=(4, 10), ipady=4)
        RoundedButton(
            r1, text="Capturar Origem", icon="target", command=self._capture_start,
            bg_color=Theme.ACCENT_MOUSE, hover_color=Theme.ACCENT_MOUSE_HOVER,
            fg_color="#FFFFFF", border_color=Theme.ACCENT_MOUSE,
            height=30, width=155, font_size=9, font_weight="bold", parent_bg=Theme.BG_PANEL,
        ).pack(side="right")

        # Destino
        _make_label(self.form_frame, "Ponto de Destino (X2, Y2)").pack(fill="x")
        r2 = tk.Frame(self.form_frame, bg=Theme.BG_PANEL)
        r2.pack(fill="x", pady=(4, 12))
        tk.Label(r2, text="X2:", bg=Theme.BG_PANEL, fg=Theme.TEXT_PRIMARY, font=mono_font(10, "bold")).pack(side="left")
        style_entry(tk.Entry(r2, textvariable=self._ex_var, width=8, font=mono_font(10))).pack(side="left", padx=(4, 10), ipady=4)
        tk.Label(r2, text="Y2:", bg=Theme.BG_PANEL, fg=Theme.TEXT_PRIMARY, font=mono_font(10, "bold")).pack(side="left")
        style_entry(tk.Entry(r2, textvariable=self._ey_var, width=8, font=mono_font(10))).pack(side="left", padx=(4, 10), ipady=4)
        RoundedButton(
            r2, text="Capturar Destino", icon="target", command=self._capture_end,
            bg_color=Theme.ACCENT_MOUSE, hover_color=Theme.ACCENT_MOUSE_HOVER,
            fg_color="#FFFFFF", border_color=Theme.ACCENT_MOUSE,
            height=30, width=155, font_size=9, font_weight="bold", parent_bg=Theme.BG_PANEL,
        ).pack(side="right")

        # Botão e duração
        opts = tk.Frame(self.form_frame, bg=Theme.BG_PANEL)
        opts.pack(fill="x", pady=(2, 0))

        left_col = tk.Frame(opts, bg=Theme.BG_PANEL)
        left_col.pack(side="left", fill="x", expand=True)
        _make_label(left_col, "Botão do Mouse").pack(fill="x")
        br = tk.Frame(left_col, bg=Theme.BG_PANEL)
        br.pack(anchor="w", pady=(4, 0))
        for val, lbl in (("left", "Esquerdo"), ("right", "Direito")):
            tk.Radiobutton(
                br, text=lbl, variable=self._btn_var, value=val,
                bg=Theme.BG_PANEL, fg=Theme.TEXT_PRIMARY, selectcolor=Theme.BG_INPUT,
                activebackground=Theme.BG_PANEL, activeforeground=Theme.TEXT_PRIMARY, font=ui_font(9),
            ).pack(side="left", padx=(0, 12))

        right_col = tk.Frame(opts, bg=Theme.BG_PANEL)
        right_col.pack(side="right")
        _make_label(right_col, "Duração (s, > 0)").pack(fill="x")
        style_entry(tk.Entry(right_col, textvariable=self._dur_var, width=10, font=mono_font(10))).pack(anchor="w", pady=(4, 0), ipady=4)

    def _capture_start(self) -> None:
        pos = capture_coordinates(self, self._get_pos_fn, title="Capturar Origem do Arraste")
        if pos is not None:
            self._sx_var.set(str(pos[0]))
            self._sy_var.set(str(pos[1]))
        self.focus_force()

    def _capture_end(self) -> None:
        pos = capture_coordinates(self, self._get_pos_fn, title="Capturar Destino do Arraste")
        if pos is not None:
            self._ex_var.set(str(pos[0]))
            self._ey_var.set(str(pos[1]))
        self.focus_force()

    def _build_block(self) -> ActionBlock | None:
        try:
            sx = _parse_int(self._sx_var.get(), "X origem")
            sy = _parse_int(self._sy_var.get(), "Y origem")
            ex = _parse_int(self._ex_var.get(), "X destino")
            ey = _parse_int(self._ey_var.get(), "Y destino")
            dur = _parse_float(self._dur_var.get(), "Duração")
        except ValueError as exc:
            self.show_error(str(exc))
            return None
        return DragBlock(start_x=sx, start_y=sy, end_x=ex, end_y=ey, button=self._btn_var.get(), duration=dur)  # type: ignore[arg-type]


class ScrollBlockDialog(_BaseBlockDialog):
    def __init__(
        self,
        parent: tk.Misc,
        get_pos_fn: Callable[[], tuple[int, int]],
        initial: ScrollBlock | None = None,
    ) -> None:
        self._get_pos_fn = get_pos_fn
        title = "Editar Rolagem (Scroll)" if initial else "Adicionar Rolagem (Scroll)"
        super().__init__(parent, title, width=470, height=380)

        blk = initial or ScrollBlock(direction="down", amount=300, use_position=False)
        self._dir_var = tk.StringVar(value=blk.direction)
        self._amt_var = tk.StringVar(value=str(blk.amount))
        self._use_pos_var = tk.BooleanVar(value=blk.use_position)
        self._x_var = tk.StringVar(value="" if blk.x is None else str(blk.x))
        self._y_var = tk.StringVar(value="" if blk.y is None else str(blk.y))

        _make_label(self.form_frame, "Direção da Rolagem").pack(fill="x")
        dr = tk.Frame(self.form_frame, bg=Theme.BG_PANEL)
        dr.pack(fill="x", pady=(4, 10))
        for val, lbl in (("down", "Para Baixo"), ("up", "Para Cima")):
            tk.Radiobutton(
                dr, text=lbl, variable=self._dir_var, value=val,
                bg=Theme.BG_PANEL, fg=Theme.TEXT_PRIMARY, selectcolor=Theme.BG_INPUT,
                activebackground=Theme.BG_PANEL, activeforeground=Theme.TEXT_PRIMARY, font=ui_font(9),
            ).pack(side="left", padx=(0, 16))

        _make_label(self.form_frame, "Intensidade (inteiro positivo; ex.: 300 no Windows ou 3–10 no Linux)").pack(fill="x")
        style_entry(tk.Entry(self.form_frame, textvariable=self._amt_var, width=12, font=mono_font(10))).pack(anchor="w", pady=(4, 10), ipady=4)

        tk.Checkbutton(
            self.form_frame,
            text="Mover para posição (X, Y) antes de rolar",
            variable=self._use_pos_var,
            command=self._toggle_pos,
            bg=Theme.BG_PANEL,
            fg=Theme.TEXT_PRIMARY,
            selectcolor=Theme.BG_INPUT,
            activebackground=Theme.BG_PANEL,
            activeforeground=Theme.TEXT_PRIMARY,
            font=ui_font(9),
        ).pack(anchor="w", pady=(2, 6))

        coord_row = tk.Frame(self.form_frame, bg=Theme.BG_PANEL)
        coord_row.pack(fill="x", pady=(0, 4))
        tk.Label(coord_row, text="X:", bg=Theme.BG_PANEL, fg=Theme.TEXT_PRIMARY, font=mono_font(10, "bold")).pack(side="left")
        self._x_entry = style_entry(tk.Entry(coord_row, textvariable=self._x_var, width=9, font=mono_font(10)))
        self._x_entry.pack(side="left", padx=(4, 12), ipady=4)

        tk.Label(coord_row, text="Y:", bg=Theme.BG_PANEL, fg=Theme.TEXT_PRIMARY, font=mono_font(10, "bold")).pack(side="left")
        self._y_entry = style_entry(tk.Entry(coord_row, textvariable=self._y_var, width=9, font=mono_font(10)))
        self._y_entry.pack(side="left", padx=(4, 12), ipady=4)

        self._cap_btn = RoundedButton(
            coord_row, text="Capturar Posição", icon="target", command=self._capture,
            bg_color=Theme.ACCENT_MOUSE, hover_color=Theme.ACCENT_MOUSE_HOVER,
            fg_color="#FFFFFF", border_color=Theme.ACCENT_MOUSE,
            height=30, width=155, font_size=9, font_weight="bold", parent_bg=Theme.BG_PANEL,
        )
        self._cap_btn.pack(side="right")
        self._toggle_pos()

    def _toggle_pos(self) -> None:
        enabled = self._use_pos_var.get()
        state = "normal" if enabled else "disabled"
        self._x_entry.configure(state=state)
        self._y_entry.configure(state=state)
        self._cap_btn.set_enabled(enabled)

    def _capture(self) -> None:
        pos = capture_coordinates(self, self._get_pos_fn, title="Capturar Posição da Rolagem")
        if pos is not None:
            self._x_var.set(str(pos[0]))
            self._y_var.set(str(pos[1]))
        self.focus_force()

    def _build_block(self) -> ActionBlock | None:
        try:
            amount = _parse_int(self._amt_var.get(), "Intensidade")
            use_pos = self._use_pos_var.get()
            x = _parse_int(self._x_var.get(), "Coordenada X") if use_pos else None
            y = _parse_int(self._y_var.get(), "Coordenada Y") if use_pos else None
        except ValueError as exc:
            self.show_error(str(exc))
            return None
        return ScrollBlock(
            direction=self._dir_var.get(),  # type: ignore[arg-type]
            amount=amount,
            use_position=use_pos,
            x=x,
            y=y,
        )


class TypeTextBlockDialog(_BaseBlockDialog):
    def __init__(
        self,
        parent: tk.Misc,
        available_headers: list[str] | None = None,
        initial: TypeTextBlock | None = None,
    ) -> None:
        self._headers = list(available_headers or [])
        title = "Editar Digitar Texto" if initial else "Adicionar Digitar Texto"
        super().__init__(parent, title, width=520, height=455)

        blk = initial or TypeTextBlock(text="", input_mode="paste_utf8", interval=MIN_ASCII_KEY_INTERVAL)
        self._text_var = tk.StringVar(value=blk.text)
        self._mode_var = tk.StringVar(value=blk.input_mode)
        display_interval = max(float(blk.interval), MIN_ASCII_KEY_INTERVAL)
        self._interval_var = tk.StringVar(value=f"{display_interval:g}")
        self._col_var = tk.StringVar(value=self._headers[0] if self._headers else "")

        _make_label(self.form_frame, "Texto ou Template com placeholders {Coluna}").pack(fill="x")
        self._text_entry = style_entry(tk.Entry(self.form_frame, textvariable=self._text_var, font=mono_font(10)))
        self._text_entry.pack(fill="x", pady=(4, 6), ipady=6)
        self._text_var.trace_add("write", lambda *_: self._check_placeholders())

        # Aviso dinâmico de placeholder inexistente (UC-04 FE-02)
        self._warn_var = tk.StringVar(value="")
        tk.Label(
            self.form_frame,
            textvariable=self._warn_var,
            bg=Theme.BG_PANEL,
            fg=Theme.ACCENT_WAIT,
            font=ui_font(8),
            anchor="w",
        ).pack(fill="x", pady=(0, 8))

        # Seletor de colunas da planilha
        sheet_box = tk.Frame(
            self.form_frame,
            bg=Theme.BG_CARD,
            highlightthickness=1,
            highlightbackground=Theme.BORDER_SUBTLE,
            padx=10,
            pady=8,
        )
        sheet_box.pack(fill="x", pady=(0, 12))

        tk.Label(
            sheet_box,
            text="Colunas da Planilha (dados dinâmicos)",
            bg=Theme.BG_CARD,
            fg=Theme.TEXT_SECONDARY,
            font=ui_font(9, "bold"),
            anchor="w",
        ).pack(fill="x", pady=(0, 6))

        if self._headers:
            row = tk.Frame(sheet_box, bg=Theme.BG_CARD)
            row.pack(fill="x")
            self._col_combo = ttk.Combobox(
                row,
                textvariable=self._col_var,
                values=self._headers,
                state="readonly",
                style="Dark.TCombobox",
                width=18,
            )
            self._col_combo.pack(side="left", padx=(0, 8))

            RoundedButton(
                row,
                text="Inserir {Coluna}",
                command=self._insert_placeholder,
                bg_color=Theme.BG_BUTTON,
                hover_color=Theme.BG_BUTTON_HOVER,
                height=28,
                width=125,
                font_size=9,
                parent_bg=Theme.BG_CARD,
            ).pack(side="left", padx=(0, 6))

            RoundedButton(
                row,
                text="Usar só esta",
                command=self._use_only_column,
                bg_color=Theme.BG_BUTTON,
                hover_color=Theme.BG_BUTTON_HOVER,
                height=28,
                width=105,
                font_size=9,
                parent_bg=Theme.BG_CARD,
            ).pack(side="left")
        else:
            tk.Label(
                sheet_box,
                text="Nenhuma planilha carregada. Carregue um .xlsx ou .csv no painel direito para usar placeholders {Coluna}.",
                bg=Theme.BG_CARD,
                fg=Theme.TEXT_MUTED,
                font=ui_font(8),
                wraplength=455,
                justify="left",
                anchor="w",
            ).pack(fill="x")

        # Modo de entrada
        _make_label(self.form_frame, "Modo de Digitação").pack(fill="x")
        tk.Radiobutton(
            self.form_frame,
            text="Colar UTF-8 (via área de transferência — suporta acentos e ç) [Recomendado]",
            variable=self._mode_var,
            value="paste_utf8",
            command=self._toggle_interval,
            bg=Theme.BG_PANEL,
            fg=Theme.TEXT_PRIMARY,
            selectcolor=Theme.BG_INPUT,
            activebackground=Theme.BG_PANEL,
            activeforeground=Theme.TEXT_PRIMARY,
            font=ui_font(9),
        ).pack(anchor="w", pady=(4, 2))

        tk.Radiobutton(
            self.form_frame,
            text="Digitação tecla a tecla (ASCII — pyautogui.write)",
            variable=self._mode_var,
            value="type_ascii",
            command=self._toggle_interval,
            bg=Theme.BG_PANEL,
            fg=Theme.TEXT_PRIMARY,
            selectcolor=Theme.BG_INPUT,
            activebackground=Theme.BG_PANEL,
            activeforeground=Theme.TEXT_PRIMARY,
            font=ui_font(9),
        ).pack(anchor="w", pady=(0, 8))

        int_row = tk.Frame(self.form_frame, bg=Theme.BG_PANEL)
        int_row.pack(fill="x")
        tk.Label(
            int_row,
            text=f"Intervalo entre teclas (s, modo ASCII — mín. {MIN_ASCII_KEY_INTERVAL:g}):",
            bg=Theme.BG_PANEL,
            fg=Theme.TEXT_SECONDARY,
            font=ui_font(9),
        ).pack(side="left", padx=(0, 8))
        self._interval_entry = style_entry(tk.Entry(int_row, textvariable=self._interval_var, width=8, font=mono_font(10)))
        self._interval_entry.pack(side="left", ipady=3)

        self._toggle_interval()
        self._check_placeholders()
        self._text_entry.focus_set()

    def _insert_placeholder(self) -> None:
        col = self._col_var.get()
        if not col:
            return
        pos = self._text_entry.index(tk.INSERT)
        self._text_entry.insert(pos, f"{{{col}}}")
        self._text_entry.focus_set()

    def _use_only_column(self) -> None:
        col = self._col_var.get()
        if not col:
            return
        self._text_var.set(f"{{{col}}}")
        self._text_entry.focus_set()

    def _toggle_interval(self) -> None:
        is_ascii = self._mode_var.get() == "type_ascii"
        self._interval_entry.configure(state="normal" if is_ascii else "disabled")
        if is_ascii:
            try:
                cur = float(self._interval_var.get().strip().replace(",", "."))
            except ValueError:
                cur = 0.0
            if cur < MIN_ASCII_KEY_INTERVAL:
                self._interval_var.set(f"{MIN_ASCII_KEY_INTERVAL:g}")

    def _check_placeholders(self) -> None:
        cols = extract_placeholders(self._text_var.get())
        if not cols:
            self._warn_var.set("")
            return
        if not self._headers:
            self._warn_var.set(f"Aviso: placeholders {', '.join(cols)} exigem uma planilha carregada ao executar.")
            return
        missing = [c for c in cols if c not in self._headers]
        if missing:
            self._warn_var.set(f"Aviso: coluna(s) não encontrada(s) na planilha atual: {', '.join(missing)}")
        else:
            self._warn_var.set("")

    def _build_block(self) -> ActionBlock | None:
        mode = self._mode_var.get()
        if mode == "type_ascii":
            try:
                interval = _parse_float(self._interval_var.get() or str(MIN_ASCII_KEY_INTERVAL), "Intervalo")
            except ValueError as exc:
                self.show_error(str(exc))
                return None
            if interval < MIN_ASCII_KEY_INTERVAL:
                self.show_error(
                    f"No modo tecla a tecla (ASCII), o intervalo mínimo entre teclas é {MIN_ASCII_KEY_INTERVAL:g} s."
                )
                return None
        else:
            interval = 0.0
        return TypeTextBlock(
            text=self._text_var.get(),
            input_mode=mode,  # type: ignore[arg-type]
            interval=interval,
        )


class HotkeyBlockDialog(_BaseBlockDialog):
    def __init__(self, parent: tk.Misc, initial: HotkeyBlock | None = None) -> None:
        title = "Editar Tecla / Atalho" if initial else "Adicionar Tecla ou Atalho"
        super().__init__(parent, title, width=500, height=430)

        blk = initial or HotkeyBlock(keys=["enter"], presses=1)
        mods = {"ctrl", "alt", "shift", "win"}
        is_combo = len(blk.keys) > 1

        self._mode_var = tk.StringVar(value="combo" if is_combo else "single")
        self._single_key_var = tk.StringVar(value=blk.keys[0] if len(blk.keys) == 1 else "enter")

        self._ctrl_var = tk.BooleanVar(value="ctrl" in blk.keys and is_combo)
        self._alt_var = tk.BooleanVar(value="alt" in blk.keys and is_combo)
        self._shift_var = tk.BooleanVar(value="shift" in blk.keys and is_combo)
        self._win_var = tk.BooleanVar(value="win" in blk.keys and is_combo)
        target_keys = [k for k in blk.keys if k not in mods]
        self._combo_key_var = tk.StringVar(value=target_keys[0] if (is_combo and target_keys) else "v")
        self._presses_var = tk.StringVar(value=str(blk.presses))

        # Modo: Tecla única vs Atalho
        mode_row = tk.Frame(self.form_frame, bg=Theme.BG_PANEL)
        mode_row.pack(fill="x", pady=(0, 10))
        tk.Radiobutton(
            mode_row, text="Tecla Única", variable=self._mode_var, value="single",
            command=self._refresh_mode,
            bg=Theme.BG_PANEL, fg=Theme.TEXT_PRIMARY, selectcolor=Theme.BG_INPUT,
            activebackground=Theme.BG_PANEL, activeforeground=Theme.TEXT_PRIMARY, font=ui_font(10, "bold"),
        ).pack(side="left", padx=(0, 18))
        tk.Radiobutton(
            mode_row, text="Combinação / Atalho (Hotkey)", variable=self._mode_var, value="combo",
            command=self._refresh_mode,
            bg=Theme.BG_PANEL, fg=Theme.TEXT_PRIMARY, selectcolor=Theme.BG_INPUT,
            activebackground=Theme.BG_PANEL, activeforeground=Theme.TEXT_PRIMARY, font=ui_font(10, "bold"),
        ).pack(side="left")

        # Frame Tecla Única
        self._single_frame = tk.Frame(self.form_frame, bg=Theme.BG_CARD, padx=12, pady=10)
        tk.Label(
            self._single_frame, text="Escolha ou digite a tecla (padrão PyAutoGUI):",
            bg=Theme.BG_CARD, fg=Theme.TEXT_SECONDARY, font=ui_font(9), anchor="w",
        ).pack(fill="x", pady=(0, 6))
        self._single_combo = ttk.Combobox(
            self._single_frame,
            textvariable=self._single_key_var,
            values=SINGLE_KEY_OPTIONS,
            style="Dark.TCombobox",
            width=22,
        )
        self._single_combo.pack(anchor="w")

        # Frame Combinação
        self._combo_frame = tk.Frame(self.form_frame, bg=Theme.BG_CARD, padx=12, pady=10)
        tk.Label(
            self._combo_frame, text="Modificadores + Tecla alvo:",
            bg=Theme.BG_CARD, fg=Theme.TEXT_SECONDARY, font=ui_font(9), anchor="w",
        ).pack(fill="x", pady=(0, 6))

        mod_row = tk.Frame(self._combo_frame, bg=Theme.BG_CARD)
        mod_row.pack(fill="x", pady=(0, 8))
        for var, label in (
            (self._ctrl_var, "Ctrl"),
            (self._alt_var, "Alt"),
            (self._shift_var, "Shift"),
            (self._win_var, "Win"),
        ):
            tk.Checkbutton(
                mod_row, text=label, variable=var, command=self._update_preview,
                bg=Theme.BG_CARD, fg=Theme.TEXT_PRIMARY, selectcolor=Theme.BG_INPUT,
                activebackground=Theme.BG_CARD, activeforeground=Theme.TEXT_PRIMARY, font=ui_font(9, "bold"),
            ).pack(side="left", padx=(0, 12))

        key_row = tk.Frame(self._combo_frame, bg=Theme.BG_CARD)
        key_row.pack(fill="x", pady=(0, 10))
        tk.Label(key_row, text="Tecla:", bg=Theme.BG_CARD, fg=Theme.TEXT_SECONDARY, font=ui_font(9)).pack(side="left", padx=(0, 8))
        self._combo_key_box = ttk.Combobox(
            key_row,
            textvariable=self._combo_key_var,
            values=SINGLE_KEY_OPTIONS,
            style="Dark.TCombobox",
            width=16,
        )
        self._combo_key_box.pack(side="left")

        tk.Label(
            self._combo_frame, text="Atalhos rápidos:",
            bg=Theme.BG_CARD, fg=Theme.TEXT_SECONDARY, font=ui_font(8), anchor="w",
        ).pack(fill="x", pady=(0, 4))
        presets_row = tk.Frame(self._combo_frame, bg=Theme.BG_CARD)
        presets_row.pack(fill="x")
        for label, keys in HOTKEY_PRESETS:
            RoundedButton(
                presets_row,
                text=label,
                command=lambda ks=keys: self._apply_preset(ks),
                bg_color=Theme.BG_BUTTON,
                hover_color=Theme.BG_BUTTON_HOVER,
                width=74,
                height=26,
                font_size=8,
                parent_bg=Theme.BG_CARD,
            ).pack(side="left", padx=(0, 6))

        # Repetições + prévia
        bottom_row = tk.Frame(self.form_frame, bg=Theme.BG_PANEL)
        bottom_row.pack(fill="x", pady=(12, 0))
        tk.Label(bottom_row, text="Repetições:", bg=Theme.BG_PANEL, fg=Theme.TEXT_SECONDARY, font=ui_font(9)).pack(side="left", padx=(0, 8))
        style_entry(tk.Entry(bottom_row, textvariable=self._presses_var, width=6, font=mono_font(10))).pack(side="left", ipady=3)

        self._preview_var = tk.StringVar(value="")
        tk.Label(
            bottom_row,
            textvariable=self._preview_var,
            bg=Theme.BG_PANEL,
            fg=Theme.ACCENT_KEY,
            font=mono_font(10, "bold"),
            anchor="e",
        ).pack(side="right")

        self._single_key_var.trace_add("write", lambda *_: self._update_preview())
        self._combo_key_var.trace_add("write", lambda *_: self._update_preview())
        self._refresh_mode()

    def _apply_preset(self, keys: list[str]) -> None:
        self._mode_var.set("combo")
        self._ctrl_var.set("ctrl" in keys)
        self._alt_var.set("alt" in keys)
        self._shift_var.set("shift" in keys)
        self._win_var.set("win" in keys)
        non_mods = [k for k in keys if k not in ("ctrl", "alt", "shift", "win")]
        if non_mods:
            self._combo_key_var.set(non_mods[0])
        self._refresh_mode()

    def _refresh_mode(self) -> None:
        self._single_frame.pack_forget()
        self._combo_frame.pack_forget()
        if self._mode_var.get() == "single":
            self._single_frame.pack(fill="x", before=self.form_frame.winfo_children()[-1])
        else:
            self._combo_frame.pack(fill="x", before=self.form_frame.winfo_children()[-1])
        self._update_preview()

    def _collect_keys(self) -> list[str]:
        if self._mode_var.get() == "single":
            raw = normalize_key_name(self._single_key_var.get())
            return [raw] if raw else []
        keys: list[str] = []
        if self._ctrl_var.get():
            keys.append("ctrl")
        if self._alt_var.get():
            keys.append("alt")
        if self._shift_var.get():
            keys.append("shift")
        if self._win_var.get():
            keys.append("win")
        target = normalize_key_name(self._combo_key_var.get())
        if target:
            keys.append(target)
        return keys

    def _update_preview(self) -> None:
        keys = self._collect_keys()
        if keys:
            self._preview_var.set(" + ".join(format_key_display(k) for k in keys))
        else:
            self._preview_var.set("(vazio)")

    def _build_block(self) -> ActionBlock | None:
        keys = self._collect_keys()
        if not keys:
            self.show_error("Informe ao menos uma tecla principal.")
            return None
        if self._mode_var.get() == "combo" and len(keys) < 2:
            self.show_error("Selecione ao menos um modificador (Ctrl/Alt/Shift/Win) e uma tecla alvo.")
            return None
        try:
            presses = _parse_int(self._presses_var.get(), "Repetições")
        except ValueError as exc:
            self.show_error(str(exc))
            return None
        return HotkeyBlock(keys=keys, presses=presses)


class WaitBlockDialog(_BaseBlockDialog):
    def __init__(self, parent: tk.Misc, initial: WaitBlock | None = None) -> None:
        title = "Editar Espera (Delay)" if initial else "Adicionar Espera (Delay)"
        super().__init__(parent, title, width=460, height=300)

        blk = initial or WaitBlock(value=500, unit="ms")
        self._val_var = tk.StringVar(value=f"{blk.value:g}")
        self._unit_var = tk.StringVar(value=blk.unit)

        _make_label(self.form_frame, "Tempo de Pausa e Unidade").pack(fill="x")
        row = tk.Frame(self.form_frame, bg=Theme.BG_PANEL)
        row.pack(fill="x", pady=(6, 14))

        val_entry = style_entry(tk.Entry(row, textvariable=self._val_var, width=12, font=mono_font(12, "bold")))
        val_entry.pack(side="left", padx=(0, 14), ipady=5)

        for unit_val, lbl in (("ms", "Milissegundos (ms)"), ("s", "Segundos (s)")):
            tk.Radiobutton(
                row, text=lbl, variable=self._unit_var, value=unit_val,
                bg=Theme.BG_PANEL, fg=Theme.TEXT_PRIMARY, selectcolor=Theme.BG_INPUT,
                activebackground=Theme.BG_PANEL, activeforeground=Theme.TEXT_PRIMARY, font=ui_font(9),
            ).pack(side="left", padx=(0, 12))

        _make_label(self.form_frame, "Atalhos Rápidos").pack(fill="x")
        presets = tk.Frame(self.form_frame, bg=Theme.BG_PANEL)
        presets.pack(fill="x", pady=(6, 0))
        for label, val, unit in WAIT_PRESETS:
            RoundedButton(
                presets,
                text=label,
                command=lambda v=val, u=unit: self._apply_preset(v, u),
                bg_color=Theme.BG_BUTTON,
                hover_color=Theme.BG_BUTTON_HOVER,
                width=64,
                height=28,
                font_size=9,
                parent_bg=Theme.BG_PANEL,
            ).pack(side="left", padx=(0, 6))

        val_entry.focus_set()

    def _apply_preset(self, value: float, unit: str) -> None:
        self._val_var.set(f"{value:g}")
        self._unit_var.set(unit)

    def _build_block(self) -> ActionBlock | None:
        try:
            val = _parse_float(self._val_var.get(), "Tempo de espera")
        except ValueError as exc:
            self.show_error(str(exc))
            return None
        return WaitBlock(value=val, unit=self._unit_var.get())  # type: ignore[arg-type]


def open_block_dialog(
    parent: tk.Misc,
    block_type: str,
    get_pos_fn: Callable[[], tuple[int, int]],
    available_headers: list[str] | None = None,
    initial: ActionBlock | None = None,
) -> ActionBlock | None:
    """Abre o diálogo modal apropriado para criar ou editar um bloco."""
    if block_type == "click":
        dlg: _BaseBlockDialog = ClickBlockDialog(parent, get_pos_fn, initial=initial if isinstance(initial, ClickBlock) else None)
    elif block_type == "move":
        dlg = MoveBlockDialog(parent, get_pos_fn, initial=initial if isinstance(initial, MoveBlock) else None)
    elif block_type == "drag":
        dlg = DragBlockDialog(parent, get_pos_fn, initial=initial if isinstance(initial, DragBlock) else None)
    elif block_type == "scroll":
        dlg = ScrollBlockDialog(parent, get_pos_fn, initial=initial if isinstance(initial, ScrollBlock) else None)
    elif block_type == "type_text":
        dlg = TypeTextBlockDialog(parent, available_headers=available_headers, initial=initial if isinstance(initial, TypeTextBlock) else None)
    elif block_type == "hotkey":
        dlg = HotkeyBlockDialog(parent, initial=initial if isinstance(initial, HotkeyBlock) else None)
    elif block_type == "wait":
        dlg = WaitBlockDialog(parent, initial=initial if isinstance(initial, WaitBlock) else None)
    else:
        raise ValueError(f"Tipo de bloco desconhecido: {block_type}")

    parent.wait_window(dlg)
    return dlg.result
