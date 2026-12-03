"""Painel de configuração e controle de execução (modos de loop, contagem regressiva, PAUSE e Executar/Parar)."""

from __future__ import annotations

import tkinter as tk
from typing import Callable

from ..models.project import ExecutionConfig
from ..services.i18n import t
from .theme import Theme, mono_font, style_entry, ui_font
from .widgets import RoundedButton


class ExecutionPanel(tk.Frame):
    """Painel inferior direito com controles de modo de execução, contagem regressiva, PAUSE e Executar/Parar."""

    def __init__(
        self,
        parent: tk.Misc,
        on_config_changed: Callable[[], None],
        on_run: Callable[[], None],
        on_stop: Callable[[], None],
    ) -> None:
        super().__init__(
            parent,
            bg=Theme.BG_PANEL,
            highlightthickness=1,
            highlightbackground=Theme.BORDER_SUBTLE,
            padx=12,
            pady=10,
        )
        self._on_config_changed = on_config_changed
        self._suppress = False
        self._has_spreadsheet = False
        self._last_selected_rows: int | None = None
        self._last_block_count: int = 0
        self._running = False

        self._title_lbl = tk.Label(
            self,
            text=t("exec.title"),
            bg=Theme.BG_PANEL,
            fg=Theme.TEXT_SECONDARY,
            font=ui_font(9, "bold"),
            anchor="w",
        )
        self._title_lbl.pack(fill="x", pady=(0, 6))

        self._mode_var = tk.StringVar(value="single")
        self._repeat_var = tk.StringVar(value="3")
        self._countdown_var = tk.StringVar(value="3")
        self._pause_var = tk.StringVar(value="0.1")
        self._minimize_var = tk.BooleanVar(value=False)

        # Modos de execução
        r1 = tk.Frame(self, bg=Theme.BG_PANEL)
        r1.pack(fill="x", pady=(0, 2))
        self._rb_single = tk.Radiobutton(
            r1, text=t("exec.mode_single"), variable=self._mode_var, value="single",
            command=self._notify_change,
            bg=Theme.BG_PANEL, fg=Theme.TEXT_PRIMARY, selectcolor=Theme.BG_INPUT,
            activebackground=Theme.BG_PANEL, activeforeground=Theme.TEXT_PRIMARY, font=ui_font(9),
        )
        self._rb_single.pack(side="left", padx=(0, 12))

        self._rb_fixed = tk.Radiobutton(
            r1, text=t("exec.mode_fixed"), variable=self._mode_var, value="fixed_loop",
            command=self._notify_change,
            bg=Theme.BG_PANEL, fg=Theme.TEXT_PRIMARY, selectcolor=Theme.BG_INPUT,
            activebackground=Theme.BG_PANEL, activeforeground=Theme.TEXT_PRIMARY, font=ui_font(9),
        )
        self._rb_fixed.pack(side="left")

        self._repeat_entry = style_entry(tk.Entry(r1, textvariable=self._repeat_var, width=5, font=mono_font(9)))
        self._repeat_entry.pack(side="left", padx=(4, 2), ipady=2)
        tk.Label(r1, text="x", bg=Theme.BG_PANEL, fg=Theme.TEXT_SECONDARY, font=ui_font(9)).pack(side="left")

        self._rb_sheet_text = tk.StringVar(value=t("exec.mode_sheet_none"))
        self._rb_sheet = tk.Radiobutton(
            self, textvariable=self._rb_sheet_text, variable=self._mode_var, value="spreadsheet",
            command=self._notify_change,
            bg=Theme.BG_PANEL, fg=Theme.TEXT_PRIMARY, selectcolor=Theme.BG_INPUT,
            disabledforeground=Theme.TEXT_MUTED,
            activebackground=Theme.BG_PANEL, activeforeground=Theme.TEXT_PRIMARY, font=ui_font(9),
        )
        self._rb_sheet.pack(anchor="w", pady=(0, 6))

        # Contagem regressiva (1 a 10s)
        cd_row = tk.Frame(self, bg=Theme.BG_PANEL)
        cd_row.pack(fill="x", pady=(2, 6))
        self._cd_lbl = tk.Label(cd_row, text=t("exec.countdown_label"), bg=Theme.BG_PANEL, fg=Theme.TEXT_SECONDARY, font=ui_font(9))
        self._cd_lbl.pack(side="left")
        self._countdown_spin = tk.Spinbox(
            cd_row,
            from_=1,
            to=10,
            textvariable=self._countdown_var,
            width=4,
            command=self._notify_change,
            bg=Theme.BG_INPUT,
            fg=Theme.TEXT_PRIMARY,
            buttonbackground=Theme.BG_BUTTON,
            insertbackground=Theme.TEXT_PRIMARY,
            disabledbackground=Theme.BG_PANEL,
            disabledforeground=Theme.TEXT_MUTED,
            highlightthickness=1,
            highlightbackground=Theme.BORDER_SUBTLE,
            relief="flat",
            font=mono_font(9, "bold"),
        )
        self._countdown_spin.pack(side="left", padx=(8, 4), ipady=2)
        self._cd_hint_lbl = tk.Label(cd_row, text=t("exec.countdown_hint"), bg=Theme.BG_PANEL, fg=Theme.TEXT_MUTED, font=ui_font(8))
        self._cd_hint_lbl.pack(side="left")

        # Delay padrão entre comandos (pyautogui.PAUSE)
        pause_row = tk.Frame(self, bg=Theme.BG_PANEL)
        pause_row.pack(fill="x", pady=(0, 6))
        self._pause_lbl = tk.Label(
            pause_row,
            text=t("exec.pause_label"),
            bg=Theme.BG_PANEL,
            fg=Theme.TEXT_SECONDARY,
            font=ui_font(9),
        )
        self._pause_lbl.pack(side="left")
        self._pause_entry = style_entry(
            tk.Entry(pause_row, textvariable=self._pause_var, width=6, font=mono_font(9, "bold"))
        )
        self._pause_entry.pack(side="left", padx=(8, 4), ipady=2)
        self._pause_hint_lbl = tk.Label(
            pause_row,
            text=t("exec.pause_hint"),
            bg=Theme.BG_PANEL,
            fg=Theme.TEXT_MUTED,
            font=ui_font(8),
        )
        self._pause_hint_lbl.pack(side="left")

        # Minimizar automaticamente
        self._minimize_chk = tk.Checkbutton(
            self,
            text=t("exec.minimize"),
            variable=self._minimize_var,
            command=self._notify_change,
            bg=Theme.BG_PANEL,
            fg=Theme.TEXT_PRIMARY,
            selectcolor=Theme.BG_INPUT,
            activebackground=Theme.BG_PANEL,
            activeforeground=Theme.TEXT_PRIMARY,
            font=ui_font(9),
        )
        self._minimize_chk.pack(anchor="w", pady=(0, 8))

        # Resumo consolidado
        self._summary_var = tk.StringVar(value="")
        tk.Label(
            self,
            textvariable=self._summary_var,
            bg=Theme.BG_CARD,
            fg=Theme.TEXT_SECONDARY,
            font=ui_font(9),
            padx=8,
            pady=5,
            anchor="w",
        ).pack(fill="x", pady=(0, 10))

        # Botões Executar / Parar
        btn_row = tk.Frame(self, bg=Theme.BG_PANEL)
        btn_row.pack(fill="x")

        self._btn_run = RoundedButton(
            btn_row,
            text=t("exec.run_btn"),
            icon="play",
            icon_color="#052E16",
            command=on_run,
            bg_color=Theme.ACCENT_TEXT,
            hover_color=Theme.ACCENT_TEXT_HOVER,
            fg_color="#052E16",
            border_color=Theme.ACCENT_TEXT,
            height=38,
            width=185,
            font_size=10,
            font_weight="bold",
            parent_bg=Theme.BG_PANEL,
        )
        self._btn_run.pack(side="left", fill="x", expand=True, padx=(0, 8))

        self._btn_stop = RoundedButton(
            btn_row,
            text=t("exec.stop_btn"),
            icon="stop",
            icon_color="#FFFFFF",
            command=on_stop,
            bg_color=Theme.ACCENT_DANGER,
            hover_color=Theme.ACCENT_DANGER_HOVER,
            fg_color="#FFFFFF",
            border_color=Theme.ACCENT_DANGER,
            height=38,
            width=120,
            font_size=10,
            font_weight="bold",
            parent_bg=Theme.BG_PANEL,
        )
        self._btn_stop.pack(side="right")
        self._btn_stop.set_enabled(False)

        self._repeat_var.trace_add("write", lambda *_: self._notify_change())
        self._countdown_var.trace_add("write", lambda *_: self._notify_change())
        self._pause_var.trace_add("write", lambda *_: self._notify_change())

    def apply_language(self) -> None:
        """Atualiza todos os rótulos e botões do painel para o idioma ativo."""
        self._title_lbl.configure(text=t("exec.title"))
        self._rb_single.configure(text=t("exec.mode_single"))
        self._rb_fixed.configure(text=t("exec.mode_fixed"))
        self._cd_lbl.configure(text=t("exec.countdown_label"))
        self._cd_hint_lbl.configure(text=t("exec.countdown_hint"))
        self._pause_lbl.configure(text=t("exec.pause_label"))
        self._pause_hint_lbl.configure(text=t("exec.pause_hint"))
        self._minimize_chk.configure(text=t("exec.minimize"))
        self._btn_run.set_text(t("exec.run_btn"))
        self._btn_stop.set_text(t("exec.stop_btn"))
        self.set_spreadsheet_status(self._has_spreadsheet, self._last_selected_rows)
        self.update_summary(self._last_block_count, self._last_selected_rows)

    def load_config(self, cfg: ExecutionConfig) -> None:
        self._suppress = True
        try:
            self._mode_var.set(cfg.mode)
            self._repeat_var.set(str(cfg.repeat_count))
            self._countdown_var.set(str(cfg.countdown_seconds))
            self._pause_var.set(f"{float(cfg.pause_seconds):g}")
            self._minimize_var.set(cfg.minimize_on_run)
        finally:
            self._suppress = False
        self._refresh_control_states()

    def read_config(self) -> tuple[ExecutionConfig | None, str | None]:
        mode = self._mode_var.get()
        try:
            repeat_count = int(self._repeat_var.get().strip())
        except ValueError:
            if mode == "fixed_loop":
                return None, t("exec.err_fixed_loop")
            repeat_count = 1
        try:
            countdown = int(self._countdown_var.get().strip())
        except ValueError:
            return None, t("exec.err_countdown")
        try:
            pause_raw = self._pause_var.get().strip().replace(",", ".")
            pause_seconds = float(pause_raw) if pause_raw else 0.0
        except ValueError:
            return None, t("exec.err_pause")

        cfg = ExecutionConfig(
            mode=mode,  # type: ignore[arg-type]
            repeat_count=max(1, repeat_count) if mode != "fixed_loop" else repeat_count,
            countdown_seconds=countdown,
            pause_seconds=pause_seconds,
            minimize_on_run=self._minimize_var.get(),
        )
        errors = cfg.validate()
        if errors:
            return None, errors[0]
        return cfg, None

    def set_spreadsheet_status(self, has_spreadsheet: bool, selected_rows: int | None) -> None:
        self._has_spreadsheet = has_spreadsheet
        self._last_selected_rows = selected_rows
        if has_spreadsheet:
            if selected_rows is not None:
                self._rb_sheet_text.set(t("exec.mode_sheet_rows", count=selected_rows))
            else:
                self._rb_sheet_text.set(t("exec.mode_sheet_invalid"))
        else:
            self._rb_sheet_text.set(t("exec.mode_sheet_none"))
            if self._mode_var.get() == "spreadsheet":
                self._suppress = True
                self._mode_var.set("single")
                self._suppress = False
        self._refresh_control_states()

    def update_summary(self, block_count: int, selected_rows: int | None) -> None:
        self._last_block_count = block_count
        self._last_selected_rows = selected_rows
        mode = self._mode_var.get()
        b_lbl = t("exec.blocks_one") if block_count == 1 else t("exec.blocks_many", count=block_count)
        if mode == "single":
            self._summary_var.set(t("exec.summary_single", blocks=b_lbl))
        elif mode == "fixed_loop":
            rep = self._repeat_var.get().strip() or "?"
            self._summary_var.set(t("exec.summary_fixed", blocks=b_lbl, repeat=rep))
        else:
            rows_txt = t("exec.rows_count", count=selected_rows) if selected_rows is not None else t("exec.rows_zero")
            self._summary_var.set(t("exec.summary_sheet", blocks=b_lbl, rows=rows_txt))

    def set_running(self, running: bool) -> None:
        self._running = running
        self._btn_run.set_enabled(not running)
        self._btn_stop.set_enabled(running)
        self._refresh_control_states()

    def _refresh_control_states(self) -> None:
        editable = not self._running
        state = "normal" if editable else "disabled"
        self._rb_single.configure(state=state)
        self._rb_fixed.configure(state=state)
        self._rb_sheet.configure(state="normal" if (editable and self._has_spreadsheet) else "disabled")
        self._repeat_entry.configure(
            state="normal" if (editable and self._mode_var.get() == "fixed_loop") else "disabled"
        )
        self._countdown_spin.configure(state=state)
        self._pause_entry.configure(state=state)
        self._minimize_chk.configure(state=state)

    def _notify_change(self) -> None:
        self._refresh_control_states()
        if not self._suppress:
            self._on_config_changed()
