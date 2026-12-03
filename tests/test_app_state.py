"""Testes automatizados de estado da interface Tkinter (CRUD de blocos, dirty state, execução dry-run)."""

from __future__ import annotations

import sys
import tempfile
import time
import tkinter as tk
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
WORKSPACE_DIR = ROOT_DIR.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from pyautogui_ui.models import ClickBlock, TypeTextBlock, WaitBlock  # noqa: E402
from pyautogui_ui.services import DryRunBackend, set_language  # noqa: E402
from pyautogui_ui.ui.app import PyAutoGUIApp  # noqa: E402


class TestAppState(unittest.TestCase):
    def setUp(self) -> None:
        set_language("pt_BR")
        self._tmp_dir = tempfile.TemporaryDirectory()
        self._prefs_path = Path(self._tmp_dir.name) / "preferences.json"
        try:
            self.root = tk.Tk()
            self.root.withdraw()
        except tk.TclError as exc:
            self._tmp_dir.cleanup()
            self.skipTest(f"Ambiente sem display gráfico para Tkinter: {exc}")
        self.backend = DryRunBackend()
        self.app = PyAutoGUIApp(
            self.root,
            dry_run=True,
            backend=self.backend,
            preferences_path=self._prefs_path,
        )

    def tearDown(self) -> None:
        if hasattr(self, "app"):
            self.app.shutdown()
        if hasattr(self, "_tmp_dir"):
            self._tmp_dir.cleanup()
        set_language("pt_BR")

    def _pump(self, duration: float = 0.05) -> None:
        deadline = time.monotonic() + duration
        while time.monotonic() < deadline:
            self.root.update()
            time.sleep(0.01)

    def test_block_crud_reorder_duplicate_delete_and_dirty_state(self) -> None:
        self.assertFalse(self.app.dirty)
        self.assertEqual(len(self.app.project.blocks), 0)

        b1 = ClickBlock(x=100, y=200)
        b2 = TypeTextBlock(text="Olá mundo")
        b3 = WaitBlock(value=100, unit="ms")

        self.app.add_block(b1)
        self.app.add_block(b2)
        self.app.add_block(b3)
        self.assertTrue(self.app.dirty)
        self.assertEqual(len(self.app.project.blocks), 3)
        self.assertEqual(self.app.selected_index, 2)

        # Mover bloco 2 para cima (índice 2 -> 1)
        self.app.move_block_up(2)
        self.assertEqual(self.app.project.blocks[1], b3)
        self.assertEqual(self.app.selected_index, 1)

        # Mover de volta para baixo (1 -> 2)
        self.app.move_block_down(1)
        self.assertEqual(self.app.project.blocks[2], b3)

        # Duplicar bloco 0
        self.app.duplicate_block(0)
        self.assertEqual(len(self.app.project.blocks), 4)
        self.assertEqual(self.app.project.blocks[1], b1)
        self.assertIsNot(self.app.project.blocks[0], self.app.project.blocks[1])

        # Excluir bloco duplicado
        self.app.delete_block(1)
        self.assertEqual(len(self.app.project.blocks), 3)

        # Novo projeto sem confirmação limpa tudo e reseta dirty
        self.app.new_project(confirm=False)
        self.assertFalse(self.app.dirty)
        self.assertEqual(len(self.app.project.blocks), 0)

    def test_load_spreadsheet_and_dry_run_execution(self) -> None:
        csv_path = WORKSPACE_DIR / "Test environment" / "data" / "clientes_teste.csv"
        self.assertTrue(csv_path.exists())

        ok = self.app.load_spreadsheet_path(csv_path, auto_select_mode=True, show_errors=False)
        self.assertTrue(ok)
        self.assertEqual(self.app.project.execution.mode, "spreadsheet")
        self.assertIsNotNone(self.app.matrix)
        assert self.app.project.spreadsheet is not None

        # Restringe ao intervalo 1..2 para execução rápida
        self.app.project.spreadsheet.row_start = 1
        self.app.project.spreadsheet.row_end = 2
        self.app.spreadsheet_panel.set_spreadsheet(self.app.matrix, self.app.project.spreadsheet)

        self.app.add_block(ClickBlock(x=220, y=230))
        self.app.add_block(TypeTextBlock(text="{Nome}", input_mode="paste_utf8"))

        started = self.app.start_execution(skip_countdown=True, show_errors=False)
        self.assertTrue(started)

        # Bombeia loop de eventos até a execução finalizar
        deadline = time.monotonic() + 3.0
        while (self.app.executor.is_running or not self.app._event_queue.empty()) and time.monotonic() < deadline:
            self.root.update()
            time.sleep(0.01)
        self._pump(0.05)

        self.assertFalse(self.app.executor.is_running)
        pasted = [a["text"] for a in self.backend.actions if a["action"] == "paste_utf8"]
        self.assertEqual(pasted, ["João Conceição", "Maria Clara"])

    def test_open_example_json_project(self) -> None:
        json_path = WORKSPACE_DIR / "Test environment" / "scripts" / "fluxo_planilha.json"
        self.assertTrue(json_path.exists())

        ok = self.app.open_project_file(json_path, show_dialogs=False)
        self.assertTrue(ok)
        self.assertFalse(self.app.dirty)
        self.assertGreater(len(self.app.project.blocks), 0)
        self.assertIsNotNone(self.app.matrix)
        # Intervalo 5..12 + Status == Pendente na planilha clientes_teste.xlsx -> 5 linhas (5, 6, 8, 10, 12)
        self.assertEqual(self.app.spreadsheet_panel.get_selected_row_count(), 5)

    def test_all_dialogs_and_capture_popup_instantiate_cleanly(self) -> None:
        from pyautogui_ui.ui.block_dialogs import (
            ClickBlockDialog,
            DragBlockDialog,
            HotkeyBlockDialog,
            MoveBlockDialog,
            ScrollBlockDialog,
            TypeTextBlockDialog,
            WaitBlockDialog,
        )
        from pyautogui_ui.ui.capture_popup import CoordinateCapturePopup
        from pyautogui_ui.ui.spreadsheet_panel import FilterRuleDialog

        get_pos = self.backend.get_mouse_position
        dialogs = [
            ClickBlockDialog(self.root, get_pos),
            MoveBlockDialog(self.root, get_pos),
            DragBlockDialog(self.root, get_pos),
            ScrollBlockDialog(self.root, get_pos),
            TypeTextBlockDialog(self.root, available_headers=["Nome", "Email"]),
            HotkeyBlockDialog(self.root),
            WaitBlockDialog(self.root),
            FilterRuleDialog(self.root, headers=["Nome", "Status"]),
        ]
        for dlg in dialogs:
            self.root.update()
            dlg._on_cancel() if hasattr(dlg, "_on_cancel") else dlg._cancel()

        popup = CoordinateCapturePopup(self.root, get_pos)
        self.root.update()
        popup._confirm()
        self.assertEqual(popup.result, (320, 240))

    def test_main_parse_args_supports_auto_run_and_project(self) -> None:
        import main as app_main

        args = app_main.parse_args(["--project", "fluxo.json", "--auto-run", "--dry-run"])
        self.assertEqual(args.project, "fluxo.json")
        self.assertTrue(args.auto_run)
        self.assertTrue(args.dry_run)

    def test_execution_panel_pause_seconds_configuration(self) -> None:
        # Aceita vírgula decimal PT-BR e aplica no backend ao executar
        self.app.execution_panel._pause_var.set("0,25")
        cfg, err = self.app.execution_panel.read_config()
        self.assertIsNone(err)
        self.assertIsNotNone(cfg)
        assert cfg is not None
        self.assertAlmostEqual(cfg.pause_seconds, 0.25)

        self.app.add_block(ClickBlock(x=10, y=10))
        self.assertTrue(self.app.start_execution(skip_countdown=True, show_errors=False))
        deadline = time.monotonic() + 2.0
        while (self.app.executor.is_running or not self.app._event_queue.empty()) and time.monotonic() < deadline:
            self.root.update()
            time.sleep(0.01)
        self.assertAlmostEqual(self.backend.pause_seconds, 0.25)

        # Valor negativo rejeitado
        self.app.execution_panel._pause_var.set("-0.5")
        cfg_bad, err_bad = self.app.execution_panel.read_config()
        self.assertIsNone(cfg_bad)
        self.assertIsNotNone(err_bad)

    def test_spreadsheet_preview_updates_with_range(self) -> None:
        csv_path = WORKSPACE_DIR / "Test environment" / "data" / "clientes_teste.csv"
        self.assertTrue(self.app.load_spreadsheet_path(csv_path, show_errors=False))
        # Muda intervalo para 5..10 e confirma que a prévia passa a mostrar linha #5 na 1ª posição
        self.app.spreadsheet_panel._start_var.set("5")
        self.app.spreadsheet_panel._end_var.set("10")
        self.root.update()
        children = self.app.spreadsheet_panel._tree.get_children()
        self.assertGreater(len(children), 0)
        first_row_vals = self.app.spreadsheet_panel._tree.item(children[0], "values")
        self.assertEqual(str(first_row_vals[0]), "5")

    def test_type_text_dialog_min_ascii_interval(self) -> None:
        from pyautogui_ui.ui.block_dialogs import TypeTextBlockDialog

        dlg = TypeTextBlockDialog(self.root)
        self.root.update()
        # Valor padrão exibido é 0.02
        self.assertEqual(dlg._interval_var.get(), "0.02")
        dlg._text_var.set("abc")
        dlg._mode_var.set("type_ascii")
        dlg._toggle_interval()
        # Valor abaixo de 0.02 é rejeitado
        dlg._interval_var.set("0.01")
        self.assertIsNone(dlg._build_block())
        # Valor igual a 0.02 é aceito exatamente como 0.02 (não somado)
        dlg._interval_var.set("0.02")
        blk = dlg._build_block()
        self.assertIsNotNone(blk)
        assert blk is not None
        self.assertAlmostEqual(blk.interval, 0.02)  # type: ignore[attr-defined]
        dlg._on_cancel()


if __name__ == "__main__":
    unittest.main()
