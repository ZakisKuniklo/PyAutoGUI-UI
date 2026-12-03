"""Widgets customizados em Tkinter/Canvas: botões arredondados, lista rolável e cards de bloco."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable

from ..models.blocks import ActionBlock
from ..services.i18n import t
from .icons import draw_icon
from .theme import BLOCK_VISUALS, Theme, mono_font, ui_font


def draw_rounded_rect(
    canvas: tk.Canvas,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    radius: float = 8,
    **kwargs,
) -> int:
    """Desenha retângulo com cantos arredondados via polígono suavizado (smooth=True)."""
    r = min(radius, max(0.0, (x2 - x1) / 2.0), max(0.0, (y2 - y1) / 2.0))
    points = [
        x1 + r, y1,
        x1 + r, y1,
        x2 - r, y1,
        x2 - r, y1,
        x2, y1,
        x2, y1 + r,
        x2, y1 + r,
        x2, y2 - r,
        x2, y2 - r,
        x2, y2,
        x2 - r, y2,
        x2 - r, y2,
        x1 + r, y2,
        x1 + r, y2,
        x1, y2,
        x1, y2 - r,
        x1, y2 - r,
        x1, y1 + r,
        x1, y1 + r,
        x1, y1,
    ]
    return canvas.create_polygon(points, smooth=True, **kwargs)


class Tooltip:
    """Tooltip discreto em tema escuro com limpeza segura de after()."""

    def __init__(self, widget: tk.Widget, text: str, delay_ms: int = 450) -> None:
        self._widget = widget
        self._text = text
        self._delay_ms = delay_ms
        self._after_id: str | None = None
        self._tip_win: tk.Toplevel | None = None

        widget.bind("<Enter>", self._schedule, add="+")
        widget.bind("<Leave>", self._hide, add="+")
        widget.bind("<ButtonPress>", self._hide, add="+")
        widget.bind("<Destroy>", self._hide, add="+")

    def set_text(self, text: str) -> None:
        self._text = text

    def _schedule(self, _event: tk.Event | None = None) -> None:
        self._cancel()
        if not self._text:
            return
        self._after_id = self._widget.after(self._delay_ms, self._show)

    def _cancel(self) -> None:
        if self._after_id is not None:
            try:
                self._widget.after_cancel(self._after_id)
            except tk.TclError:
                pass
            self._after_id = None

    def _show(self) -> None:
        self._after_id = None
        if self._tip_win is not None or not self._widget.winfo_exists():
            return
        x = self._widget.winfo_rootx() + 10
        y = self._widget.winfo_rooty() + self._widget.winfo_height() + 4
        win = tk.Toplevel(self._widget)
        win.wm_overrideredirect(True)
        win.wm_geometry(f"+{x}+{y}")
        win.configure(bg=Theme.BORDER_SUBTLE)
        lbl = tk.Label(
            win,
            text=self._text,
            bg=Theme.BG_CARD,
            fg=Theme.TEXT_PRIMARY,
            font=ui_font(9),
            padx=8,
            pady=4,
        )
        lbl.pack(padx=1, pady=1)
        self._tip_win = win

    def _hide(self, _event: tk.Event | None = None) -> None:
        self._cancel()
        if self._tip_win is not None:
            try:
                self._tip_win.destroy()
            except tk.TclError:
                pass
            self._tip_win = None


class RoundedButton(tk.Canvas):
    """Botão moderno arredondado em Canvas com suporte a ícone vetorial, hover e estado disabled."""

    def __init__(
        self,
        parent: tk.Misc,
        text: str,
        command: Callable[[], None] | None = None,
        icon: str | None = None,
        icon_color: str | None = None,
        bg_color: str = Theme.BG_BUTTON,
        hover_color: str = Theme.BG_BUTTON_HOVER,
        fg_color: str = Theme.TEXT_PRIMARY,
        border_color: str = Theme.BORDER_SUBTLE,
        width: int | None = None,
        height: int = 34,
        radius: int = 8,
        font_size: int = 10,
        font_weight: str = "normal",
        align: str = "center",
        parent_bg: str = Theme.BG_PANEL,
        tooltip: str | None = None,
    ) -> None:
        self._text = text
        self._command = command
        self._icon = icon
        self._icon_color = icon_color or fg_color
        self._bg_color = bg_color
        self._hover_color = hover_color
        self._fg_color = fg_color
        self._border_color = border_color
        self._radius = radius
        self._font = ui_font(font_size, font_weight)
        self._align = align
        self._enabled = True
        self._hovered = False

        calc_width = width if width is not None else max(80, len(text) * (font_size - 2) + (42 if icon else 26))
        super().__init__(
            parent,
            width=calc_width,
            height=height,
            bg=parent_bg,
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )

        self.bind("<Configure>", lambda _e: self._redraw())
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonRelease-1>", self._on_click)

        self._tooltip: Tooltip | None = Tooltip(self, tooltip) if tooltip else None

        self._redraw()

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = bool(enabled)
        self.configure(cursor="hand2" if self._enabled else "arrow")
        if not self._enabled:
            self._hovered = False
        self._redraw()

    def set_text(self, text: str) -> None:
        self._text = text
        self._redraw()

    def set_tooltip(self, text: str) -> None:
        if self._tooltip is not None:
            self._tooltip.set_text(text)
        elif text:
            self._tooltip = Tooltip(self, text)

    def _on_enter(self, _event: tk.Event) -> None:
        if not self._enabled:
            return
        self._hovered = True
        self._redraw()

    def _on_leave(self, _event: tk.Event) -> None:
        self._hovered = False
        self._redraw()

    def _on_click(self, event: tk.Event) -> None:
        if not self._enabled or self._command is None:
            return
        if 0 <= event.x <= self.winfo_width() and 0 <= event.y <= self.winfo_height():
            self._command()

    def _redraw(self) -> None:
        self.delete("all")
        w = max(self.winfo_width(), int(self["width"]))
        h = max(self.winfo_height(), int(self["height"]))

        if not self._enabled:
            fill = Theme.BG_CARD
            fg = Theme.TEXT_MUTED
            ic_color = Theme.TEXT_MUTED
            border = Theme.BORDER_SUBTLE
        else:
            fill = self._hover_color if self._hovered else self._bg_color
            fg = self._fg_color
            ic_color = self._icon_color
            border = self._border_color

        draw_rounded_rect(self, 1, 1, w - 1, h - 1, radius=self._radius, fill=fill, outline=border, width=1)

        cy = h / 2.0
        if self._align == "left":
            x_cursor = 14.0
            if self._icon:
                draw_icon(self, self._icon, x_cursor + 6, cy, size=14, color=ic_color)
                x_cursor += 22.0
            self.create_text(x_cursor, cy, text=self._text, fill=fg, font=self._font, anchor="w")
        else:
            if self._icon and self._text:
                # Mede aproximadamente o bloco ícone+texto para centralizar
                text_w = len(self._text) * 6.5
                total_w = 18 + text_w
                start_x = max(12.0, (w - total_w) / 2.0)
                draw_icon(self, self._icon, start_x + 7, cy, size=14, color=ic_color)
                self.create_text(start_x + 20, cy, text=self._text, fill=fg, font=self._font, anchor="w")
            elif self._icon:
                draw_icon(self, self._icon, w / 2.0, cy, size=15, color=ic_color)
            else:
                self.create_text(w / 2.0, cy, text=self._text, fill=fg, font=self._font, anchor="center")


class IconActionButton(tk.Canvas):
    """Botão compacto somente com ícone vetorial para ações rápidas nos cards."""

    def __init__(
        self,
        parent: tk.Misc,
        icon: str,
        command: Callable[[], None],
        color: str = Theme.TEXT_SECONDARY,
        hover_color: str = Theme.TEXT_PRIMARY,
        hover_bg: str = Theme.BG_BUTTON_HOVER,
        parent_bg: str = Theme.BG_CARD,
        size: int = 26,
        tooltip: str = "",
    ) -> None:
        self._icon = icon
        self._command = command
        self._color = color
        self._hover_color = hover_color
        self._hover_bg = hover_bg
        self._parent_bg = parent_bg
        self._size = size
        self._enabled = True
        self._hovered = False

        super().__init__(
            parent,
            width=size,
            height=size,
            bg=parent_bg,
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonRelease-1>", self._on_click)
        self._tooltip: Tooltip | None = Tooltip(self, tooltip) if tooltip else None
        self._redraw()

    def set_tooltip(self, text: str) -> None:
        if self._tooltip is not None:
            self._tooltip.set_text(text)
        elif text:
            self._tooltip = Tooltip(self, text)

    def set_parent_bg(self, bg: str) -> None:
        self._parent_bg = bg
        self.configure(bg=bg)
        self._redraw()

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = bool(enabled)
        self.configure(cursor="hand2" if self._enabled else "arrow")
        if not self._enabled:
            self._hovered = False
        self._redraw()

    def _on_enter(self, _e: tk.Event) -> None:
        if self._enabled:
            self._hovered = True
            self._redraw()

    def _on_leave(self, _e: tk.Event) -> None:
        self._hovered = False
        self._redraw()

    def _on_click(self, event: tk.Event) -> None:
        if not self._enabled:
            return
        if 0 <= event.x <= self._size and 0 <= event.y <= self._size:
            self._command()

    def _redraw(self) -> None:
        self.delete("all")
        bg = self._hover_bg if (self._hovered and self._enabled) else self._parent_bg
        fg = Theme.TEXT_MUTED if not self._enabled else (self._hover_color if self._hovered else self._color)
        if self._hovered and self._enabled:
            draw_rounded_rect(self, 1, 1, self._size - 1, self._size - 1, radius=6, fill=bg, outline="")
        draw_icon(self, self._icon, self._size / 2.0, self._size / 2.0, size=13, color=fg)


class ScrollableFrame(tk.Frame):
    """Container vertical rolável compatível com Windows (<MouseWheel>) e Linux X11 (<Button-4/5>)."""

    def __init__(self, parent: tk.Misc, bg: str = Theme.BG_PANEL) -> None:
        super().__init__(parent, bg=bg)
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0)
        self.scrollbar = ttk.Scrollbar(
            self,
            orient="vertical",
            command=self.canvas.yview,
            style="Dark.Vertical.TScrollbar",
        )
        self.inner = tk.Frame(self.canvas, bg=bg)
        self._window_id = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")

        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.scrollbar.grid(row=0, column=1, sticky="ns")

        self.inner.bind("<Configure>", self._on_inner_configure)
        self.canvas.bind("<Configure>", self._on_canvas_configure)

        self._bind_scroll_events(self.canvas)
        self._bind_scroll_events(self.inner)

    def _on_inner_configure(self, _event: tk.Event) -> None:
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _on_canvas_configure(self, event: tk.Event) -> None:
        self.canvas.itemconfigure(self._window_id, width=event.width)

    def _on_mousewheel(self, event: tk.Event) -> str:
        # Só rola se o conteúdo exceder a altura visível
        bbox = self.canvas.bbox("all")
        if not bbox or (bbox[3] - bbox[1]) <= self.canvas.winfo_height():
            return "break"
        delta = -1 if event.delta > 0 else 1
        self.canvas.yview_scroll(delta * 2, "units")
        return "break"

    def _on_linux_scroll(self, direction: int) -> str:
        bbox = self.canvas.bbox("all")
        if not bbox or (bbox[3] - bbox[1]) <= self.canvas.winfo_height():
            return "break"
        self.canvas.yview_scroll(direction * 2, "units")
        return "break"

    def _bind_scroll_events(self, widget: tk.Widget) -> None:
        widget.bind("<MouseWheel>", self._on_mousewheel, add="+")
        widget.bind("<Button-4>", lambda _e: self._on_linux_scroll(-1), add="+")
        widget.bind("<Button-5>", lambda _e: self._on_linux_scroll(1), add="+")

    def bind_child_scroll(self, widget: tk.Widget) -> None:
        """Vincula eventos de scroll de mouse em um widget filho e todos os seus descendentes."""
        self._bind_scroll_events(widget)
        for child in widget.winfo_children():
            self.bind_child_scroll(child)

    def scroll_to_widget(self, widget: tk.Widget) -> None:
        """Garante que o widget filho especificado fique visível na área rolável."""
        try:
            self.update_idletasks()
            bbox = self.canvas.bbox("all")
            if not bbox:
                return
            total_h = bbox[3] - bbox[1]
            view_h = self.canvas.winfo_height()
            if total_h <= view_h or total_h <= 0:
                return
            y_top = widget.winfo_y()
            y_bottom = y_top + widget.winfo_height()
            cur_top = self.canvas.yview()[0] * total_h
            cur_bottom = self.canvas.yview()[1] * total_h
            if y_top < cur_top:
                self.canvas.yview_moveto(max(0.0, (y_top - 10) / total_h))
            elif y_bottom > cur_bottom:
                self.canvas.yview_moveto(max(0.0, (y_bottom - view_h + 14) / total_h))
        except tk.TclError:
            pass


class BlockCard(tk.Frame):
    """Cartão visual representando um bloco na sequência com ações rápidas e destaque em execução."""

    def __init__(
        self,
        parent: tk.Misc,
        index: int,
        total: int,
        block: ActionBlock,
        selected: bool,
        running: bool,
        locked: bool,
        on_select: Callable[[int], None],
        on_edit: Callable[[int], None],
        on_move_up: Callable[[int], None],
        on_move_down: Callable[[int], None],
        on_duplicate: Callable[[int], None],
        on_delete: Callable[[int], None],
    ) -> None:
        self._index = index
        self._selected = selected
        self._running = running
        self._locked = locked
        self._on_select = on_select
        self._on_edit = on_edit

        visual = BLOCK_VISUALS.get(block.type, BLOCK_VISUALS["click"])
        bg, border, border_w = self._compute_colors()

        super().__init__(
            parent,
            bg=bg,
            highlightthickness=border_w,
            highlightbackground=border,
            highlightcolor=border,
            padx=10,
            pady=8,
        )
        self.grid_columnconfigure(2, weight=1)

        # Linha 0: Número (#1) + Badge + Ações rápidas [↑][↓][✎][❐][✕]
        self._num_lbl = tk.Label(
            self,
            text=f"#{index + 1}",
            bg=bg,
            fg=Theme.BORDER_RUNNING if running else Theme.TEXT_SECONDARY,
            font=mono_font(10, "bold"),
            width=4,
            anchor="w",
        )
        self._num_lbl.grid(row=0, column=0, sticky="w")

        self._badge = tk.Canvas(self, width=96, height=24, bg=bg, highlightthickness=0, bd=0)
        draw_rounded_rect(self._badge, 1, 1, 95, 23, radius=6, fill=visual["bg"], outline=visual["color"], width=1)
        draw_icon(self._badge, visual["icon"], 14, 12, size=12, color=visual["color"])
        self._badge.create_text(
            26,
            12,
            text=t(f"badge.{block.type}"),
            fill=visual["color"],
            font=ui_font(8, "bold"),
            anchor="w",
        )
        self._badge.grid(row=0, column=1, padx=(0, 8), sticky="w")

        self._actions_frame = tk.Frame(self, bg=bg)
        self._actions_frame.grid(row=0, column=3, sticky="e")

        # Linha 1: Resumo do bloco em largura total (sempre legível mesmo em janelas estreitas)
        self._summary_lbl = tk.Label(
            self,
            text=block.summary(),
            bg=bg,
            fg=Theme.TEXT_PRIMARY,
            font=ui_font(9, "bold" if running else "normal"),
            anchor="w",
            justify="left",
            wraplength=280,
        )
        self._summary_lbl.grid(row=1, column=0, columnspan=4, sticky="ew", pady=(6, 0))
        self.bind("<Configure>", self._on_card_resize, add="+")

        self._btn_up = IconActionButton(
            self._actions_frame, "up", lambda: on_move_up(index), parent_bg=bg, tooltip=t("card.tip.up")
        )
        self._btn_down = IconActionButton(
            self._actions_frame, "down", lambda: on_move_down(index), parent_bg=bg, tooltip=t("card.tip.down")
        )
        self._btn_edit = IconActionButton(
            self._actions_frame, "edit", lambda: on_edit(index), parent_bg=bg, tooltip=t("card.tip.edit")
        )
        self._btn_dup = IconActionButton(
            self._actions_frame, "duplicate", lambda: on_duplicate(index), parent_bg=bg, tooltip=t("card.tip.duplicate")
        )
        self._btn_del = IconActionButton(
            self._actions_frame,
            "delete",
            lambda: on_delete(index),
            color=Theme.TEXT_SECONDARY,
            hover_color=Theme.ACCENT_DANGER,
            hover_bg=Theme.ACCENT_DANGER_BG,
            parent_bg=bg,
            tooltip=t("card.tip.delete"),
        )

        self._btn_up.pack(side="left", padx=1)
        self._btn_down.pack(side="left", padx=1)
        self._btn_edit.pack(side="left", padx=1)
        self._btn_dup.pack(side="left", padx=1)
        self._btn_del.pack(side="left", padx=1)

        self._btn_up.set_enabled(not locked and index > 0)
        self._btn_down.set_enabled(not locked and index < total - 1)
        self._btn_edit.set_enabled(not locked)
        self._btn_dup.set_enabled(not locked)
        self._btn_del.set_enabled(not locked)

        # Seleção por clique e edição por duplo clique
        for clickable in (self, self._num_lbl, self._badge, self._summary_lbl):
            clickable.bind("<Button-1>", self._handle_select, add="+")
            clickable.bind("<Double-Button-1>", self._handle_double_click, add="+")

    def _compute_colors(self) -> tuple[str, str, int]:
        if self._running:
            return Theme.BG_CARD_RUNNING, Theme.BORDER_RUNNING, 2
        if self._selected:
            return Theme.BG_CARD_SELECTED, Theme.BORDER_SELECTED, 1
        return Theme.BG_CARD, Theme.BORDER_SUBTLE, 1

    def _on_card_resize(self, event: tk.Event) -> None:
        usable = max(140, event.width - 24)
        self._summary_lbl.configure(wraplength=usable)

    def set_state(self, selected: bool, running: bool) -> None:
        self._selected = selected
        self._running = running
        bg, border, border_w = self._compute_colors()
        self.configure(
            bg=bg,
            highlightthickness=border_w,
            highlightbackground=border,
            highlightcolor=border,
        )
        self._num_lbl.configure(
            bg=bg,
            fg=Theme.BORDER_RUNNING if running else Theme.TEXT_SECONDARY,
        )
        self._badge.configure(bg=bg)
        self._summary_lbl.configure(bg=bg, font=ui_font(9, "bold" if running else "normal"))
        self._actions_frame.configure(bg=bg)
        for btn in (self._btn_up, self._btn_down, self._btn_edit, self._btn_dup, self._btn_del):
            btn.set_parent_bg(bg)

    def _handle_select(self, _event: tk.Event) -> None:
        self._on_select(self._index)

    def _handle_double_click(self, _event: tk.Event) -> None:
        if not self._locked:
            self._on_edit(self._index)
