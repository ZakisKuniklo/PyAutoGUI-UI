"""Painel lateral de integração com planilhas (.xlsx/.csv), prévia, intervalo e filtros."""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import ttk
from typing import Callable

from ..models.project import FilterRule, SpreadsheetConfig, get_filter_operator_labels
from ..services.i18n import t
from ..services.spreadsheet import SpreadsheetError, SpreadsheetMatrix, resolve_rows
from .theme import Theme, mono_font, style_entry, ui_font
from .widgets import IconActionButton, RoundedButton


class FilterRuleDialog(tk.Toplevel):
    """Diálogo modal compacto para criar uma regra de filtro condicional."""

    def __init__(self, parent: tk.Misc, headers: list[str]) -> None:
        super().__init__(parent)
        self.result: FilterRule | None = None
        self.title(t("filter_dlg.title"))
        self.configure(bg=Theme.BG_PANEL)
        self.resizable(False, False)
        self.transient(parent.winfo_toplevel())
        self.grab_set()

        self._col_var = tk.StringVar(value=headers[0] if headers else "")
        op_map = get_filter_operator_labels()
        self._op_label_to_key = {label: key for key, label in op_map.items()}
        self._op_labels = list(op_map.values())
        self._op_var = tk.StringVar(value=self._op_labels[0])
        self._val_var = tk.StringVar(value="")
        self._cs_var = tk.BooleanVar(value=False)

        body = tk.Frame(self, bg=Theme.BG_PANEL, padx=16, pady=14)
        body.pack(fill="both", expand=True)

        tk.Label(
            body, text=t("filter_dlg.heading"),
            bg=Theme.BG_PANEL, fg=Theme.TEXT_PRIMARY, font=ui_font(11, "bold"), anchor="w",
        ).pack(fill="x", pady=(0, 10))

        tk.Label(body, text=t("filter_dlg.column"), bg=Theme.BG_PANEL, fg=Theme.TEXT_SECONDARY, font=ui_font(9, "bold"), anchor="w").pack(fill="x")
        ttk.Combobox(body, textvariable=self._col_var, values=headers, state="readonly", style="Dark.TCombobox").pack(fill="x", pady=(3, 8))

        tk.Label(body, text=t("filter_dlg.operator"), bg=Theme.BG_PANEL, fg=Theme.TEXT_SECONDARY, font=ui_font(9, "bold"), anchor="w").pack(fill="x")
        op_cb = ttk.Combobox(body, textvariable=self._op_var, values=self._op_labels, state="readonly", style="Dark.TCombobox")
        op_cb.pack(fill="x", pady=(3, 8))
        op_cb.bind("<<ComboboxSelected>>", lambda _e: self._toggle_value())

        tk.Label(body, text=t("filter_dlg.value"), bg=Theme.BG_PANEL, fg=Theme.TEXT_SECONDARY, font=ui_font(9, "bold"), anchor="w").pack(fill="x")
        self._val_entry = style_entry(tk.Entry(body, textvariable=self._val_var, font=ui_font(10)))
        self._val_entry.pack(fill="x", pady=(3, 8), ipady=4)

        self._cs_chk = tk.Checkbutton(
            body,
            text=t("filter_dlg.case_sensitive"),
            variable=self._cs_var,
            bg=Theme.BG_PANEL,
            fg=Theme.TEXT_PRIMARY,
            selectcolor=Theme.BG_INPUT,
            activebackground=Theme.BG_PANEL,
            activeforeground=Theme.TEXT_PRIMARY,
            font=ui_font(9),
        )
        self._cs_chk.pack(anchor="w", pady=(0, 10))

        btns = tk.Frame(body, bg=Theme.BG_PANEL)
        btns.pack(fill="x")
        RoundedButton(
            btns, text=t("filter_dlg.add"), command=self._confirm,
            bg_color=Theme.ACCENT_TEXT, hover_color=Theme.ACCENT_TEXT_HOVER,
            fg_color="#052E16", border_color=Theme.ACCENT_TEXT, font_weight="bold",
            width=105, height=32, parent_bg=Theme.BG_PANEL,
        ).pack(side="right", padx=(8, 0))
        RoundedButton(
            btns, text=t("filter_dlg.cancel"), command=self._cancel,
            bg_color=Theme.BG_BUTTON, hover_color=Theme.BG_BUTTON_HOVER,
            width=90, height=32, parent_bg=Theme.BG_PANEL,
        ).pack(side="right")

        self.bind("<Escape>", lambda _e: self._cancel())
        self.bind("<Return>", lambda _e: self._confirm())
        self.protocol("WM_DELETE_WINDOW", self._cancel)

        self.update_idletasks()
        top = parent.winfo_toplevel()
        w, h = 380, 310
        x = max(20, top.winfo_rootx() + (top.winfo_width() - w) // 2)
        y = max(20, top.winfo_rooty() + (top.winfo_height() - h) // 2)
        self.geometry(f"{w}x{h}+{x}+{y}")

    def _toggle_value(self) -> None:
        op_key = self._op_label_to_key.get(self._op_var.get(), "equals")
        disabled = op_key in ("not_empty", "is_empty")
        self._val_entry.configure(state="disabled" if disabled else "normal")
        self._cs_chk.configure(state="disabled" if disabled else "normal")

    def _confirm(self) -> None:
        col = self._col_var.get()
        if not col:
            return
        op_key = self._op_label_to_key.get(self._op_var.get(), "equals")
        self.result = FilterRule(
            column=col,
            operator=op_key,  # type: ignore[arg-type]
            value="" if op_key in ("not_empty", "is_empty") else self._val_var.get(),
            case_sensitive=False if op_key in ("not_empty", "is_empty") else self._cs_var.get(),
        )
        self._close()

    def _cancel(self) -> None:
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


class SpreadsheetPanel(tk.Frame):
    """Painel de planilha (.xlsx/.csv), seleção de aba, cabeçalho, prévia, intervalo e filtros."""

    def __init__(
        self,
        parent: tk.Misc,
        on_load_file: Callable[[], None],
        on_reload_file: Callable[[], None],
        on_unlink_file: Callable[[], None],
        on_sheet_options_changed: Callable[[str | None, bool], None],
        on_selection_changed: Callable[[], None],
    ) -> None:
        super().__init__(
            parent,
            bg=Theme.BG_PANEL,
            highlightthickness=1,
            highlightbackground=Theme.BORDER_SUBTLE,
            padx=12,
            pady=10,
        )
        self._on_sheet_options_changed = on_sheet_options_changed
        self._on_selection_changed = on_selection_changed
        self._matrix: SpreadsheetMatrix | None = None
        self._config: SpreadsheetConfig | None = None
        self._locked = False
        self._suppress_callbacks = False

        # Cabeçalho do painel
        hdr = tk.Frame(self, bg=Theme.BG_PANEL)
        hdr.pack(fill="x", pady=(0, 8))
        self._title_lbl = tk.Label(
            hdr,
            text=t("sheet.title"),
            bg=Theme.BG_PANEL,
            fg=Theme.TEXT_SECONDARY,
            font=ui_font(9, "bold"),
            anchor="w",
        )
        self._title_lbl.pack(side="left")

        # Botões de ação
        btn_row = tk.Frame(self, bg=Theme.BG_PANEL)
        btn_row.pack(fill="x", pady=(0, 8))

        self._btn_load = RoundedButton(
            btn_row, text=t("sheet.load_btn"), icon="spreadsheet", command=on_load_file,
            bg_color=Theme.BG_BUTTON, hover_color=Theme.BG_BUTTON_HOVER,
            height=30, width=172, font_size=9, font_weight="bold", parent_bg=Theme.BG_PANEL,
        )
        self._btn_load.pack(side="left")

        self._btn_unlink = IconActionButton(
            btn_row, "delete", on_unlink_file,
            color=Theme.TEXT_SECONDARY, hover_color=Theme.ACCENT_DANGER,
            hover_bg=Theme.ACCENT_DANGER_BG, parent_bg=Theme.BG_PANEL, size=30,
            tooltip=t("sheet.unlink_tip"),
        )
        self._btn_unlink.pack(side="right", padx=(4, 0))

        self._btn_reload = IconActionButton(
            btn_row, "reload", on_reload_file,
            color=Theme.TEXT_SECONDARY, hover_color=Theme.TEXT_PRIMARY,
            hover_bg=Theme.BG_BUTTON_HOVER, parent_bg=Theme.BG_PANEL, size=30,
            tooltip=t("sheet.reload_tip"),
        )
        self._btn_reload.pack(side="right")

        # Info do arquivo
        self._file_var = tk.StringVar(value=t("sheet.none_loaded"))
        tk.Label(
            self,
            textvariable=self._file_var,
            bg=Theme.BG_PANEL,
            fg=Theme.TEXT_PRIMARY,
            font=ui_font(9, "bold"),
            anchor="w",
        ).pack(fill="x")

        # Aba (.xlsx) + 1ª linha é cabeçalho
        opt_row = tk.Frame(self, bg=Theme.BG_PANEL)
        opt_row.pack(fill="x", pady=(6, 4))

        self._tab_lbl = tk.Label(opt_row, text=t("sheet.tab_label"), bg=Theme.BG_PANEL, fg=Theme.TEXT_SECONDARY, font=ui_font(8))
        self._tab_lbl.pack(side="left", padx=(0, 4))
        self._sheet_var = tk.StringVar(value="")
        self._sheet_combo = ttk.Combobox(
            opt_row,
            textvariable=self._sheet_var,
            state="disabled",
            style="Dark.TCombobox",
            width=14,
        )
        self._sheet_combo.pack(side="left", padx=(0, 8))
        self._sheet_combo.bind("<<ComboboxSelected>>", self._handle_sheet_change)

        self._has_header_var = tk.BooleanVar(value=True)
        self._header_chk = tk.Checkbutton(
            opt_row,
            text=t("sheet.has_header"),
            variable=self._has_header_var,
            command=self._handle_header_toggle,
            bg=Theme.BG_PANEL,
            fg=Theme.TEXT_PRIMARY,
            selectcolor=Theme.BG_INPUT,
            activebackground=Theme.BG_PANEL,
            activeforeground=Theme.TEXT_PRIMARY,
            font=ui_font(8),
        )
        self._header_chk.pack(side="right")

        # Colunas disponíveis
        self._cols_var = tk.StringVar(value=t("sheet.columns_none"))
        tk.Label(
            self,
            textvariable=self._cols_var,
            bg=Theme.BG_PANEL,
            fg=Theme.TEXT_SECONDARY,
            font=ui_font(8),
            anchor="w",
            wraplength=330,
            justify="left",
        ).pack(fill="x", pady=(0, 6))

        # Prévia compacta (4 linhas)
        preview_box = tk.Frame(self, bg=Theme.BG_INPUT, highlightthickness=1, highlightbackground=Theme.BORDER_SUBTLE)
        preview_box.pack(fill="x", pady=(0, 8))

        self._tree = ttk.Treeview(preview_box, show="headings", height=4, style="Dark.Treeview")
        self._tree.pack(fill="x", expand=True)

        # Intervalo parcial de linhas (1-based)
        range_row = tk.Frame(self, bg=Theme.BG_PANEL)
        range_row.pack(fill="x", pady=(2, 6))
        self._range_lbl = tk.Label(range_row, text=t("sheet.range_label"), bg=Theme.BG_PANEL, fg=Theme.TEXT_SECONDARY, font=ui_font(8, "bold"))
        self._range_lbl.pack(side="left")

        self._start_var = tk.StringVar(value="")
        self._end_var = tk.StringVar(value="")
        self._start_entry = style_entry(tk.Entry(range_row, textvariable=self._start_var, width=6, font=mono_font(9)))
        self._start_entry.pack(side="left", padx=(6, 4), ipady=2)
        self._to_lbl = tk.Label(range_row, text=t("sheet.range_to"), bg=Theme.BG_PANEL, fg=Theme.TEXT_SECONDARY, font=ui_font(8))
        self._to_lbl.pack(side="left")
        self._end_entry = style_entry(tk.Entry(range_row, textvariable=self._end_var, width=6, font=mono_font(9)))
        self._end_entry.pack(side="left", padx=(4, 0), ipady=2)

        self._start_var.trace_add("write", lambda *_: self._handle_range_edit())
        self._end_var.trace_add("write", lambda *_: self._handle_range_edit())

        # Filtros condicionais
        flt_hdr = tk.Frame(self, bg=Theme.BG_PANEL)
        flt_hdr.pack(fill="x", pady=(2, 4))
        self._filters_lbl = tk.Label(flt_hdr, text=t("sheet.filters_label"), bg=Theme.BG_PANEL, fg=Theme.TEXT_SECONDARY, font=ui_font(8, "bold"))
        self._filters_lbl.pack(side="left")
        self._btn_add_filter = RoundedButton(
            flt_hdr, text=t("sheet.add_filter_btn"), icon="filter", command=self._add_filter,
            bg_color=Theme.BG_BUTTON, hover_color=Theme.BG_BUTTON_HOVER,
            height=24, width=90, font_size=8, parent_bg=Theme.BG_PANEL,
        )
        self._btn_add_filter.pack(side="right")

        self._filters_box = tk.Frame(self, bg=Theme.BG_PANEL)
        self._filters_box.pack(fill="x", pady=(0, 6))

        # Resumo de seleção em tempo real
        self._selection_var = tk.StringVar(value="")
        self._selection_lbl = tk.Label(
            self,
            textvariable=self._selection_var,
            bg=Theme.BG_PANEL,
            fg=Theme.ACCENT_TEXT,
            font=ui_font(8, "bold"),
            anchor="w",
            wraplength=335,
            justify="left",
        )
        self._selection_lbl.pack(fill="x")

        self.set_spreadsheet(None, None)

    def apply_language(self) -> None:
        """Atualiza todos os textos do painel para o idioma ativo sem perder estado."""
        self._title_lbl.configure(text=t("sheet.title"))
        self._btn_load.set_text(t("sheet.load_btn"))
        self._btn_reload.set_tooltip(t("sheet.reload_tip"))
        self._btn_unlink.set_tooltip(t("sheet.unlink_tip"))
        self._tab_lbl.configure(text=t("sheet.tab_label"))
        self._header_chk.configure(text=t("sheet.has_header"))
        self._range_lbl.configure(text=t("sheet.range_label"))
        self._to_lbl.configure(text=t("sheet.range_to"))
        self._filters_lbl.configure(text=t("sheet.filters_label"))
        self._btn_add_filter.set_text(t("sheet.add_filter_btn"))

        if self._matrix is None or self._config is None:
            self._file_var.set(t("sheet.none_loaded"))
            self._cols_var.set(t("sheet.columns_none"))
        else:
            name = Path(self._matrix.file_path).name
            self._file_var.set(t("sheet.file_info", name=name, rows=self._matrix.total_rows))
            cols_preview = ", ".join(self._matrix.headers)
            if len(cols_preview) > 78:
                cols_preview = cols_preview[:75] + "..."
            self._cols_var.set(t("sheet.columns_list", count=self._matrix.total_columns, cols=cols_preview))

        self._render_filters()
        self.update_selection_summary()

    def set_locked(self, locked: bool) -> None:
        self._locked = locked
        has_data = self._matrix is not None
        self._btn_load.set_enabled(not locked)
        self._btn_reload.set_enabled(not locked and has_data)
        self._btn_unlink.set_enabled(not locked and has_data)
        self._btn_add_filter.set_enabled(not locked and has_data)
        self._header_chk.configure(state="normal" if (not locked and has_data) else "disabled")
        self._start_entry.configure(state="normal" if (not locked and has_data) else "disabled")
        self._end_entry.configure(state="normal" if (not locked and has_data) else "disabled")
        if has_data and self._matrix and self._matrix.file_type == "xlsx" and not locked:
            self._sheet_combo.configure(state="readonly")
        else:
            self._sheet_combo.configure(state="disabled")
        self._render_filters()

    def set_spreadsheet(self, matrix: SpreadsheetMatrix | None, config: SpreadsheetConfig | None) -> None:
        self._matrix = matrix
        self._config = config
        self._suppress_callbacks = True
        try:
            if matrix is None or config is None:
                self._file_var.set(t("sheet.none_loaded"))
                self._sheet_var.set("")
                self._sheet_combo.configure(values=[], state="disabled")
                self._has_header_var.set(True)
                self._cols_var.set(t("sheet.columns_none"))
                self._start_var.set("")
                self._end_var.set("")
                self._clear_preview()
            else:
                name = Path(matrix.file_path).name
                self._file_var.set(t("sheet.file_info", name=name, rows=matrix.total_rows))
                self._has_header_var.set(config.has_header)
                if matrix.file_type == "xlsx":
                    self._sheet_combo.configure(values=matrix.sheet_names, state="readonly")
                    self._sheet_var.set(matrix.sheet_name or matrix.sheet_names[0])
                else:
                    self._sheet_combo.configure(values=[], state="disabled")
                    self._sheet_var.set("CSV")

                cols_preview = ", ".join(matrix.headers)
                if len(cols_preview) > 78:
                    cols_preview = cols_preview[:75] + "..."
                self._cols_var.set(t("sheet.columns_list", count=matrix.total_columns, cols=cols_preview))
                self._start_var.set("" if config.row_start is None else str(config.row_start))
                self._end_var.set("" if config.row_end is None else str(config.row_end))
                self._populate_preview(matrix)
        finally:
            self._suppress_callbacks = False

        self._render_filters()
        self.update_selection_summary()
        self.set_locked(self._locked)

    def _clear_preview(self) -> None:
        self._tree.delete(*self._tree.get_children())
        self._tree.configure(columns=())

    def _populate_preview(self, matrix: SpreadsheetMatrix, selected_rows: list | None = None) -> None:
        self._tree.delete(*self._tree.get_children())
        display_headers = matrix.headers[:3]
        tree_cols = ["#"] + display_headers
        self._tree.configure(columns=tree_cols)

        self._tree.heading("#", text="#", anchor="w")
        self._tree.column("#", width=36, minwidth=32, anchor="w", stretch=False)

        col_w = max(70, 285 // max(1, len(display_headers)))
        for col in display_headers:
            self._tree.heading(col, text=col, anchor="w")
            self._tree.column(col, width=col_w, minwidth=55, anchor="w", stretch=True)

        if selected_rows is not None:
            for item in selected_rows[:4]:
                vals = [item.row_number] + [item.values.get(h, "") for h in display_headers]
                self._tree.insert("", "end", values=vals)
        else:
            for idx, row in enumerate(matrix.preview_rows(4), start=1):
                self._tree.insert("", "end", values=[idx] + row[: len(display_headers)])

    def _render_filters(self) -> None:
        for child in self._filters_box.winfo_children():
            child.destroy()

        if self._config is None or not self._config.filters:
            tk.Label(
                self._filters_box,
                text=t("sheet.no_filters"),
                bg=Theme.BG_PANEL,
                fg=Theme.TEXT_MUTED,
                font=ui_font(8),
                anchor="w",
            ).pack(fill="x")
            return

        for idx, rule in enumerate(self._config.filters):
            chip = tk.Frame(
                self._filters_box,
                bg=Theme.BG_CARD,
                highlightthickness=1,
                highlightbackground=Theme.BORDER_SUBTLE,
                padx=6,
                pady=3,
            )
            chip.pack(fill="x", pady=2)
            tk.Label(
                chip,
                text=rule.summary(),
                bg=Theme.BG_CARD,
                fg=Theme.TEXT_PRIMARY,
                font=ui_font(8),
                anchor="w",
            ).pack(side="left", fill="x", expand=True)

            rem = IconActionButton(
                chip, "delete", lambda i=idx: self._remove_filter(i),
                color=Theme.TEXT_SECONDARY, hover_color=Theme.ACCENT_DANGER,
                hover_bg=Theme.ACCENT_DANGER_BG, parent_bg=Theme.BG_CARD, size=20,
                tooltip=t("sheet.remove_filter_tip"),
            )
            rem.set_enabled(not self._locked)
            rem.pack(side="right")

    def _handle_sheet_change(self, _event: tk.Event) -> None:
        if self._suppress_callbacks or self._matrix is None:
            return
        self._on_sheet_options_changed(self._sheet_var.get(), self._has_header_var.get())

    def _handle_header_toggle(self) -> None:
        if self._suppress_callbacks or self._matrix is None:
            return
        sheet = self._sheet_var.get() if self._matrix.file_type == "xlsx" else None
        self._on_sheet_options_changed(sheet, self._has_header_var.get())

    def _handle_range_edit(self) -> None:
        if self._suppress_callbacks or self._config is None:
            return
        s_raw = self._start_var.get().strip()
        e_raw = self._end_var.get().strip()

        try:
            self._config.row_start = int(s_raw) if s_raw else None
            self._config.row_end = int(e_raw) if e_raw else None
        except ValueError:
            self._selection_lbl.configure(fg=Theme.ACCENT_DANGER)
            self._selection_var.set(t("sheet.range_invalid"))
            return

        self.update_selection_summary()
        self._on_selection_changed()

    def _add_filter(self) -> None:
        if self._locked or self._matrix is None or self._config is None:
            return
        dlg = FilterRuleDialog(self, self._matrix.headers)
        self.wait_window(dlg)
        if dlg.result is not None:
            self._config.filters.append(dlg.result)
            self._render_filters()
            self.update_selection_summary()
            self._on_selection_changed()

    def _remove_filter(self, idx: int) -> None:
        if self._locked or self._config is None:
            return
        if 0 <= idx < len(self._config.filters):
            self._config.filters.pop(idx)
            self._render_filters()
            self.update_selection_summary()
            self._on_selection_changed()

    def get_selected_row_count(self) -> int | None:
        """Retorna a quantidade de linhas selecionadas ou None se inválido/sem planilha."""
        if self._matrix is None or self._config is None:
            return None
        try:
            return len(resolve_rows(self._matrix, self._config))
        except SpreadsheetError:
            return None

    def update_selection_summary(self) -> None:
        if self._matrix is None or self._config is None:
            self._selection_lbl.configure(fg=Theme.TEXT_MUTED)
            self._selection_var.set(t("sheet.empty_hint"))
            return

        try:
            selected = resolve_rows(self._matrix, self._config)
        except SpreadsheetError as exc:
            self._selection_lbl.configure(fg=Theme.ACCENT_DANGER)
            self._selection_var.set(str(exc))
            self._populate_preview(self._matrix, selected_rows=[])
            return

        self._populate_preview(self._matrix, selected_rows=selected)
        count = len(selected)
        total = self._matrix.total_rows
        details: list[str] = []
        if self._config.row_start is not None or self._config.row_end is not None:
            s = self._config.row_start or 1
            e = self._config.row_end or total
            details.append(t("sheet.detail_range", start=s, end=e))
        if self._config.filters:
            n = len(self._config.filters)
            details.append(t("sheet.detail_filter_one") if n == 1 else t("sheet.detail_filter_many", count=n))

        suffix = f" ({' + '.join(details)})" if details else ""
        if count == 0:
            self._selection_lbl.configure(fg=Theme.ACCENT_DANGER)
            self._selection_var.set(t("sheet.selected_zero", total=total, suffix=suffix))
        else:
            self._selection_lbl.configure(fg=Theme.ACCENT_TEXT)
            self._selection_var.set(t("sheet.selected_count", count=count, total=total, suffix=suffix))
