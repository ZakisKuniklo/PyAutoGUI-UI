"""Testes unitários para modelos de blocos e projeto."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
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
    block_from_dict,
    block_to_dict,
    clone_block,
    normalize_key_name,
)


class TestBlockModels(unittest.TestCase):
    def test_all_seven_blocks_roundtrip_and_summary(self) -> None:
        blocks = [
            ClickBlock(x=-1200, y=350, click_type="double_left", duration=0.1),
            MoveBlock(x=-50, y=-20, duration=0.25),
            DragBlock(start_x=-400, start_y=100, end_x=300, end_y=100, button="right", duration=0.5),
            ScrollBlock(direction="down", amount=300, use_position=True, x=-100, y=500),
            TypeTextBlock(text="Olá {Nome}, protocolo {ID}", input_mode="paste_utf8", interval=0.0),
            HotkeyBlock(keys=["Control", "Shift", "S"], presses=2),
            WaitBlock(value=250, unit="ms"),
        ]

        for block in blocks:
            self.assertEqual(block.validate(), [], f"Falha na validação de {block}")
            self.assertTrue(len(block.summary()) > 0)
            serialized = block_to_dict(block)
            rebuilt = block_from_dict(serialized)
            self.assertEqual(rebuilt, block)
            cloned = clone_block(block)
            self.assertEqual(cloned, block)
            self.assertIsNot(cloned, block)

    def test_negative_coordinates_allowed_rn07(self) -> None:
        self.assertEqual(ClickBlock(x=-1920, y=-1080).validate(), [])
        self.assertEqual(MoveBlock(x=-1, y=-1).validate(), [])
        self.assertEqual(DragBlock(start_x=-500, start_y=-200, end_x=-10, end_y=0).validate(), [])
        self.assertEqual(
            ScrollBlock(direction="up", amount=120, use_position=True, x=-800, y=-50).validate(),
            [],
        )

    def test_wait_block_units_and_validation(self) -> None:
        w_ms = WaitBlock(value=250, unit="ms")
        self.assertAlmostEqual(w_ms.to_seconds(), 0.25)
        self.assertEqual(w_ms.summary(), "Esperar 250 ms")

        w_s = WaitBlock(value=1.5, unit="s")
        self.assertAlmostEqual(w_s.to_seconds(), 1.5)
        self.assertEqual(w_s.summary(), "Esperar 1.5 s")

        self.assertTrue(len(WaitBlock(value=0, unit="ms").validate()) > 0)
        self.assertTrue(len(WaitBlock(value=-2, unit="s").validate()) > 0)
        self.assertTrue(len(WaitBlock(value=1, unit="min").validate()) > 0)  # type: ignore[arg-type]

    def test_scroll_signed_amount_and_position_validation(self) -> None:
        self.assertEqual(ScrollBlock(direction="up", amount=150).signed_amount(), 150)
        self.assertEqual(ScrollBlock(direction="down", amount=300).signed_amount(), -300)
        self.assertTrue(len(ScrollBlock(direction="down", amount=0).validate()) > 0)
        self.assertTrue(
            len(ScrollBlock(direction="down", amount=100, use_position=True, x=None, y=200).validate()) > 0
        )

    def test_type_text_placeholders_and_validation(self) -> None:
        blk = TypeTextBlock(text="Cliente {Nome} ({Email}) — {Nome}")
        self.assertEqual(blk.placeholders(), ["Nome", "Email"])
        self.assertEqual(blk.validate(), [])

        self.assertTrue(len(TypeTextBlock(text="").validate()) > 0)
        self.assertTrue(len(TypeTextBlock(text="ok", interval=-0.1).validate()) > 0)

    def test_hotkey_normalization_and_validation(self) -> None:
        self.assertEqual(normalize_key_name("Control"), "ctrl")
        self.assertEqual(normalize_key_name("Escape"), "esc")
        self.assertEqual(normalize_key_name("Return"), "enter")
        self.assertEqual(normalize_key_name(" "), "space")

        hk = HotkeyBlock(keys=["Control", "v"])
        self.assertEqual(hk.keys, ["ctrl", "v"])
        self.assertEqual(hk.summary(), "Atalho: Ctrl + V")

        single = HotkeyBlock(keys=["Return"])
        self.assertEqual(single.summary(), "Tecla: Enter")

        self.assertTrue(len(HotkeyBlock(keys=[]).validate()) > 0)
        self.assertTrue(len(HotkeyBlock(keys=["tecla_inexistente_xyz"]).validate()) > 0)
        self.assertTrue(len(HotkeyBlock(keys=["enter"], presses=0).validate()) > 0)

    def test_project_and_execution_config_validation(self) -> None:
        self.assertEqual(
            ExecutionConfig(mode="single", repeat_count=1, countdown_seconds=3, pause_seconds=0.25).validate(),
            [],
        )
        self.assertEqual(ExecutionConfig(pause_seconds=0.0).validate(), [])
        self.assertTrue(len(ExecutionConfig(pause_seconds=-0.1).validate()) > 0)
        self.assertTrue(len(ExecutionConfig(countdown_seconds=0).validate()) > 0)
        self.assertTrue(len(ExecutionConfig(countdown_seconds=11).validate()) > 0)
        self.assertTrue(len(ExecutionConfig(repeat_count=0).validate()) > 0)

        # Compatibilidade retroativa com JSON sem pause_seconds
        legacy_cfg = ExecutionConfig.from_dict({"mode": "single", "repeat_count": 1, "countdown_seconds": 3})
        self.assertAlmostEqual(legacy_cfg.pause_seconds, 0.1)

        cfg = SpreadsheetConfig(
            file_path="clientes.xlsx",
            row_start=10,
            row_end=5,
            filters=[FilterRule(column="Status", operator="equals", value="Pendente")],
        )
        errors = cfg.validate(total_rows=15, available_headers=["Status"])
        self.assertTrue(any("maior que a linha final" in e for e in errors))

        proj = AutomationProject(name="Teste", blocks=[ClickBlock(x=10, y=20)])
        rebuilt = AutomationProject.from_dict(proj.to_dict())
        self.assertEqual(rebuilt.name, "Teste")
        self.assertEqual(len(rebuilt.blocks), 1)


if __name__ == "__main__":
    unittest.main()
