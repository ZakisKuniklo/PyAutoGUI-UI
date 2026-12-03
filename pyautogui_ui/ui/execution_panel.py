"""Painel de configuração e controle de execução (modos de loop, contagem regressiva e Executar/Parar)."""

from __future__ import annotations

import tkinter as tk
from typing import Callable

from ..models.project import ExecutionConfig
from .theme import Theme, mono_font, style_entry, ui_font
from .widgets import RoundedButton


class ExecutionPanel(tk.Frame):
    """Painel inferior direito com controles de modo de execução, contagem regressiva e botões Executar/Parar."""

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
        self._running = False

        tk.Label(
            self,
            text="EXECUÇÃO",
            bg=Theme.BG_PANEL,
            fg=Theme.TEXT_SECONDARY,
            font=ui_font(9, "bold"),
            anchor="w",
        ).pack(fill="x", pady=(0, 6))

        self._mode_var = tk.StringVar(value="single")
        self._repeat_var = tk.StringVar(value="3")
        self._countdown_var = tk.StringVar(value="3")
        self._pause_var = tk.StringVar(value="0.1")
        self._minimize_var = tk.BooleanVar(value=False)

        # Modos de execução
        r1 = tk.Frame(self, bg=Theme.BG_PANEL)
        r1.pack(fill="x", pady=(0, 2))
        self._rb_single = tk.Radiobutton(
            r1, text="1x (Única)", variable=self._mode_var, value="single",
            command=self._notify_change,
            bg=Theme.BG_PANEL, fg=Theme.TEXT_PRIMARY, selectcolor=Theme.BG_INPUT,
            activebackground=Theme.BG_PANEL, activeforeground=Theme.TEXT_PRIMARY, font=ui_font(9),
        )
        self._rb_single.pack(side="left", padx=(0, 12))

        self._rb_fixed = tk.Radiobutton(
            r1, text="Loop Fixo:", variable=self._mode_var, value="fixed_loop",
            command=self._notify_change,
            bg=Theme.BG_PANEL, fg=Theme.TEXT_PRIMARY, selectcolor=Theme.BG_INPUT,
            activebackground=Theme.BG_PANEL, activeforeground=Theme.TEXT_PRIMARY, font=ui_font(9),
        )
        self._rb_fixed.pack(side="left")

        self._repeat_entry = style_entry(tk.Entry(r1, textvariable=self._repeat_var, width=5, font=mono_font(9)))
        self._repeat_entry.pack(side="left", padx=(4, 2), ipady=2)
        tk.Label(r1, text="x", bg=Theme.BG_PANEL, fg=Theme.TEXT_SECONDARY, font=ui_font(9)).pack(side="left")

        self._rb_sheet_text = tk.StringVar(value="Planilha (carregue um arquivo)")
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
        tk.Label(cd_row, text="Contagem regressiva:", bg=Theme.BG_PANEL, fg=Theme.TEXT_SECONDARY, font=ui_font(9)).pack(side="left")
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
        tk.Label(cd_row, text="s (1 a 10s)", bg=Theme.BG_PANEL, fg=Theme.TEXT_MUTED, font=ui_font(8)).pack(side="left")

        # Delay padrão entre comandos (pyautogui.PAUSE)
        pause_row = tk.Frame(self, bg=Theme.BG_PANEL)
        pause_row.pack(fill="x", pady=(0, 6))
        tk.Label(
            pause_row,
            text="Delay entre comandos:",
            bg=Theme.BG_PANEL,
            fg=Theme.TEXT_SECONDARY,
            font=ui_font(9),
        ).pack(side="left")
        self._pause_entry = style_entry(
            tk.Entry(pause_row, textvariable=self._pause_var, width=6, font=mono_font(9, "bold"))
        )
        self._pause_entry.pack(side="left", padx=(8, 4), ipady=2)
        tk.Label(
            pause_row,
            text="s (pyautogui.PAUSE)",
            bg=Theme.BG_PANEL,
            fg=Theme.TEXT_MUTED,
            font=ui_font(8),
        ).pack(side="left")

        # Minimizar automaticamente
        self._minimize_chk = tk.Checkbutton(
            self,
            text="Minimizar janela automaticamente ao executar",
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
        self._summary_var = tk.StringVar(value="0 blocos configurados")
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
            text="EXECUTAR",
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
            text="PARAR",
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
                return None, "Loop Fixo: informe um número inteiro >= 1."
            repeat_count = 1
        try:
            countdown = int(self._countdown_var.get().strip())
        except ValueError:
            return None, "Contagem regressiva deve ser um inteiro entre 1 e 10 segundos."
        try:
            pause_raw = self._pause_var.get().strip().replace(",", ".")
            pause_seconds = float(pause_raw) if pause_raw else 0.0
        except ValueError:
            return None, "Delay entre comandos (PAUSE) deve ser um número >= 0 (ex.: 0.1)."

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
        if has_spreadsheet:
            count_txt = f"{selected_rows} linha(s)" if selected_rows is not None else "seleção inválida"
            self._rb_sheet_text.set(f"Planilha ({count_txt})")
        else:
            self._rb_sheet_text.set("Planilha (nenhum arquivo)")
            if self._mode_var.get() == "spreadsheet":
                self._suppress = True
                self._mode_var.set("single")
                self._suppress = False
        self._refresh_control_states()

    def update_summary(self, block_count: int, selected_rows: int | None) -> None:
        mode = self._mode_var.get()
        b_lbl = "1 bloco" if block_count == 1 else f"{block_count} blocos"
        if mode == "single":
            self._summary_var.set(f"Resumo: {b_lbl} × 1 execução")
        elif mode == "fixed_loop":
            rep = self._repeat_var.get().strip() or "?"
            self._summary_var.set(f"Resumo: {b_lbl} × {rep} repetições")
        else:
            rows_txt = f"{selected_rows} linha(s)" if selected_rows is not None else "0 linhas"
            self._summary_var.set(f"Resumo: {b_lbl} × {rows_txt}")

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
