"""Testes unitários do motor de execução (DryRunBackend, delays interrompíveis, failsafe, finally)."""

from __future__ import annotations

import sys
import threading
import time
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
)
from pyautogui_ui.services import (  # noqa: E402
    AutomationExecutor,
    DryRunBackend,
    ExecutionEvent,
    SpreadsheetMatrix,
    validate_before_execution,
)


class _BrokenBackend(DryRunBackend):
    def click(self, x: int, y: int, click_type: str, duration: float) -> None:
        raise RuntimeError("Falha simulada no dispositivo")


class TestExecutorService(unittest.TestCase):
    def _sample_matrix(self) -> SpreadsheetMatrix:
        return SpreadsheetMatrix(
            file_path="clientes.csv",
            file_type="csv",
            sheet_names=[],
            sheet_name=None,
            has_header=True,
            headers=["Nome", "Status", "Obs"],
            rows=[
                ["João Conceição", "Pendente", "VIP"],
                ["Maria Clara", "Concluido", "OK"],
                ["José Antônio", "Pendente", ""],
                ["Ana Beatriz", "Pendente", "Nova"],
            ],
        )

    def test_pre_execution_validations(self) -> None:
        # Lista vazia
        errs, _ = validate_before_execution(AutomationProject(), None)
        self.assertTrue(len(errs) > 0)

        # Placeholder sem planilha
        proj = AutomationProject(blocks=[TypeTextBlock(text="Olá {Nome}")])
        errs, _ = validate_before_execution(proj, None)
        self.assertTrue(any("nenhuma planilha" in e.lower() for e in errs))

        # Placeholder inexistente
        matrix = self._sample_matrix()
        proj2 = AutomationProject(blocks=[TypeTextBlock(text="{ColunaFake}")])
        errs2, _ = validate_before_execution(proj2, matrix)
        self.assertTrue(any("ColunaFake" in e for e in errs2))

        # Filtro que resulta em 0 linhas
        proj3 = AutomationProject(
            execution=ExecutionConfig(mode="spreadsheet"),
            spreadsheet=SpreadsheetConfig(
                file_path="clientes.csv",
                filters=[FilterRule(column="Status", operator="equals", value="Inexistente")],
            ),
            blocks=[ClickBlock(x=10, y=10)],
        )
        errs3, _ = validate_before_execution(proj3, matrix)
        self.assertTrue(any("0 linhas" in e for e in errs3))

    def test_single_mode_executes_all_seven_blocks(self) -> None:
        backend = DryRunBackend()
        events: list[ExecutionEvent] = []
        done = threading.Event()

        def on_event(ev: ExecutionEvent) -> None:
            events.append(ev)
            if ev.kind == "finished":
                done.set()

        proj = AutomationProject(
            execution=ExecutionConfig(mode="single", countdown_seconds=1, pause_seconds=0.35),
            blocks=[
                ClickBlock(x=100, y=200, click_type="left"),
                MoveBlock(x=150, y=250, duration=0.1),
                DragBlock(start_x=10, start_y=20, end_x=80, end_y=90, button="left", duration=0.2),
                ScrollBlock(direction="down", amount=300, use_position=True, x=50, y=60),
                TypeTextBlock(text="Olá mundo", input_mode="paste_utf8"),
                TypeTextBlock(text="ascii", input_mode="type_ascii", interval=0.01),
                HotkeyBlock(keys=["ctrl", "v"], presses=1),
                WaitBlock(value=20, unit="ms"),
            ],
        )

        executor = AutomationExecutor(backend=backend, on_event=on_event, slice_seconds=0.01, time_scale=0.05)
        errs = executor.start(proj)
        self.assertEqual(errs, [])
        self.assertTrue(done.wait(timeout=3.0))
        executor.join(timeout=1.0)

        self.assertTrue(backend.failsafe_enabled)
        self.assertAlmostEqual(backend.pause_seconds, 0.35)
        action_names = [a["action"] for a in backend.actions]
        self.assertEqual(
            action_names,
            ["click", "move_to", "drag_to", "scroll", "paste_utf8", "write_ascii", "press_keys"],
        )
        self.assertEqual(backend.actions[3]["amount"], -300)
        self.assertEqual(events[-1].kind, "finished")
        self.assertEqual(events[-1].finish_status, "completed")

    def test_spreadsheet_mode_range_filter_and_interpolation(self) -> None:
        backend = DryRunBackend()
        events: list[ExecutionEvent] = []
        done = threading.Event()

        def on_event(ev: ExecutionEvent) -> None:
            events.append(ev)
            if ev.kind == "finished":
                done.set()

        matrix = self._sample_matrix()
        # Intervalo 2..4 + Status == Pendente -> linhas 3 (José Antônio, Obs="") e 4 (Ana Beatriz, Obs="Nova")
        proj = AutomationProject(
            execution=ExecutionConfig(mode="spreadsheet", countdown_seconds=1),
            spreadsheet=SpreadsheetConfig(
                file_path="clientes.csv",
                row_start=2,
                row_end=4,
                filters=[FilterRule(column="Status", operator="equals", value="Pendente")],
            ),
            blocks=[
                TypeTextBlock(text="{Nome}|{Obs}", input_mode="paste_utf8"),
            ],
        )

        executor = AutomationExecutor(backend=backend, on_event=on_event, time_scale=0.0)
        errs = executor.start(proj, matrix=matrix, skip_countdown=True)
        self.assertEqual(errs, [])
        self.assertTrue(done.wait(timeout=3.0))
        executor.join(timeout=1.0)

        texts = [a["text"] for a in backend.actions]
        self.assertEqual(texts, ["José Antônio|", "Ana Beatriz|Nova"])
        iter_rows = [e.row_number for e in events if e.kind == "iteration_start"]
        self.assertEqual(iter_rows, [3, 4])
        self.assertEqual(events[-1].finish_status, "completed")

    def test_fixed_loop_and_single_interpolate_from_loaded_spreadsheet(self) -> None:
        backend = DryRunBackend()
        done = threading.Event()
        events: list[ExecutionEvent] = []

        def on_event(ev: ExecutionEvent) -> None:
            events.append(ev)
            if ev.kind == "finished":
                done.set()

        matrix = self._sample_matrix()
        # Intervalo 2..4 (Maria Clara, José Antônio, Ana Beatriz) com Loop Fixo 4x -> cicla 2, 3, 4, 2
        proj = AutomationProject(
            execution=ExecutionConfig(mode="fixed_loop", repeat_count=4, countdown_seconds=1),
            spreadsheet=SpreadsheetConfig(file_path="clientes.csv", row_start=2, row_end=4),
            blocks=[TypeTextBlock(text="teste {Nome}", input_mode="paste_utf8")],
        )
        executor = AutomationExecutor(backend=backend, on_event=on_event, time_scale=0.0)
        self.assertEqual(executor.start(proj, matrix=matrix, skip_countdown=True), [])
        self.assertTrue(done.wait(timeout=3.0))
        executor.join(timeout=1.0)

        self.assertEqual(
            [a["text"] for a in backend.actions],
            ["teste Maria Clara", "teste José Antônio", "teste Ana Beatriz", "teste Maria Clara"],
        )

        # Modo single (1x) usa a 1ª linha selecionada (linha 2: Maria Clara)
        backend2 = DryRunBackend()
        done2 = threading.Event()
        proj_single = AutomationProject(
            execution=ExecutionConfig(mode="single", countdown_seconds=1),
            spreadsheet=SpreadsheetConfig(file_path="clientes.csv", row_start=2, row_end=4),
            blocks=[TypeTextBlock(text="teste {Nome}", input_mode="paste_utf8")],
        )
        executor2 = AutomationExecutor(
            backend=backend2,
            on_event=lambda ev: done2.set() if ev.kind == "finished" else None,
            time_scale=0.0,
        )
        self.assertEqual(executor2.start(proj_single, matrix=matrix, skip_countdown=True), [])
        self.assertTrue(done2.wait(timeout=3.0))
        executor2.join(timeout=1.0)
        self.assertEqual([a["text"] for a in backend2.actions], ["teste Maria Clara"])

    def test_stop_interrupts_long_wait_quickly_rn02(self) -> None:
        backend = DryRunBackend()
        events: list[ExecutionEvent] = []
        block_started = threading.Event()
        done = threading.Event()

        def on_event(ev: ExecutionEvent) -> None:
            events.append(ev)
            if ev.kind == "block_start" and ev.block_index == 0:
                block_started.set()
            if ev.kind == "finished":
                done.set()

        proj = AutomationProject(
            execution=ExecutionConfig(mode="single", countdown_seconds=1),
            blocks=[
                WaitBlock(value=10, unit="s"),
                ClickBlock(x=10, y=10),
            ],
        )

        executor = AutomationExecutor(backend=backend, on_event=on_event, slice_seconds=0.02)
        executor.start(proj, skip_countdown=True)
        self.assertTrue(block_started.wait(timeout=1.0))

        t0 = time.monotonic()
        executor.stop()
        self.assertTrue(done.wait(timeout=1.0))
        elapsed = time.monotonic() - t0
        executor.join(timeout=1.0)

        self.assertLess(elapsed, 0.25, "Parada durante Esperar 10s deve ocorrer em < 250ms")
        self.assertEqual(backend.actions, [])
        self.assertEqual(events[-1].finish_status, "stopped")

    def test_failsafe_interrupts_during_long_wait_rn01(self) -> None:
        # Dispara failsafe na 3ª checagem durante a espera de 10s
        backend = DryRunBackend(failsafe_on_check_call=3)
        events: list[ExecutionEvent] = []
        done = threading.Event()

        def on_event(ev: ExecutionEvent) -> None:
            events.append(ev)
            if ev.kind == "finished":
                done.set()

        proj = AutomationProject(
            execution=ExecutionConfig(mode="single", countdown_seconds=1),
            blocks=[
                WaitBlock(value=10, unit="s"),
                ClickBlock(x=10, y=10),
            ],
        )

        executor = AutomationExecutor(backend=backend, on_event=on_event, slice_seconds=0.02)
        t0 = time.monotonic()
        executor.start(proj, skip_countdown=True)
        self.assertTrue(done.wait(timeout=1.0))
        elapsed = time.monotonic() - t0
        executor.join(timeout=1.0)

        self.assertLess(elapsed, 0.5)
        self.assertEqual(backend.actions, [])
        self.assertEqual(events[-1].finish_status, "failsafe")

    def test_finished_event_always_emitted_on_error_rn09(self) -> None:
        backend = _BrokenBackend()
        events: list[ExecutionEvent] = []
        done = threading.Event()

        def on_event(ev: ExecutionEvent) -> None:
            events.append(ev)
            if ev.kind == "finished":
                done.set()

        proj = AutomationProject(blocks=[ClickBlock(x=1, y=2)])
        executor = AutomationExecutor(backend=backend, on_event=on_event)
        executor.start(proj, skip_countdown=True)
        self.assertTrue(done.wait(timeout=2.0))
        executor.join(timeout=1.0)

        self.assertEqual(events[-1].kind, "finished")
        self.assertEqual(events[-1].finish_status, "error")
        self.assertIn("Falha simulada", events[-1].message)


if __name__ == "__main__":
    unittest.main()
