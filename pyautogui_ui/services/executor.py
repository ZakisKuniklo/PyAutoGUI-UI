"""Motor de execução assíncrono, protocolos de backend (real e dry-run) e failsafe."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from typing import Any, Callable, Literal, Protocol

from ..models.blocks import (
    ActionBlock,
    ClickBlock,
    DragBlock,
    HotkeyBlock,
    MIN_ASCII_KEY_INTERVAL,
    MoveBlock,
    ScrollBlock,
    TypeTextBlock,
    WaitBlock,
)
from ..models.preferences import AppPreferences, PyAutoGUISettings
from ..models.project import AutomationProject
from .spreadsheet import (
    IndexedRow,
    SpreadsheetError,
    SpreadsheetMatrix,
    find_missing_placeholders,
    interpolate_template,
    resolve_rows,
)


class FailSafeTriggered(Exception):
    """Exceção disparada quando o failsafe padrão do PyAutoGUI é acionado."""


class AutomationBackend(Protocol):
    """Interface abstrata de execução para permitir modo real e modo simulado (dry-run)."""

    def enable_failsafe(self) -> None: ...

    def set_pause(self, seconds: float) -> None: ...

    def apply_settings(
        self,
        settings: PyAutoGUISettings,
        pause_override: float | None = None,
        paste_settle_seconds: float | None = None,
    ) -> None: ...

    def check_failsafe(self) -> None: ...

    def get_mouse_position(self) -> tuple[int, int]: ...

    def click(self, x: int, y: int, click_type: str, duration: float) -> None: ...

    def move_to(self, x: int, y: int, duration: float) -> None: ...

    def drag_to(
        self,
        start_x: int,
        start_y: int,
        end_x: int,
        end_y: int,
        button: str,
        duration: float,
    ) -> None: ...

    def scroll(self, amount: int, x: int | None, y: int | None) -> None: ...

    def paste_utf8(self, text: str) -> None: ...

    def write_ascii(self, text: str, interval: float) -> None: ...

    def press_keys(self, keys: list[str], presses: int) -> None: ...


class PyAutoGUIBackend:
    """Backend real utilizando pyautogui com FAILSAFE sempre ativo e clipboard via Tkinter."""

    def __init__(
        self,
        clipboard_copy: Callable[[str], str | None] | None = None,
        clipboard_restore: Callable[[str | None], None] | None = None,
        paste_settle_seconds: float = 0.15,
    ) -> None:
        self._clipboard_copy = clipboard_copy
        self._clipboard_restore = clipboard_restore
        self._paste_settle_seconds = paste_settle_seconds
        self._pyautogui: Any = None

    def _lib(self) -> Any:
        if self._pyautogui is None:
            try:
                import pyautogui
            except ImportError as exc:
                raise RuntimeError(
                    "A biblioteca 'pyautogui' não está instalada. Instale com: pip install pyautogui"
                ) from exc
            pyautogui.FAILSAFE = True
            self._pyautogui = pyautogui
        return self._pyautogui

    def _wrap_call(self, fn: Callable[[], Any]) -> Any:
        lib = self._lib()
        try:
            return fn()
        except lib.FailSafeException as exc:
            raise FailSafeTriggered("Failsafe do PyAutoGUI acionado (cursor no canto da tela).") from exc

    def enable_failsafe(self) -> None:
        lib = self._lib()
        lib.FAILSAFE = True

    def set_pause(self, seconds: float) -> None:
        lib = self._lib()
        lib.PAUSE = max(0.0, float(seconds))

    def apply_settings(
        self,
        settings: PyAutoGUISettings,
        pause_override: float | None = None,
        paste_settle_seconds: float | None = None,
    ) -> None:
        lib = self._lib()
        lib.FAILSAFE = bool(settings.failsafe)
        effective_pause = settings.pause if pause_override is None else pause_override
        lib.PAUSE = max(0.0, float(effective_pause))
        lib.MINIMUM_DURATION = max(0.0, float(settings.minimum_duration))
        lib.MINIMUM_SLEEP = max(0.0, float(settings.minimum_sleep))
        lib.DARWIN_CATCH_UP_TIME = max(0.0, float(settings.darwin_catch_up_time))
        lib.LOG_SCREENSHOTS = bool(settings.log_screenshots)
        lib.LOG_SCREENSHOTS_LIMIT = max(1, int(settings.log_screenshots_limit))
        if paste_settle_seconds is not None:
            self._paste_settle_seconds = max(0.0, float(paste_settle_seconds))

    def check_failsafe(self) -> None:
        lib = self._lib()
        if not bool(getattr(lib, "FAILSAFE", True)):
            return
        self._wrap_call(lib.failSafeCheck)

    def get_mouse_position(self) -> tuple[int, int]:
        lib = self._lib()
        pos = lib.position()
        return int(pos.x), int(pos.y)

    def click(self, x: int, y: int, click_type: str, duration: float) -> None:
        lib = self._lib()
        if click_type == "double_left":
            self._wrap_call(lambda: lib.doubleClick(x, y, duration=duration))
        else:
            button = "left" if click_type == "left" else "right"
            self._wrap_call(lambda: lib.click(x, y, button=button, duration=duration))

    def move_to(self, x: int, y: int, duration: float) -> None:
        lib = self._lib()
        self._wrap_call(lambda: lib.moveTo(x, y, duration=duration))

    def drag_to(
        self,
        start_x: int,
        start_y: int,
        end_x: int,
        end_y: int,
        button: str,
        duration: float,
    ) -> None:
        lib = self._lib()

        def _do_drag() -> None:
            lib.moveTo(start_x, start_y)
            lib.dragTo(end_x, end_y, duration=duration, button=button)

        self._wrap_call(_do_drag)

    def scroll(self, amount: int, x: int | None, y: int | None) -> None:
        lib = self._lib()
        if x is not None and y is not None:
            self._wrap_call(lambda: lib.scroll(amount, x=x, y=y))
        else:
            self._wrap_call(lambda: lib.scroll(amount))

    def paste_utf8(self, text: str) -> None:
        lib = self._lib()
        if self._clipboard_copy is None:
            raise RuntimeError("Callback de clipboard UTF-8 não configurado.")
        previous = self._clipboard_copy(text)
        try:
            # Aguarda propagação do clipboard antes do Ctrl+V
            time.sleep(0.03)
            self._wrap_call(lambda: lib.hotkey("ctrl", "v", interval=0.02))
            # Aguarda o app destino (Windows 11 Notepad / navegadores / X11) concluir a leitura
            time.sleep(self._paste_settle_seconds)
        finally:
            if self._clipboard_restore is not None and previous is not None and previous != text:
                try:
                    self._clipboard_restore(previous)
                except Exception:
                    pass

    def write_ascii(self, text: str, interval: float) -> None:
        lib = self._lib()
        # Usa o maior valor entre o configurado e o mínimo seguro (não soma os valores)
        safe_interval = max(float(interval), MIN_ASCII_KEY_INTERVAL)
        for ch in text:
            self._wrap_call(lib.failSafeCheck)
            is_ascii_printable = 32 <= ord(ch) <= 126
            if not is_ascii_printable and ch not in ("\n", "\t") and self._clipboard_copy is not None:
                # Não descarta silenciosamente acentos/ç mesmo no modo tecla a tecla
                self.paste_utf8(ch)
                continue
            if ch == "\n":
                self._wrap_call(lambda: lib.press("enter", _pause=False))
            elif ch == "\t":
                self._wrap_call(lambda: lib.press("tab", _pause=False))
            else:
                self._wrap_call(lambda c=ch: lib.write(c, interval=0.0, _pause=False))
            time.sleep(safe_interval)
        # Respeita pyautogui.PAUSE ao final do bloco de digitação
        pause = float(getattr(lib, "PAUSE", 0.0) or 0.0)
        if pause > 0:
            time.sleep(pause)

    def press_keys(self, keys: list[str], presses: int) -> None:
        lib = self._lib()
        if len(keys) == 1:
            self._wrap_call(lambda: lib.press(keys[0], presses=presses))
        else:
            def _do_hotkey() -> None:
                for _ in range(presses):
                    lib.hotkey(*keys)

            self._wrap_call(_do_hotkey)


class DryRunBackend:
    """Backend simulado para testes automatizados e execução --dry-run sem mover mouse/teclado."""

    def __init__(
        self,
        simulated_position: tuple[int, int] = (320, 240),
        failsafe_on_check_call: int | None = None,
    ) -> None:
        self.failsafe_enabled: bool = False
        self.pause_seconds: float = 0.1
        self.paste_settle_seconds: float = 0.15
        self.applied_settings: PyAutoGUISettings | None = None
        self.simulated_position = simulated_position
        self.failsafe_on_check_call = failsafe_on_check_call
        self.failsafe_checks: int = 0
        self.actions: list[dict[str, Any]] = []

    def enable_failsafe(self) -> None:
        self.failsafe_enabled = True

    def set_pause(self, seconds: float) -> None:
        self.pause_seconds = max(0.0, float(seconds))

    def apply_settings(
        self,
        settings: PyAutoGUISettings,
        pause_override: float | None = None,
        paste_settle_seconds: float | None = None,
    ) -> None:
        self.applied_settings = settings
        self.failsafe_enabled = bool(settings.failsafe)
        effective_pause = settings.pause if pause_override is None else pause_override
        self.pause_seconds = max(0.0, float(effective_pause))
        if paste_settle_seconds is not None:
            self.paste_settle_seconds = max(0.0, float(paste_settle_seconds))

    def check_failsafe(self) -> None:
        if not self.failsafe_enabled:
            return
        self.failsafe_checks += 1
        if (
            self.failsafe_on_check_call is not None
            and self.failsafe_checks >= self.failsafe_on_check_call
        ):
            raise FailSafeTriggered("Failsafe simulado acionado.")

    def get_mouse_position(self) -> tuple[int, int]:
        return self.simulated_position

    def click(self, x: int, y: int, click_type: str, duration: float) -> None:
        self.actions.append(
            {"action": "click", "x": x, "y": y, "click_type": click_type, "duration": duration}
        )

    def move_to(self, x: int, y: int, duration: float) -> None:
        self.actions.append({"action": "move_to", "x": x, "y": y, "duration": duration})

    def drag_to(
        self,
        start_x: int,
        start_y: int,
        end_x: int,
        end_y: int,
        button: str,
        duration: float,
    ) -> None:
        self.actions.append(
            {
                "action": "drag_to",
                "start_x": start_x,
                "start_y": start_y,
                "end_x": end_x,
                "end_y": end_y,
                "button": button,
                "duration": duration,
            }
        )

    def scroll(self, amount: int, x: int | None, y: int | None) -> None:
        self.actions.append({"action": "scroll", "amount": amount, "x": x, "y": y})

    def paste_utf8(self, text: str) -> None:
        self.actions.append({"action": "paste_utf8", "text": text})

    def write_ascii(self, text: str, interval: float) -> None:
        self.actions.append({"action": "write_ascii", "text": text, "interval": interval})

    def press_keys(self, keys: list[str], presses: int) -> None:
        self.actions.append({"action": "press_keys", "keys": list(keys), "presses": presses})


EventKind = Literal["countdown", "iteration_start", "block_start", "status", "finished"]
FinishStatus = Literal["completed", "stopped", "failsafe", "error"]


@dataclass(frozen=True)
class ExecutionEvent:
    kind: EventKind
    message: str = ""
    remaining_seconds: int = 0
    iteration_index: int = 0
    total_iterations: int = 0
    row_number: int | None = None
    block_index: int | None = None
    finish_status: FinishStatus | None = None


def validate_before_execution(
    project: AutomationProject,
    matrix: SpreadsheetMatrix | None,
) -> tuple[list[str], list[IndexedRow]]:
    """Valida blocos, placeholders, configurações e resolve linhas antes de iniciar execução."""
    errors: list[str] = []

    if not project.blocks:
        errors.append("Adicione ao menos 1 bloco à sequência antes de executar.")

    errors.extend(project.execution.validate())

    for idx, block in enumerate(project.blocks, start=1):
        for err in block.validate():
            errors.append(f"Bloco #{idx}: {err}")

    uses_any_placeholder = any(
        isinstance(b, TypeTextBlock) and len(b.placeholders()) > 0 for b in project.blocks
    )
    if uses_any_placeholder:
        if matrix is None:
            errors.append(
                "Há blocos 'Digitar Texto' com placeholders {Coluna}, mas nenhuma planilha está carregada."
            )
        else:
            missing = find_missing_placeholders(project.blocks, matrix.headers)
            for block_idx, col_name in missing:
                errors.append(
                    f"Bloco #{block_idx}: coluna '{{{col_name}}}' não existe na planilha carregada."
                )

    resolved_rows: list[IndexedRow] = []
    needs_spreadsheet_rows = project.execution.mode == "spreadsheet" or (
        uses_any_placeholder and matrix is not None and project.spreadsheet is not None
    )
    if needs_spreadsheet_rows:
        if matrix is None or project.spreadsheet is None:
            errors.append("Carregue uma planilha (.xlsx ou .csv) para usar o modo Planilha.")
        else:
            errors.extend(
                project.spreadsheet.validate(
                    total_rows=matrix.total_rows,
                    available_headers=matrix.headers,
                )
            )
            if not errors:
                try:
                    resolved_rows = resolve_rows(matrix, project.spreadsheet)
                except SpreadsheetError as exc:
                    errors.append(str(exc))
                else:
                    if len(resolved_rows) == 0:
                        errors.append(
                            "Nenhuma linha corresponde ao intervalo e filtros configurados (0 linhas selecionadas)."
                        )

    return errors, resolved_rows


class AutomationExecutor:
    """Executor em thread dedicada com delays interrompíveis e verificação contínua de failsafe."""

    def __init__(
        self,
        backend: AutomationBackend,
        on_event: Callable[[ExecutionEvent], None],
        slice_seconds: float = 0.05,
        time_scale: float = 1.0,
    ) -> None:
        self._backend = backend
        self._on_event = on_event
        self._slice_seconds = max(0.005, float(slice_seconds))
        self._time_scale = max(0.0, float(time_scale))
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    @property
    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def stop(self) -> None:
        """Sinaliza parada imediata para a thread de execução."""
        self._stop_event.set()

    def join(self, timeout: float | None = None) -> None:
        if self._thread is not None:
            self._thread.join(timeout=timeout)

    def start(
        self,
        project: AutomationProject,
        matrix: SpreadsheetMatrix | None = None,
        skip_countdown: bool = False,
        preferences: AppPreferences | None = None,
    ) -> list[str]:
        """Valida e inicia a execução em thread separada. Retorna erros se houver."""
        if self.is_running:
            return ["Já existe uma automação em execução."]

        errors, resolved_rows = validate_before_execution(project, matrix)
        if errors:
            return errors

        self._stop_event.clear()
        # Cópia defensiva de referências essenciais para a thread
        blocks = list(project.blocks)
        exec_cfg = project.execution
        prefs = preferences or AppPreferences()
        countdown = 0 if skip_countdown else exec_cfg.countdown_seconds

        self._thread = threading.Thread(
            target=self._run_worker,
            args=(
                blocks,
                exec_cfg.mode,
                exec_cfg.repeat_count,
                countdown,
                exec_cfg.pause_seconds,
                prefs,
                resolved_rows,
            ),
            name="PyAutoGUI-UI-Executor",
            daemon=True,
        )
        self._thread.start()
        return []

    def _interruptible_wait(self, seconds: float) -> bool:
        """Aguarda `seconds` em fatias curtas checando stop_event e failsafe. Retorna False se parado."""
        scaled = float(seconds) * self._time_scale
        if scaled <= 0:
            self._backend.check_failsafe()
            return not self._stop_event.is_set()

        deadline = time.monotonic() + scaled
        while True:
            if self._stop_event.is_set():
                return False
            self._backend.check_failsafe()
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return True
            step = min(self._slice_seconds, remaining)
            if self._stop_event.wait(step):
                return False

    def _execute_block(self, block: ActionBlock, row_values: dict[str, str] | None) -> bool:
        """Executa um único bloco. Retorna False se interrompido por stop_event."""
        self._backend.check_failsafe()
        if self._stop_event.is_set():
            return False

        if isinstance(block, ClickBlock):
            self._backend.click(block.x, block.y, block.click_type, block.duration)
        elif isinstance(block, MoveBlock):
            self._backend.move_to(block.x, block.y, block.duration)
        elif isinstance(block, DragBlock):
            self._backend.drag_to(
                block.start_x,
                block.start_y,
                block.end_x,
                block.end_y,
                block.button,
                block.duration,
            )
        elif isinstance(block, ScrollBlock):
            pos_x = block.x if block.use_position else None
            pos_y = block.y if block.use_position else None
            self._backend.scroll(block.signed_amount(), pos_x, pos_y)
        elif isinstance(block, TypeTextBlock):
            resolved_text = (
                interpolate_template(block.text, row_values)
                if row_values is not None and block.placeholders()
                else block.text
            )
            if block.input_mode == "paste_utf8":
                self._backend.paste_utf8(resolved_text)
            else:
                self._backend.write_ascii(resolved_text, block.interval)
        elif isinstance(block, HotkeyBlock):
            self._backend.press_keys(block.keys, block.presses)
        elif isinstance(block, WaitBlock):
            return self._interruptible_wait(block.to_seconds())

        return not self._stop_event.is_set()

    def _run_worker(
        self,
        blocks: list[ActionBlock],
        mode: str,
        repeat_count: int,
        countdown_seconds: int,
        pause_seconds: float,
        preferences: AppPreferences,
        resolved_rows: list[IndexedRow],
    ) -> None:
        finish_status: FinishStatus = "completed"
        finish_message = ""
        completed_iterations = 0
        last_block_index: int | None = None

        if mode == "spreadsheet":
            iterations: list[IndexedRow | None] = list(resolved_rows)
        elif mode == "fixed_loop":
            if resolved_rows:
                # Respeita o limite de repetições do loop iterando sobre as linhas selecionadas da planilha
                iterations = [resolved_rows[i % len(resolved_rows)] for i in range(repeat_count)]
            else:
                iterations = [None] * repeat_count
        else:
            iterations = [resolved_rows[0]] if resolved_rows else [None]

        total_iterations = len(iterations)

        try:
            self._backend.apply_settings(
                preferences.pyautogui,
                pause_override=pause_seconds,
                paste_settle_seconds=preferences.paste_settle_seconds,
            )

            # Contagem regressiva configurável (1s a 10s)
            for remaining in range(countdown_seconds, 0, -1):
                self._on_event(
                    ExecutionEvent(
                        kind="countdown",
                        remaining_seconds=remaining,
                        total_iterations=total_iterations,
                        message=f"Iniciando em {remaining}s...",
                    )
                )
                if not self._interruptible_wait(1.0):
                    finish_status = "stopped"
                    finish_message = "Execução interrompida pelo usuário durante a contagem regressiva."
                    return

            # Loop principal de iterações e blocos
            for iter_idx, indexed_row in enumerate(iterations, start=1):
                if self._stop_event.is_set():
                    finish_status = "stopped"
                    finish_message = (
                        f"Execução interrompida pelo usuário "
                        f"(após {completed_iterations} de {total_iterations})."
                    )
                    return

                row_num = indexed_row.row_number if indexed_row is not None else None
                row_vals = indexed_row.values if indexed_row is not None else None

                if mode == "spreadsheet" and row_num is not None:
                    iter_msg = f"Registro {iter_idx} de {total_iterations} — Linha {row_num} da planilha"
                elif mode == "fixed_loop" and row_num is not None:
                    iter_msg = f"Repetição {iter_idx} de {total_iterations} — Linha {row_num} da planilha"
                elif mode == "fixed_loop":
                    iter_msg = f"Repetição {iter_idx} de {total_iterations}"
                elif row_num is not None:
                    iter_msg = f"Execução única (1 de 1) — Linha {row_num} da planilha"
                else:
                    iter_msg = "Execução única (1 de 1)"

                self._on_event(
                    ExecutionEvent(
                        kind="iteration_start",
                        iteration_index=iter_idx,
                        total_iterations=total_iterations,
                        row_number=row_num,
                        message=iter_msg,
                    )
                )

                for b_idx, block in enumerate(blocks):
                    last_block_index = b_idx
                    self._on_event(
                        ExecutionEvent(
                            kind="block_start",
                            iteration_index=iter_idx,
                            total_iterations=total_iterations,
                            row_number=row_num,
                            block_index=b_idx,
                            message=f"Bloco #{b_idx + 1}: {block.summary()}",
                        )
                    )
                    if not self._execute_block(block, row_vals):
                        finish_status = "stopped"
                        finish_message = (
                            f"Execução interrompida pelo usuário no bloco #{b_idx + 1} "
                            f"(iteração {iter_idx} de {total_iterations})."
                        )
                        return

                completed_iterations = iter_idx

            if mode == "spreadsheet":
                finish_message = f"Execução concluída: {completed_iterations} linha(s) processada(s) com sucesso."
            elif mode == "fixed_loop":
                finish_message = f"Execução concluída: {completed_iterations} repetição(ões) executada(s)."
            else:
                finish_message = "Execução concluída com sucesso."

        except FailSafeTriggered:
            finish_status = "failsafe"
            bloco_txt = f" no bloco #{last_block_index + 1}" if last_block_index is not None else ""
            finish_message = (
                f"Execução interrompida pelo failsafe do PyAutoGUI{bloco_txt} "
                f"(cursor movido ao canto da tela)."
            )
        except Exception as exc:
            finish_status = "error"
            bloco_txt = f" no bloco #{last_block_index + 1}" if last_block_index is not None else ""
            finish_message = f"Erro durante a execução{bloco_txt}: {exc}"
        finally:
            self._on_event(
                ExecutionEvent(
                    kind="finished",
                    finish_status=finish_status,
                    iteration_index=completed_iterations,
                    total_iterations=total_iterations,
                    block_index=last_block_index,
                    message=finish_message,
                )
            )
