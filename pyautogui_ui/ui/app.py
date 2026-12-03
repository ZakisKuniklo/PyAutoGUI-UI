"""Janela principal em 3 painéis (Tema Escuro), gerenciamento de projeto e clipboard thread-safe."""

from __future__ import annotations

import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox
from typing import Any, Callable

from ..models.blocks import ActionBlock, clone_block
from ..models.project import AutomationProject, ExecutionConfig, SpreadsheetConfig
from ..services.executor import (
    AutomationBackend,
    AutomationExecutor,
    DryRunBackend,
    ExecutionEvent,
    PyAutoGUIBackend,
    validate_before_execution,
)
from ..services.exporter import write_python_script
from ..services.spreadsheet import (
    SpreadsheetError,
    SpreadsheetMatrix,
    find_missing_placeholders,
    load_spreadsheet,
)
from ..services.storage import StorageError, load_project, resolve_spreadsheet_path, save_project
from .block_dialogs import open_block_dialog
from .execution_panel import ExecutionPanel
from .spreadsheet_panel import SpreadsheetPanel
from .theme import Theme, configure_ttk_styles, mono_font, ui_font
from .widgets import BlockCard, RoundedButton, ScrollableFrame


class PyAutoGUIApp:
    """Controlador principal da aplicação desktop PyAutoGUI-UI."""

    def __init__(
        self,
        root: tk.Tk,
        dry_run: bool = False,
        backend: AutomationBackend | None = None,
    ) -> None:
        self.root = root
        self.dry_run = dry_run
        self._poll_after_id: str | None = None
        self._event_queue: queue.Queue[ExecutionEvent] = queue.Queue()
        self._ui_task_queue: queue.Queue[Callable[[], None]] = queue.Queue()

        # Estado do projeto
        self.project = AutomationProject()
        self.project_path: Path | None = None
        self.matrix: SpreadsheetMatrix | None = None
        self.dirty: bool = False
        self.selected_index: int | None = None
        self._running_block_index: int | None = None
        self._minimized_for_run: bool = False
        self._block_cards: list[BlockCard] = []

        # Backend e executor
        if backend is not None:
            self.backend: AutomationBackend = backend
        elif dry_run:
            self.backend = DryRunBackend()
        else:
            self.backend = PyAutoGUIBackend(
                clipboard_copy=self._clipboard_copy_threadsafe,
                clipboard_restore=self._clipboard_restore_threadsafe,
            )

        self.executor = AutomationExecutor(
            backend=self.backend,
            on_event=self._enqueue_execution_event,
        )

        # Configuração da janela
        configure_ttk_styles(self.root)
        self.root.configure(bg=Theme.BG_ROOT)
        self.root.geometry(f"{Theme.WINDOW_WIDTH}x{Theme.WINDOW_HEIGHT}")
        self.root.minsize(Theme.WINDOW_MIN_WIDTH, Theme.WINDOW_MIN_HEIGHT)

        self._build_layout()
        self._bind_shortcuts()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close_request)

        self._refresh_all()
        self._schedule_queue_poll()

    # =========================================================================
    # Construção do Layout (Barra superior + 3 Painéis + Rodapé)
    # =========================================================================
    def _build_layout(self) -> None:
        self.root.grid_rowconfigure(1, weight=1)
        self.root.grid_columnconfigure(0, weight=1)

        # 1) Barra superior
        topbar = tk.Frame(
            self.root,
            bg=Theme.BG_PANEL,
            highlightthickness=1,
            highlightbackground=Theme.BORDER_SUBTLE,
            padx=12,
            pady=8,
        )
        topbar.grid(row=0, column=0, sticky="ew")

        brand = tk.Frame(topbar, bg=Theme.BG_PANEL)
        brand.pack(side="left", padx=(0, 14))
        tk.Label(
            brand,
            text="PyAutoGUI-UI",
            bg=Theme.BG_PANEL,
            fg=Theme.TEXT_PRIMARY,
            font=ui_font(12, "bold"),
        ).pack(side="left")

        if self.dry_run:
            tk.Label(
                brand,
                text="DRY-RUN",
                bg=Theme.ACCENT_WAIT_BG,
                fg=Theme.ACCENT_WAIT,
                font=mono_font(8, "bold"),
                padx=6,
                pady=2,
            ).pack(side="left", padx=(8, 0))

        self._topbar_buttons: list[RoundedButton] = []
        top_actions = [
            ("Novo", "new_file", self.new_project, "Novo projeto (Ctrl+N)"),
            ("Abrir .json", "open_file", self.open_project_dialog, "Abrir projeto .json (Ctrl+O)"),
            ("Salvar", "save", self.save_current_project, "Salvar projeto (Ctrl+S)"),
            ("Salvar Como", "save", self.save_project_as_dialog, "Salvar como... (Ctrl+Shift+S)"),
            ("Exportar .py", "export", self.export_python_dialog, "Exportar script Python standalone (.py)"),
        ]
        for label, icon, cmd, tip in top_actions:
            btn = RoundedButton(
                topbar,
                text=label,
                icon=icon,
                command=cmd,
                bg_color=Theme.BG_BUTTON,
                hover_color=Theme.BG_BUTTON_HOVER,
                height=30,
                font_size=9,
                parent_bg=Theme.BG_PANEL,
                tooltip=tip,
            )
            btn.pack(side="left", padx=3)
            self._topbar_buttons.append(btn)

        self._project_file_var = tk.StringVar(value="Sem título.json")
        tk.Label(
            topbar,
            textvariable=self._project_file_var,
            bg=Theme.BG_PANEL,
            fg=Theme.TEXT_SECONDARY,
            font=mono_font(9),
            anchor="e",
        ).pack(side="right", padx=(10, 4))

        # 2) Área principal em 3 painéis simultâneos
        main = tk.Frame(self.root, bg=Theme.BG_ROOT, padx=10, pady=10)
        main.grid(row=1, column=0, sticky="nsew")
        main.grid_rowconfigure(0, weight=1)
        main.grid_columnconfigure(0, weight=0, minsize=Theme.PALETTE_WIDTH)
        main.grid_columnconfigure(1, weight=1)
        main.grid_columnconfigure(2, weight=0, minsize=Theme.RIGHT_PANEL_WIDTH)

        # Painel Esquerdo — Paleta de Blocos
        self._build_palette_panel(main)

        # Painel Central — Sequência de Blocos
        self._build_sequence_panel(main)

        # Painel Direito — Planilha + Execução
        right_col = tk.Frame(main, bg=Theme.BG_ROOT, width=Theme.RIGHT_PANEL_WIDTH)
        right_col.grid(row=0, column=2, sticky="nsew", padx=(10, 0))
        right_col.grid_rowconfigure(0, weight=1)
        right_col.grid_rowconfigure(1, weight=0)
        right_col.grid_columnconfigure(0, weight=1)

        self.spreadsheet_panel = SpreadsheetPanel(
            right_col,
            on_load_file=self.open_spreadsheet_dialog,
            on_reload_file=self.reload_spreadsheet,
            on_unlink_file=self.unlink_spreadsheet,
            on_sheet_options_changed=self._on_sheet_options_changed,
            on_selection_changed=self._on_spreadsheet_selection_changed,
        )
        self.spreadsheet_panel.grid(row=0, column=0, sticky="nsew", pady=(0, 10))

        self.execution_panel = ExecutionPanel(
            right_col,
            on_config_changed=self._on_execution_config_changed,
            on_run=self.start_execution,
            on_stop=self.stop_execution,
        )
        self.execution_panel.grid(row=1, column=0, sticky="ew")

        # 3) Rodapé (Status + Failsafe + Progresso)
        footer = tk.Frame(
            self.root,
            bg=Theme.BG_PANEL,
            highlightthickness=1,
            highlightbackground=Theme.BORDER_SUBTLE,
            padx=12,
            pady=6,
        )
        footer.grid(row=2, column=0, sticky="ew")
        footer.grid_columnconfigure(0, weight=1)

        self._status_var = tk.StringVar(value="Status: Pronto")
        self._status_lbl = tk.Label(
            footer,
            textvariable=self._status_var,
            bg=Theme.BG_PANEL,
            fg=Theme.TEXT_PRIMARY,
            font=ui_font(9),
            anchor="w",
        )
        self._status_lbl.grid(row=0, column=0, sticky="ew")

        tk.Label(
            footer,
            text="Failsafe PyAutoGUI: Ativo (mova o mouse ao canto da tela)",
            bg=Theme.BG_PANEL,
            fg=Theme.TEXT_SECONDARY,
            font=ui_font(8),
        ).grid(row=0, column=1, padx=16)

        self._progress_var = tk.StringVar(value="Progresso: 0 / 0")
        tk.Label(
            footer,
            textvariable=self._progress_var,
            bg=Theme.BG_PANEL,
            fg=Theme.BORDER_RUNNING,
            font=mono_font(9, "bold"),
            anchor="e",
        ).grid(row=0, column=2, sticky="e")

    def _build_palette_panel(self, parent: tk.Misc) -> None:
        panel = tk.Frame(
            parent,
            bg=Theme.BG_PANEL,
            highlightthickness=1,
            highlightbackground=Theme.BORDER_SUBTLE,
            padx=10,
            pady=10,
            width=Theme.PALETTE_WIDTH,
        )
        panel.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        panel.grid_propagate(False)

        tk.Label(
            panel,
            text="PALETA DE BLOCOS",
            bg=Theme.BG_PANEL,
            fg=Theme.TEXT_SECONDARY,
            font=ui_font(9, "bold"),
            anchor="w",
        ).pack(fill="x", pady=(0, 10))

        self._palette_buttons: list[RoundedButton] = []
        groups = [
            (
                "Mouse",
                Theme.ACCENT_MOUSE,
                [
                    ("Clique do Mouse", "click", "click"),
                    ("Mover Mouse", "move", "move"),
                    ("Arrastar e Soltar", "drag", "drag"),
                    ("Rolagem (Scroll)", "scroll", "scroll"),
                ],
            ),
            (
                "Teclado",
                Theme.ACCENT_TEXT,
                [
                    ("Digitar Texto", "type_text", "type_text"),
                    ("Tecla / Atalho", "hotkey", "hotkey"),
                ],
            ),
            (
                "Controle",
                Theme.ACCENT_WAIT,
                [
                    ("Esperar (Delay)", "wait", "wait"),
                ],
            ),
        ]

        for group_title, _group_color, items in groups:
            tk.Label(
                panel,
                text=group_title.upper(),
                bg=Theme.BG_PANEL,
                fg=Theme.TEXT_MUTED,
                font=ui_font(8, "bold"),
                anchor="w",
            ).pack(fill="x", pady=(8, 4))

            for label, icon_name, btype in items:
                color_map = {
                    "click": Theme.ACCENT_MOUSE,
                    "move": Theme.ACCENT_MOUSE,
                    "drag": Theme.ACCENT_MOUSE,
                    "scroll": Theme.ACCENT_MOUSE,
                    "type_text": Theme.ACCENT_TEXT,
                    "hotkey": Theme.ACCENT_KEY,
                    "wait": Theme.ACCENT_WAIT,
                }
                btn = RoundedButton(
                    panel,
                    text=label,
                    icon=icon_name,
                    icon_color=color_map[btype],
                    command=lambda bt=btype: self.open_add_block_dialog(bt),
                    bg_color=Theme.BG_CARD,
                    hover_color=Theme.BG_CARD_HOVER,
                    border_color=Theme.BORDER_SUBTLE,
                    width=192,
                    height=34,
                    font_size=9,
                    align="left",
                    parent_bg=Theme.BG_PANEL,
                )
                btn.pack(fill="x", pady=3)
                self._palette_buttons.append(btn)

        # Dica de atalhos na base da paleta
        tk.Label(
            panel,
            text="Dica: clique em um bloco acima para configurar e adicionar à sequência.",
            bg=Theme.BG_PANEL,
            fg=Theme.TEXT_MUTED,
            font=ui_font(8),
            wraplength=190,
            justify="left",
            anchor="w",
        ).pack(side="bottom", fill="x", pady=(10, 0))

    def _build_sequence_panel(self, parent: tk.Misc) -> None:
        panel = tk.Frame(
            parent,
            bg=Theme.BG_PANEL,
            highlightthickness=1,
            highlightbackground=Theme.BORDER_SUBTLE,
            padx=12,
            pady=10,
        )
        panel.grid(row=0, column=1, sticky="nsew")
        panel.grid_rowconfigure(1, weight=1)
        panel.grid_columnconfigure(0, weight=1)

        hdr = tk.Frame(panel, bg=Theme.BG_PANEL)
        hdr.grid(row=0, column=0, sticky="ew", pady=(0, 8))

        self._seq_title_var = tk.StringVar(value="SEQUÊNCIA DE BLOCOS (0 blocos)")
        tk.Label(
            hdr,
            textvariable=self._seq_title_var,
            bg=Theme.BG_PANEL,
            fg=Theme.TEXT_SECONDARY,
            font=ui_font(9, "bold"),
            anchor="w",
        ).pack(side="left")

        tk.Label(
            hdr,
            text="Duplo clique: editar  •  Ctrl+D: duplicar  •  Del: excluir",
            bg=Theme.BG_PANEL,
            fg=Theme.TEXT_MUTED,
            font=ui_font(8),
            anchor="e",
        ).pack(side="right")

        self._seq_scroll = ScrollableFrame(panel, bg=Theme.BG_PANEL)
        self._seq_scroll.grid(row=1, column=0, sticky="nsew")

    def _bind_shortcuts(self) -> None:
        self.root.bind("<Control-n>", lambda _e: self._if_idle(self.new_project))
        self.root.bind("<Control-N>", lambda _e: self._if_idle(self.new_project))
        self.root.bind("<Control-o>", lambda _e: self._if_idle(self.open_project_dialog))
        self.root.bind("<Control-O>", lambda _e: self._if_idle(self.open_project_dialog))
        self.root.bind("<Control-s>", lambda _e: self._if_idle(self.save_current_project))
        self.root.bind("<Control-S>", lambda _e: self._if_idle(self.save_project_as_dialog))
        self.root.bind("<Control-Shift-S>", lambda _e: self._if_idle(self.save_project_as_dialog))
        self.root.bind("<Control-d>", self._on_shortcut_duplicate)
        self.root.bind("<Control-D>", self._on_shortcut_duplicate)
        self.root.bind("<Delete>", self._on_shortcut_delete)
        self.root.bind("<Escape>", self._on_shortcut_escape)

    def _is_text_input_focused(self) -> bool:
        focused = self.root.focus_get()
        if focused is None:
            return False
        return focused.winfo_class() in ("Entry", "Text", "Spinbox", "TEntry", "TCombobox")

    def _if_idle(self, fn: Callable[[], Any]) -> None:
        if not self.executor.is_running:
            fn()

    def _on_shortcut_duplicate(self, _event: tk.Event) -> None:
        if not self.executor.is_running and not self._is_text_input_focused() and self.selected_index is not None:
            self.duplicate_block(self.selected_index)

    def _on_shortcut_delete(self, _event: tk.Event) -> None:
        if not self.executor.is_running and not self._is_text_input_focused() and self.selected_index is not None:
            self.delete_block(self.selected_index)

    def _on_shortcut_escape(self, _event: tk.Event) -> None:
        if self.executor.is_running:
            self.stop_execution()

    # =========================================================================
    # Clipboard Thread-Safe via Thread Principal do Tkinter (Windows e Linux X11)
    # =========================================================================
    def _run_on_main_thread(self, fn: Callable[[], Any], timeout: float = 3.0) -> Any:
        result_box: dict[str, Any] = {}
        done = threading.Event()

        def _task() -> None:
            try:
                result_box["value"] = fn()
            except Exception as exc:
                result_box["error"] = exc
            finally:
                done.set()

        self._ui_task_queue.put(_task)
        if not done.wait(timeout=timeout):
            raise TimeoutError("Tempo esgotado aguardando a thread principal do Tkinter.")
        if "error" in result_box:
            raise result_box["error"]
        return result_box.get("value")

    def _clipboard_copy_threadsafe(self, text: str) -> str | None:
        def _do_copy() -> str | None:
            previous: str | None = None
            try:
                previous = self.root.clipboard_get()
            except tk.TclError:
                previous = None
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
            self.root.update_idletasks()
            return previous

        return self._run_on_main_thread(_do_copy)

    def _clipboard_restore_threadsafe(self, previous: str | None) -> None:
        if previous is None:
            return

        def _do_restore() -> None:
            self.root.clipboard_clear()
            self.root.clipboard_append(previous)
            self.root.update_idletasks()

        self._run_on_main_thread(_do_restore)

    # =========================================================================
    # CRUD e Organização da Sequência de Blocos (UC-02 a UC-07)
    # =========================================================================
    def open_add_block_dialog(self, block_type: str) -> None:
        if self.executor.is_running:
            return
        headers = self.matrix.headers if self.matrix is not None else []
        block = open_block_dialog(
            self.root,
            block_type=block_type,
            get_pos_fn=self.backend.get_mouse_position,
            available_headers=headers,
        )
        if block is not None:
            self.add_block(block)

    def open_edit_block_dialog(self, index: int) -> None:
        if self.executor.is_running or not (0 <= index < len(self.project.blocks)):
            return
        current = self.project.blocks[index]
        headers = self.matrix.headers if self.matrix is not None else []
        updated = open_block_dialog(
            self.root,
            block_type=current.type,
            get_pos_fn=self.backend.get_mouse_position,
            available_headers=headers,
            initial=current,
        )
        if updated is not None:
            self.update_block(index, updated)

    def add_block(self, block: ActionBlock) -> None:
        self.project.blocks.append(block)
        self.selected_index = len(self.project.blocks) - 1
        self._mark_dirty()
        self._render_block_list()
        self._update_summaries()
        self._set_status(f"Bloco adicionado: {block.summary()}")

    def update_block(self, index: int, block: ActionBlock) -> None:
        if 0 <= index < len(self.project.blocks):
            self.project.blocks[index] = block
            self.selected_index = index
            self._mark_dirty()
            self._render_block_list()
            self._update_summaries()
            self._set_status(f"Bloco #{index + 1} atualizado.")

    def select_block(self, index: int) -> None:
        if not (0 <= index < len(self.project.blocks)):
            return
        self.selected_index = index
        for idx, card in enumerate(self._block_cards):
            card.set_state(selected=(idx == self.selected_index), running=(idx == self._running_block_index))

    def move_block_up(self, index: int) -> None:
        if self.executor.is_running or index <= 0 or index >= len(self.project.blocks):
            return
        self.project.blocks[index - 1], self.project.blocks[index] = (
            self.project.blocks[index],
            self.project.blocks[index - 1],
        )
        self.selected_index = index - 1
        self._mark_dirty()
        self._render_block_list()

    def move_block_down(self, index: int) -> None:
        if self.executor.is_running or index < 0 or index >= len(self.project.blocks) - 1:
            return
        self.project.blocks[index + 1], self.project.blocks[index] = (
            self.project.blocks[index],
            self.project.blocks[index + 1],
        )
        self.selected_index = index + 1
        self._mark_dirty()
        self._render_block_list()

    def duplicate_block(self, index: int) -> None:
        if self.executor.is_running or not (0 <= index < len(self.project.blocks)):
            return
        dup = clone_block(self.project.blocks[index])
        self.project.blocks.insert(index + 1, dup)
        self.selected_index = index + 1
        self._mark_dirty()
        self._render_block_list()
        self._update_summaries()
        self._set_status(f"Bloco #{index + 1} duplicado.")

    def delete_block(self, index: int) -> None:
        if self.executor.is_running or not (0 <= index < len(self.project.blocks)):
            return
        removed = self.project.blocks.pop(index)
        if not self.project.blocks:
            self.selected_index = None
        else:
            self.selected_index = min(index, len(self.project.blocks) - 1)
        self._mark_dirty()
        self._render_block_list()
        self._update_summaries()
        self._set_status(f"Bloco removido: {removed.summary()}")

    def _render_block_list(self) -> None:
        inner = self._seq_scroll.inner
        for child in inner.winfo_children():
            child.destroy()
        self._block_cards.clear()

        total = len(self.project.blocks)
        count_lbl = "1 bloco" if total == 1 else f"{total} blocos"
        self._seq_title_var.set(f"SEQUÊNCIA DE BLOCOS ({count_lbl})")

        if total == 0:
            empty = tk.Frame(
                inner,
                bg=Theme.BG_CARD,
                highlightthickness=1,
                highlightbackground=Theme.BORDER_SUBTLE,
                padx=24,
                pady=34,
            )
            empty.pack(fill="x", padx=4, pady=12)
            tk.Label(
                empty,
                text="Nenhum bloco adicionado ainda",
                bg=Theme.BG_CARD,
                fg=Theme.TEXT_PRIMARY,
                font=ui_font(11, "bold"),
            ).pack()
            tk.Label(
                empty,
                text=(
                    "Escolha uma ação na Paleta de Blocos à esquerda (Clique, Mover, Arrastar,\n"
                    "Rolagem, Digitar Texto, Tecla/Atalho ou Esperar) para montar sua automação."
                ),
                bg=Theme.BG_CARD,
                fg=Theme.TEXT_SECONDARY,
                font=ui_font(9),
                justify="center",
            ).pack(pady=(6, 0))
            return

        locked = self.executor.is_running
        for idx, block in enumerate(self.project.blocks):
            card = BlockCard(
                inner,
                index=idx,
                total=total,
                block=block,
                selected=(idx == self.selected_index),
                running=(idx == self._running_block_index),
                locked=locked,
                on_select=self.select_block,
                on_edit=self.open_edit_block_dialog,
                on_move_up=self.move_block_up,
                on_move_down=self.move_block_down,
                on_duplicate=self.duplicate_block,
                on_delete=self.delete_block,
            )
            card.pack(fill="x", padx=2, pady=4)
            self._seq_scroll.bind_child_scroll(card)
            self._block_cards.append(card)

    # =========================================================================
    # Planilha (.xlsx / .csv) e Filtros (UC-08, UC-09)
    # =========================================================================
    def open_spreadsheet_dialog(self) -> None:
        if self.executor.is_running:
            return
        file_path = filedialog.askopenfilename(
            parent=self.root,
            title="Selecionar Planilha Excel ou CSV",
            filetypes=[
                ("Planilhas suportadas", "*.xlsx *.csv"),
                ("Excel (*.xlsx)", "*.xlsx"),
                ("CSV (*.csv)", "*.csv"),
                ("Todos os arquivos", "*.*"),
            ],
        )
        if not file_path:
            return
        self.load_spreadsheet_path(file_path, auto_select_mode=True)

    def load_spreadsheet_path(
        self,
        file_path: str | Path,
        sheet_name: str | None = None,
        has_header: bool = True,
        existing_config: SpreadsheetConfig | None = None,
        auto_select_mode: bool = False,
        show_errors: bool = True,
    ) -> bool:
        try:
            matrix = load_spreadsheet(file_path, sheet_name=sheet_name, has_header=has_header)
        except SpreadsheetError as exc:
            if show_errors:
                messagebox.showerror("Erro ao carregar planilha", str(exc), parent=self.root)
            return False

        self.matrix = matrix
        if existing_config is not None:
            cfg = existing_config
            cfg.file_path = matrix.file_path
            cfg.sheet_name = matrix.sheet_name
            cfg.has_header = matrix.has_header
        else:
            cfg = SpreadsheetConfig(
                file_path=matrix.file_path,
                sheet_name=matrix.sheet_name,
                has_header=matrix.has_header,
            )
        self.project.spreadsheet = cfg

        if auto_select_mode and self.project.execution.mode == "single":
            self.project.execution.mode = "spreadsheet"
            self.execution_panel.load_config(self.project.execution)

        self.spreadsheet_panel.set_spreadsheet(self.matrix, self.project.spreadsheet)
        self._mark_dirty()
        self._update_summaries()
        self._warn_if_missing_columns()
        self._set_status(
            f"Planilha carregada: {Path(matrix.file_path).name} ({matrix.total_rows} linhas, {matrix.total_columns} colunas)"
        )
        return True

    def reload_spreadsheet(self) -> None:
        if self.executor.is_running or self.project.spreadsheet is None:
            return
        cfg = self.project.spreadsheet
        self.load_spreadsheet_path(
            cfg.file_path,
            sheet_name=cfg.sheet_name,
            has_header=cfg.has_header,
            existing_config=cfg,
        )

    def unlink_spreadsheet(self) -> None:
        if self.executor.is_running or self.project.spreadsheet is None:
            return
        self.matrix = None
        self.project.spreadsheet = None
        if self.project.execution.mode == "spreadsheet":
            self.project.execution.mode = "single"
            self.execution_panel.load_config(self.project.execution)
        self.spreadsheet_panel.set_spreadsheet(None, None)
        self._mark_dirty()
        self._update_summaries()

        missing = find_missing_placeholders(self.project.blocks, [])
        if missing:
            self._set_status(
                "Planilha desvinculada. Atenção: há blocos de texto que ainda referenciam placeholders {Coluna}."
            )
        else:
            self._set_status("Planilha desvinculada do projeto.")

    def _on_sheet_options_changed(self, sheet_name: str | None, has_header: bool) -> None:
        if self.project.spreadsheet is None:
            return
        cfg = self.project.spreadsheet
        cfg.sheet_name = sheet_name
        cfg.has_header = has_header
        self.load_spreadsheet_path(
            cfg.file_path,
            sheet_name=sheet_name,
            has_header=has_header,
            existing_config=cfg,
        )

    def _on_spreadsheet_selection_changed(self) -> None:
        self._mark_dirty()
        self._update_summaries()

    def _warn_if_missing_columns(self) -> None:
        if self.matrix is None:
            return
        missing = find_missing_placeholders(self.project.blocks, self.matrix.headers)
        if missing:
            cols = ", ".join(sorted({c for _, c in missing}))
            self._set_status(f"Aviso: coluna(s) referenciada(s) nos blocos não existe(m) na aba atual: {cols}")

    def _on_execution_config_changed(self) -> None:
        cfg, err = self.execution_panel.read_config()
        if cfg is not None:
            self.project.execution = cfg
        elif err:
            self._set_status(f"Configuração: {err}")
        self._mark_dirty()
        self._update_summaries()

    # =========================================================================
    # Gestão de Projeto (.json) e Exportação (.py) (UC-01, UC-12, UC-13)
    # =========================================================================
    def _confirm_discard_if_dirty(self) -> bool:
        if not self.dirty:
            return True
        choice = messagebox.askyesnocancel(
            "Alterações não salvas",
            "Existem alterações não salvas no projeto atual. Deseja salvar antes de continuar?",
            parent=self.root,
        )
        if choice is None:
            return False
        if choice is True:
            return self.save_current_project()
        return True

    def new_project(self, confirm: bool = True) -> bool:
        if self.executor.is_running:
            return False
        if confirm and not self._confirm_discard_if_dirty():
            return False

        self.project = AutomationProject()
        self.project_path = None
        self.matrix = None
        self.dirty = False
        self.selected_index = None
        self._running_block_index = None
        self._refresh_all()
        self._set_status("Novo projeto iniciado.")
        return True

    def open_project_dialog(self) -> None:
        if self.executor.is_running:
            return
        if not self._confirm_discard_if_dirty():
            return
        path = filedialog.askopenfilename(
            parent=self.root,
            title="Abrir Projeto de Automação (.json)",
            filetypes=[("Projetos PyAutoGUI-UI (*.json)", "*.json"), ("Todos os arquivos", "*.*")],
        )
        if not path:
            return
        self.open_project_file(path)

    def open_project_file(self, file_path: str | Path, show_dialogs: bool = True) -> bool:
        try:
            loaded = load_project(file_path)
        except StorageError as exc:
            if show_dialogs:
                messagebox.showerror("Erro ao abrir projeto", str(exc), parent=self.root)
            return False

        self.project = loaded
        self.project_path = Path(file_path)
        self.matrix = None
        self.selected_index = 0 if self.project.blocks else None
        self._running_block_index = None

        # Tenta recarregar a planilha vinculada (UC-12 FA-01)
        missing_sheet_path: Path | None = None
        if self.project.spreadsheet is not None:
            resolved = resolve_spreadsheet_path(self.project_path, self.project.spreadsheet.file_path)
            try:
                self.matrix = load_spreadsheet(
                    resolved,
                    sheet_name=self.project.spreadsheet.sheet_name,
                    has_header=self.project.spreadsheet.has_header,
                )
                self.project.spreadsheet.file_path = self.matrix.file_path
            except SpreadsheetError:
                missing_sheet_path = resolved
                self.matrix = None

        self.dirty = False
        self._refresh_all()

        if missing_sheet_path is not None and show_dialogs:
            locate = messagebox.askyesno(
                "Planilha não encontrada",
                f"O arquivo de planilha referenciado no projeto não foi encontrado:\n{missing_sheet_path}\n\n"
                "Os blocos e filtros foram carregados normalmente.\nDeseja localizar o arquivo agora?",
                parent=self.root,
            )
            if locate:
                self.open_spreadsheet_dialog()
        else:
            self._set_status(f"Projeto carregado: {self.project_path.name}")
        return True

    def save_current_project(self) -> bool:
        if self.executor.is_running:
            return False
        if self.project_path is None:
            return self.save_project_as_dialog()
        return self._save_to_path(self.project_path)

    def save_project_as_dialog(self) -> bool:
        if self.executor.is_running:
            return False
        path = filedialog.asksaveasfilename(
            parent=self.root,
            title="Salvar Projeto de Automação (.json)",
            defaultextension=".json",
            filetypes=[("Projeto PyAutoGUI-UI (*.json)", "*.json")],
        )
        if not path:
            return False
        return self._save_to_path(Path(path))

    def _save_to_path(self, path: Path) -> bool:
        cfg, err = self.execution_panel.read_config()
        if cfg is not None:
            self.project.execution = cfg
        elif err:
            messagebox.showerror("Configuração inválida", err, parent=self.root)
            return False

        self.project.name = path.stem
        try:
            saved = save_project(self.project, path)
        except StorageError as exc:
            messagebox.showerror("Erro ao salvar projeto", str(exc), parent=self.root)
            return False

        self.project_path = saved
        self.dirty = False
        self._update_window_title()
        self._set_status(f"Projeto salvo em {saved.name}")
        return True

    def export_python_dialog(self) -> None:
        if self.executor.is_running:
            return
        if not self.project.blocks:
            messagebox.showwarning("Exportar .py", "Não há blocos na sequência para exportar.", parent=self.root)
            return

        cfg, err = self.execution_panel.read_config()
        if cfg is not None:
            self.project.execution = cfg
        elif err:
            messagebox.showerror("Configuração inválida", err, parent=self.root)
            return

        default_name = f"{self.project_path.stem}.py" if self.project_path else "automacao_pyautogui.py"
        path = filedialog.asksaveasfilename(
            parent=self.root,
            title="Exportar Script Python Standalone (.py)",
            initialfile=default_name,
            defaultextension=".py",
            filetypes=[("Script Python (*.py)", "*.py")],
        )
        if not path:
            return
        try:
            out = write_python_script(self.project, path)
        except Exception as exc:
            messagebox.showerror("Erro ao exportar .py", str(exc), parent=self.root)
            return
        self._set_status(f"Script Python exportado com sucesso: {out.name}")
        messagebox.showinfo("Exportação concluída", f"Script standalone salvo em:\n{out}", parent=self.root)

    # =========================================================================
    # Execução, Minimização, Destaque em Tempo Real e Restauração (UC-10, UC-11)
    # =========================================================================
    def start_execution(self, skip_countdown: bool = False, show_errors: bool = True) -> bool:
        if self.executor.is_running:
            return False

        cfg, err = self.execution_panel.read_config()
        if err or cfg is None:
            if show_errors:
                messagebox.showerror("Erro de validação", err or "Configuração inválida.", parent=self.root)
            return False
        self.project.execution = cfg

        errors, _rows = validate_before_execution(self.project, self.matrix)
        if errors:
            if show_errors:
                messagebox.showerror(
                    "Não foi possível executar",
                    "Corrija os pontos abaixo antes de executar:\n\n• " + "\n• ".join(errors),
                    parent=self.root,
                )
            return False

        self._set_running_ui_state(True)
        self._running_block_index = None

        # Minimiza imediatamente ANTES da contagem regressiva (PRD 3.3 / UC-10)
        if self.project.execution.minimize_on_run:
            self._minimized_for_run = True
            try:
                self.root.iconify()
            except tk.TclError:
                pass
        else:
            self._minimized_for_run = False

        start_errors = self.executor.start(
            self.project,
            matrix=self.matrix,
            skip_countdown=skip_countdown,
        )
        if start_errors:
            self._restore_window_if_needed()
            self._set_running_ui_state(False)
            if show_errors:
                messagebox.showerror("Erro ao iniciar", "\n".join(start_errors), parent=self.root)
            return False

        self._set_status("Preparando execução...")
        return True

    def stop_execution(self) -> None:
        if self.executor.is_running:
            self.executor.stop()
            self._set_status("Solicitando parada de emergência...")

    def _enqueue_execution_event(self, event: ExecutionEvent) -> None:
        self._event_queue.put(event)

    def _schedule_queue_poll(self) -> None:
        if self.root.winfo_exists():
            self._poll_after_id = self.root.after(20, self._drain_queues)

    def _drain_queues(self) -> None:
        # 1) Drena tarefas síncronas da thread principal (ex.: clipboard UTF-8)
        while True:
            try:
                task = self._ui_task_queue.get_nowait()
            except queue.Empty:
                break
            task()

        # 2) Drena eventos do executor
        while True:
            try:
                ev = self._event_queue.get_nowait()
            except queue.Empty:
                break
            self._handle_execution_event(ev)

        self._schedule_queue_poll()

    def _handle_execution_event(self, event: ExecutionEvent) -> None:
        if event.kind == "countdown":
            self._set_status(event.message)
            self._progress_var.set(f"Contagem: {event.remaining_seconds}s")
        elif event.kind == "iteration_start":
            self._set_status(event.message)
            self._progress_var.set(f"Progresso: {event.iteration_index} / {event.total_iterations}")
        elif event.kind == "block_start":
            self._highlight_running_block(event.block_index)
            self._set_status(event.message)
        elif event.kind == "finished":
            self._running_block_index = None
            self._highlight_running_block(None)
            self._restore_window_if_needed()
            self._set_running_ui_state(False)
            self._progress_var.set(f"Progresso: {event.iteration_index} / {event.total_iterations}")
            self._set_status(event.message)
            if event.finish_status == "error":
                messagebox.showerror("Erro durante execução", event.message, parent=self.root)

    def _highlight_running_block(self, block_index: int | None) -> None:
        self._running_block_index = block_index
        for idx, card in enumerate(self._block_cards):
            card.set_state(selected=(idx == self.selected_index), running=(idx == block_index))
        if block_index is not None and 0 <= block_index < len(self._block_cards):
            self._seq_scroll.scroll_to_widget(self._block_cards[block_index])

    def _restore_window_if_needed(self) -> None:
        if not self._minimized_for_run:
            return
        self._minimized_for_run = False
        try:
            self.root.deiconify()
        except tk.TclError:
            pass
        try:
            self.root.state("normal")
        except tk.TclError:
            # Alguns window managers Linux (X11) não aceitam state("normal") diretamente
            pass
        try:
            self.root.lift()
            self.root.focus_force()
        except tk.TclError:
            pass

    def _set_running_ui_state(self, running: bool) -> None:
        for btn in self._topbar_buttons:
            btn.set_enabled(not running)
        for btn in self._palette_buttons:
            btn.set_enabled(not running)
        self.spreadsheet_panel.set_locked(running)
        self.execution_panel.set_running(running)
        self._render_block_list()

    # =========================================================================
    # Atualizações de Estado e Encerramento Seguro
    # =========================================================================
    def _mark_dirty(self) -> None:
        self.dirty = True
        self._update_window_title()

    def _update_window_title(self) -> None:
        fname = self.project_path.name if self.project_path else "Sem título.json"
        prefix = "*" if self.dirty else ""
        mode_tag = " [DRY-RUN]" if self.dry_run else ""
        self._project_file_var.set(f"{prefix}{fname}")
        self.root.title(f"{prefix}{fname} — PyAutoGUI-UI{mode_tag}")

    def _set_status(self, message: str) -> None:
        self._status_var.set(f"Status: {message}")

    def _update_summaries(self) -> None:
        selected_rows = self.spreadsheet_panel.get_selected_row_count()
        self.execution_panel.set_spreadsheet_status(self.matrix is not None, selected_rows)
        self.execution_panel.update_summary(len(self.project.blocks), selected_rows)

    def _refresh_all(self) -> None:
        self.spreadsheet_panel.set_spreadsheet(self.matrix, self.project.spreadsheet)
        self.execution_panel.load_config(self.project.execution)
        self._render_block_list()
        self._update_summaries()
        self._update_window_title()

    def _on_close_request(self) -> None:
        if not self._confirm_discard_if_dirty():
            return
        self.shutdown()

    def shutdown(self) -> None:
        """Encerra thread de execução, cancela after() pendentes e destrói a janela."""
        if self.executor.is_running:
            self.executor.stop()
            self.executor.join(timeout=1.0)
        if self._poll_after_id is not None:
            try:
                self.root.after_cancel(self._poll_after_id)
            except tk.TclError:
                pass
            self._poll_after_id = None
        if self.root.winfo_exists():
            self.root.destroy()
