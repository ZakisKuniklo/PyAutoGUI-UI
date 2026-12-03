"""Diálogo modal de Preferências (Idioma e todos os parâmetros globais do PyAutoGUI)."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Callable

from ..models.preferences import AppPreferences, PyAutoGUISettings
from ..services.i18n import LANGUAGE_DISPLAY_NAMES, SUPPORTED_LANGUAGES, t
from .theme import Theme, mono_font, style_entry, ui_font
from .widgets import RoundedButton


def _parse_float_input(raw: str, label: str) -> float:
    try:
        return float(raw.strip().replace(",", "."))
    except ValueError as exc:
        raise ValueError(t("dlg.err_float", label=label)) from exc


def _parse_int_input(raw: str, label: str) -> int:
    try:
        return int(raw.strip())
    except ValueError as exc:
        raise ValueError(t("dlg.err_int", label=label)) from exc


class PreferencesDialog(tk.Toplevel):
    """Modal de Preferências com 2 seções (Geral & Idioma + Parâmetros do PyAutoGUI)."""

    def __init__(
        self,
        parent: tk.Misc,
        current: AppPreferences,
        confirm_disable_failsafe: Callable[[], bool] | None = None,
    ) -> None:
        super().__init__(parent)
        self.result: AppPreferences | None = None
        self._initial_failsafe = bool(current.pyautogui.failsafe)
        self._confirm_disable_failsafe = confirm_disable_failsafe

        self.title(t("prefs.title"))
        self.configure(bg=Theme.BG_PANEL)
        self.resizable(False, False)
        self.transient(parent.winfo_toplevel())
        self.grab_set()

        # Mapeamento de idiomas (display <-> code)
        self._lang_codes = list(SUPPORTED_LANGUAGES)
        self._lang_labels = [LANGUAGE_DISPLAY_NAMES[c] for c in self._lang_codes]
        self._label_to_code = {LANGUAGE_DISPLAY_NAMES[c]: c for c in self._lang_codes}

        # Variáveis do formulário
        self._lang_var = tk.StringVar()
        self._countdown_var = tk.StringVar()
        self._minimize_var = tk.BooleanVar()
        self._paste_settle_var = tk.StringVar()

        self._pause_var = tk.StringVar()
        self._failsafe_var = tk.BooleanVar()
        self._min_dur_var = tk.StringVar()
        self._min_sleep_var = tk.StringVar()
        self._darwin_var = tk.StringVar()
        self._log_ss_var = tk.BooleanVar()
        self._log_ss_limit_var = tk.StringVar()
        self._error_var = tk.StringVar(value="")

        self._build_ui()
        self._load_values(current)

        self.bind("<Escape>", lambda _e: self._on_cancel())
        self.protocol("WM_DELETE_WINDOW", self._on_cancel)
        self._center_over_parent(parent, 540, 610)

    def _build_ui(self) -> None:
        body = tk.Frame(self, bg=Theme.BG_PANEL, padx=18, pady=14)
        body.pack(fill="both", expand=True)

        tk.Label(
            body,
            text=t("prefs.title"),
            bg=Theme.BG_PANEL,
            fg=Theme.TEXT_PRIMARY,
            font=ui_font(13, "bold"),
            anchor="w",
        ).pack(fill="x", pady=(0, 10))

        # --- Seção 1: Geral & Idioma ---
        sec1 = tk.Frame(
            body,
            bg=Theme.BG_CARD,
            highlightthickness=1,
            highlightbackground=Theme.BORDER_SUBTLE,
            padx=12,
            pady=10,
        )
        sec1.pack(fill="x", pady=(0, 10))

        tk.Label(
            sec1,
            text=t("prefs.section.general").upper(),
            bg=Theme.BG_CARD,
            fg=Theme.ACCENT_MOUSE,
            font=ui_font(9, "bold"),
            anchor="w",
        ).pack(fill="x", pady=(0, 8))

        # Idioma
        r_lang = tk.Frame(sec1, bg=Theme.BG_CARD)
        r_lang.pack(fill="x", pady=3)
        tk.Label(r_lang, text=t("prefs.language"), bg=Theme.BG_CARD, fg=Theme.TEXT_PRIMARY, font=ui_font(9)).pack(side="left")
        self._lang_combo = ttk.Combobox(
            r_lang,
            textvariable=self._lang_var,
            values=self._lang_labels,
            state="readonly",
            style="Dark.TCombobox",
            width=22,
        )
        self._lang_combo.pack(side="right")

        # Contagem regressiva padrão
        r_cd = tk.Frame(sec1, bg=Theme.BG_CARD)
        r_cd.pack(fill="x", pady=3)
        tk.Label(r_cd, text=t("prefs.default_countdown"), bg=Theme.BG_CARD, fg=Theme.TEXT_SECONDARY, font=ui_font(9)).pack(side="left")
        self._cd_spin = tk.Spinbox(
            r_cd,
            from_=1,
            to=10,
            textvariable=self._countdown_var,
            width=6,
            bg=Theme.BG_INPUT,
            fg=Theme.TEXT_PRIMARY,
            buttonbackground=Theme.BG_BUTTON,
            insertbackground=Theme.TEXT_PRIMARY,
            highlightthickness=1,
            highlightbackground=Theme.BORDER_SUBTLE,
            relief="flat",
            font=mono_font(9, "bold"),
        )
        self._cd_spin.pack(side="right", ipady=2)

        # Pausa de acomodação do clipboard UTF-8
        r_clip = tk.Frame(sec1, bg=Theme.BG_CARD)
        r_clip.pack(fill="x", pady=3)
        tk.Label(r_clip, text=t("prefs.paste_settle"), bg=Theme.BG_CARD, fg=Theme.TEXT_SECONDARY, font=ui_font(9)).pack(side="left")
        style_entry(tk.Entry(r_clip, textvariable=self._paste_settle_var, width=8, font=mono_font(9))).pack(side="right", ipady=2)

        # Minimizar por padrão
        tk.Checkbutton(
            sec1,
            text=t("prefs.default_minimize"),
            variable=self._minimize_var,
            bg=Theme.BG_CARD,
            fg=Theme.TEXT_PRIMARY,
            selectcolor=Theme.BG_INPUT,
            activebackground=Theme.BG_CARD,
            activeforeground=Theme.TEXT_PRIMARY,
            font=ui_font(9),
        ).pack(anchor="w", pady=(6, 0))

        # --- Seção 2: Parâmetros do PyAutoGUI ---
        sec2 = tk.Frame(
            body,
            bg=Theme.BG_CARD,
            highlightthickness=1,
            highlightbackground=Theme.BORDER_SUBTLE,
            padx=12,
            pady=10,
        )
        sec2.pack(fill="x", pady=(0, 8))

        tk.Label(
            sec2,
            text=t("prefs.section.pyautogui").upper(),
            bg=Theme.BG_CARD,
            fg=Theme.ACCENT_WAIT,
            font=ui_font(9, "bold"),
            anchor="w",
        ).pack(fill="x", pady=(0, 8))

        for label_key, var in (
            ("prefs.pause", self._pause_var),
            ("prefs.minimum_duration", self._min_dur_var),
            ("prefs.minimum_sleep", self._min_sleep_var),
            ("prefs.darwin_catch_up", self._darwin_var),
        ):
            row = tk.Frame(sec2, bg=Theme.BG_CARD)
            row.pack(fill="x", pady=3)
            tk.Label(row, text=t(label_key), bg=Theme.BG_CARD, fg=Theme.TEXT_SECONDARY, font=ui_font(9)).pack(side="left")
            style_entry(tk.Entry(row, textvariable=var, width=8, font=mono_font(9))).pack(side="right", ipady=2)

        tk.Checkbutton(
            sec2,
            text=t("prefs.failsafe"),
            variable=self._failsafe_var,
            bg=Theme.BG_CARD,
            fg=Theme.TEXT_PRIMARY,
            selectcolor=Theme.BG_INPUT,
            activebackground=Theme.BG_CARD,
            activeforeground=Theme.TEXT_PRIMARY,
            font=ui_font(9, "bold"),
        ).pack(anchor="w", pady=(8, 4))

        r_log = tk.Frame(sec2, bg=Theme.BG_CARD)
        r_log.pack(fill="x", pady=(4, 2))
        tk.Checkbutton(
            r_log,
            text=t("prefs.log_screenshots"),
            variable=self._log_ss_var,
            command=self._toggle_log_limit,
            bg=Theme.BG_CARD,
            fg=Theme.TEXT_PRIMARY,
            selectcolor=Theme.BG_INPUT,
            activebackground=Theme.BG_CARD,
            activeforeground=Theme.TEXT_PRIMARY,
            font=ui_font(9),
        ).pack(side="left")

        r_lim = tk.Frame(sec2, bg=Theme.BG_CARD)
        r_lim.pack(fill="x", pady=(2, 0))
        tk.Label(r_lim, text=t("prefs.log_screenshots_limit"), bg=Theme.BG_CARD, fg=Theme.TEXT_SECONDARY, font=ui_font(9)).pack(side="left")
        self._limit_entry = style_entry(tk.Entry(r_lim, textvariable=self._log_ss_limit_var, width=8, font=mono_font(9)))
        self._limit_entry.pack(side="right", ipady=2)

        # Erro de validação inline
        tk.Label(
            body,
            textvariable=self._error_var,
            bg=Theme.BG_PANEL,
            fg=Theme.ACCENT_DANGER,
            font=ui_font(9),
            anchor="w",
            justify="left",
            wraplength=500,
        ).pack(fill="x", pady=(4, 8))

        # Rodapé de ações
        footer = tk.Frame(body, bg=Theme.BG_PANEL)
        footer.pack(fill="x")

        RoundedButton(
            footer,
            text=t("prefs.restore_defaults"),
            command=self._on_restore_defaults,
            bg_color=Theme.BG_BUTTON,
            hover_color=Theme.BG_BUTTON_HOVER,
            width=155,
            height=34,
            font_size=9,
            parent_bg=Theme.BG_PANEL,
        ).pack(side="left")

        RoundedButton(
            footer,
            text=t("prefs.save"),
            command=self._on_save,
            bg_color=Theme.ACCENT_TEXT,
            hover_color=Theme.ACCENT_TEXT_HOVER,
            fg_color="#052E16",
            border_color=Theme.ACCENT_TEXT,
            font_weight="bold",
            width=110,
            height=34,
            parent_bg=Theme.BG_PANEL,
        ).pack(side="right", padx=(8, 0))

        RoundedButton(
            footer,
            text=t("prefs.cancel"),
            command=self._on_cancel,
            bg_color=Theme.BG_BUTTON,
            hover_color=Theme.BG_BUTTON_HOVER,
            width=95,
            height=34,
            parent_bg=Theme.BG_PANEL,
        ).pack(side="right")

    def _center_over_parent(self, parent: tk.Misc, width: int, height: int) -> None:
        self.update_idletasks()
        top = parent.winfo_toplevel()
        px = max(20, top.winfo_rootx() + (top.winfo_width() - width) // 2)
        py = max(20, top.winfo_rooty() + (top.winfo_height() - height) // 2)
        self.geometry(f"{width}x{height}+{px}+{py}")

    def _load_values(self, prefs: AppPreferences) -> None:
        self._lang_var.set(LANGUAGE_DISPLAY_NAMES.get(prefs.language, LANGUAGE_DISPLAY_NAMES["pt_BR"]))
        self._countdown_var.set(str(prefs.default_countdown_seconds))
        self._minimize_var.set(bool(prefs.default_minimize_on_run))
        self._paste_settle_var.set(f"{float(prefs.paste_settle_seconds):g}")

        pg = prefs.pyautogui
        self._pause_var.set(f"{float(pg.pause):g}")
        self._failsafe_var.set(bool(pg.failsafe))
        self._min_dur_var.set(f"{float(pg.minimum_duration):g}")
        self._min_sleep_var.set(f"{float(pg.minimum_sleep):g}")
        self._darwin_var.set(f"{float(pg.darwin_catch_up_time):g}")
        self._log_ss_var.set(bool(pg.log_screenshots))
        self._log_ss_limit_var.set(str(pg.log_screenshots_limit))
        self._toggle_log_limit()

    def _toggle_log_limit(self) -> None:
        self._limit_entry.configure(state="normal" if self._log_ss_var.get() else "disabled")

    def _on_restore_defaults(self) -> None:
        self._error_var.set("")
        self._load_values(AppPreferences())

    def _build_preferences(self) -> AppPreferences | None:
        try:
            countdown = _parse_int_input(self._countdown_var.get(), "Contagem regressiva")
            paste_settle = _parse_float_input(self._paste_settle_var.get(), "Clipboard settle")
            pause = _parse_float_input(self._pause_var.get(), "PAUSE")
            min_dur = _parse_float_input(self._min_dur_var.get(), "MINIMUM_DURATION")
            min_sleep = _parse_float_input(self._min_sleep_var.get(), "MINIMUM_SLEEP")
            darwin = _parse_float_input(self._darwin_var.get(), "DARWIN_CATCH_UP_TIME")
            ss_limit = _parse_int_input(self._log_ss_limit_var.get(), "LOG_SCREENSHOTS_LIMIT")
        except ValueError as exc:
            self._error_var.set(str(exc))
            return None

        lang_code = self._label_to_code.get(self._lang_var.get(), "pt_BR")
        prefs = AppPreferences(
            language=lang_code,  # type: ignore[arg-type]
            default_countdown_seconds=countdown,
            default_minimize_on_run=bool(self._minimize_var.get()),
            paste_settle_seconds=paste_settle,
            pyautogui=PyAutoGUISettings(
                pause=pause,
                failsafe=bool(self._failsafe_var.get()),
                minimum_duration=min_dur,
                minimum_sleep=min_sleep,
                darwin_catch_up_time=darwin,
                log_screenshots=bool(self._log_ss_var.get()),
                log_screenshots_limit=ss_limit,
            ),
        )
        errors = prefs.validate()
        if errors:
            self._error_var.set(errors[0])
            return None
        return prefs

    def _on_save(self) -> None:
        self._error_var.set("")
        prefs = self._build_preferences()
        if prefs is None:
            return

        # RN-01 / UC-14 FA-01: confirmação explícita ao desativar FAILSAFE
        if not prefs.pyautogui.failsafe:
            if self._confirm_disable_failsafe is not None:
                confirmed = self._confirm_disable_failsafe()
            else:
                confirmed = bool(
                    messagebox.askyesno(
                        t("prefs.failsafe_warn_title"),
                        t("prefs.failsafe_warn_body"),
                        icon="warning",
                        default="no",
                        parent=self,
                    )
                )
            if not confirmed:
                self._failsafe_var.set(True)
                return

        self.result = prefs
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
