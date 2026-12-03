"""Testes unitários para persistência .json e exportação de script Python standalone (.py)."""

from __future__ import annotations

import ast
import sys
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
WORKSPACE_DIR = ROOT_DIR.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from pyautogui_ui.models import (  # noqa: E402
    AutomationProject,
    ClickBlock,
    DragBlock,
    ExecutionConfig,
    FilterRule,
    HotkeyBlock,
    MoveBlock,
    ScrollBlock,
    SpreadsheetConfig,
    TypeTextBlock,
    WaitBlock,
)
from pyautogui_ui.services import (  # noqa: E402
    StorageError,
    export_python_script,
    load_project,
    resolve_spreadsheet_path,
    save_project,
    write_python_script,
)


class TestStorageAndExporter(unittest.TestCase):
    def _sample_project(self, mode: str = "spreadsheet", ext: str = ".xlsx") -> AutomationProject:
        sheet = (
            SpreadsheetConfig(
                file_path=f"data/clientes_teste{ext}",
                sheet_name="Clientes" if ext == ".xlsx" else None,
                has_header=True,
                row_start=5,
                row_end=12,
                filters=[
                    FilterRule(column="Status", operator="equals", value="Pendente", case_sensitive=False)
                ],
            )
            if mode == "spreadsheet"
            else None
        )
        return AutomationProject(
            name="Cadastro de Clientes",
            execution=ExecutionConfig(
                mode=mode,  # type: ignore[arg-type]
                repeat_count=3,
                countdown_seconds=4,
                minimize_on_run=True,
            ),
            spreadsheet=sheet,
            blocks=[
                ClickBlock(x=420, y=260, click_type="left"),
                ClickBlock(x=420, y=260, click_type="right"),
                ClickBlock(x=420, y=260, click_type="double_left"),
                MoveBlock(x=600, y=400, duration=0.2),
                DragBlock(start_x=300, start_y=500, end_x=650, end_y=500, button="left", duration=0.4),
                ScrollBlock(direction="down", amount=300, use_position=True, x=800, y=450),
                TypeTextBlock(text="Olá {Nome}", input_mode="paste_utf8"),
                TypeTextBlock(text="abc", input_mode="type_ascii", interval=0.05),
                HotkeyBlock(keys=["tab"], presses=1),
                HotkeyBlock(keys=["ctrl", "shift", "s"], presses=2),
                WaitBlock(value=250, unit="ms"),
                WaitBlock(value=1.5, unit="s"),
            ],
        )

    def test_json_roundtrip(self) -> None:
        proj = self._sample_project("spreadsheet", ".xlsx")
        with tempfile.TemporaryDirectory() as tmp:
            out = save_project(proj, Path(tmp) / "meu_projeto")
            self.assertEqual(out.suffix, ".json")
            loaded = load_project(out)
            self.assertEqual(loaded.name, proj.name)
            self.assertEqual(loaded.execution, proj.execution)
            self.assertEqual(loaded.spreadsheet, proj.spreadsheet)
            self.assertEqual(loaded.blocks, proj.blocks)

    def test_invalid_json_raises_storage_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.json"
            bad.write_text("{invalido", encoding="utf-8")
            with self.assertRaises(StorageError):
                load_project(bad)

            wrong_ver = Path(tmp) / "v99.json"
            wrong_ver.write_text('{"schema_version": 99, "blocks": []}', encoding="utf-8")
            with self.assertRaises(StorageError):
                load_project(wrong_ver)

    def test_example_scripts_in_test_environment_load_cleanly(self) -> None:
        scripts_dir = WORKSPACE_DIR / "Test environment" / "scripts"
        basic = load_project(scripts_dir / "fluxo_basico_form.json")
        self.assertGreater(len(basic.blocks), 0)

        sheet_proj_path = scripts_dir / "fluxo_planilha.json"
        sheet_proj = load_project(sheet_proj_path)
        self.assertIsNotNone(sheet_proj.spreadsheet)
        assert sheet_proj.spreadsheet is not None
        resolved = resolve_spreadsheet_path(sheet_proj_path, sheet_proj.spreadsheet.file_path)
        self.assertEqual(resolved.name, "clientes_teste.xlsx")

    def test_export_python_syntax_all_modes(self) -> None:
        for mode, ext in (("single", ".xlsx"), ("fixed_loop", ".xlsx"), ("spreadsheet", ".xlsx"), ("spreadsheet", ".csv")):
            proj = self._sample_project(mode, ext)
            code = export_python_script(proj)
            # Valida sintaxe completa via ast.parse
            ast.parse(code)
            self.assertIn("pyautogui.FAILSAFE = True", code)
            self.assertIn("PAUSE_SECONDS = 0.1", code)
            self.assertIn("pyautogui.PAUSE = PAUSE_SECONDS", code)
            self.assertIn("def wait_with_failsafe(", code)
            self.assertIn("def paste_text(", code)
            self.assertIn("# Esperar 250 ms", code)
            self.assertIn("wait_with_failsafe(0.25)", code)
            if mode == "spreadsheet":
                self.assertIn("def load_filtered_rows(", code)
                self.assertIn("def interpolate(", code)
                if ext == ".xlsx":
                    self.assertIn("import openpyxl", code)
                else:
                    self.assertIn("import csv", code)

    def test_export_omits_paste_helper_when_unused(self) -> None:
        proj = AutomationProject(
            name="Apenas Clique",
            blocks=[ClickBlock(x=10, y=20), WaitBlock(value=100, unit="ms")],
        )
        code = export_python_script(proj)
        ast.parse(code)
        self.assertNotIn("def paste_text(", code)
        self.assertNotIn("import tkinter", code)

    def test_write_python_script_creates_file(self) -> None:
        proj = self._sample_project("single")
        with tempfile.TemporaryDirectory() as tmp:
            out = write_python_script(proj, Path(tmp) / "exportado")
            self.assertEqual(out.suffix, ".py")
            ast.parse(out.read_text(encoding="utf-8"))

    def test_exported_script_load_filtered_rows_matches_ui(self) -> None:
        xlsx_path = WORKSPACE_DIR / "Test environment" / "data" / "clientes_teste.xlsx"
        proj = AutomationProject(
            name="Teste Export Planilha",
            execution=ExecutionConfig(mode="spreadsheet", countdown_seconds=1),
            spreadsheet=SpreadsheetConfig(
                file_path=str(xlsx_path),
                sheet_name="Clientes",
                has_header=True,
                row_start=5,
                row_end=12,
                filters=[FilterRule(column="Status", operator="equals", value="Pendente")],
            ),
            blocks=[TypeTextBlock(text="{Nome} - {Observacao}", input_mode="paste_utf8")],
        )
        code = export_python_script(proj)
        ns: dict = {}
        exec(compile(code, "<exported>", "exec"), ns)
        rows = ns["load_filtered_rows"]()
        self.assertEqual([r[0] for r in rows], [5, 6, 8, 10, 12])
        self.assertEqual(ns["interpolate"]("{Nome} - {Observacao}", rows[1][1]), "Carla Araújo - ")

    def test_export_fixed_loop_with_spreadsheet_placeholders(self) -> None:
        xlsx_path = WORKSPACE_DIR / "Test environment" / "data" / "clientes_teste.xlsx"
        proj = AutomationProject(
            name="Loop Fixo com Planilha",
            execution=ExecutionConfig(mode="fixed_loop", repeat_count=4, countdown_seconds=1),
            spreadsheet=SpreadsheetConfig(
                file_path=str(xlsx_path),
                sheet_name="Clientes",
                has_header=True,
                row_start=5,
                row_end=12,
            ),
            blocks=[TypeTextBlock(text="teste {Nome}", input_mode="paste_utf8")],
        )
        code = export_python_script(proj)
        ast.parse(code)
        self.assertIn("def load_filtered_rows(", code)
        self.assertIn("rows[(iteration - 1) % len(rows)]", code)
        self.assertIn("interpolate('teste {Nome}', row)", code)


if __name__ == "__main__":
    unittest.main()
