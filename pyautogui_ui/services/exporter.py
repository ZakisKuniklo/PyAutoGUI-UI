"""Gerador de scripts Python standalone (.py) multiplataforma (Windows e Linux)."""

from __future__ import annotations

import ast
from pathlib import Path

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


def _uses_paste_utf8(blocks: list[ActionBlock]) -> bool:
    return any(isinstance(b, TypeTextBlock) and b.input_mode == "paste_utf8" for b in blocks)


def _uses_placeholders(blocks: list[ActionBlock]) -> bool:
    return any(isinstance(b, TypeTextBlock) and len(b.placeholders()) > 0 for b in blocks)


def _render_block_lines(block: ActionBlock, indent: str, has_row_context: bool) -> list[str]:
    lines: list[str] = []

    if isinstance(block, ClickBlock):
        if block.click_type == "double_left":
            if block.duration > 0:
                lines.append(f"{indent}pyautogui.doubleClick({block.x}, {block.y}, duration={block.duration!r})")
            else:
                lines.append(f"{indent}pyautogui.doubleClick({block.x}, {block.y})")
        else:
            btn = "left" if block.click_type == "left" else "right"
            if block.duration > 0:
                lines.append(
                    f"{indent}pyautogui.click({block.x}, {block.y}, button={btn!r}, duration={block.duration!r})"
                )
            else:
                lines.append(f"{indent}pyautogui.click({block.x}, {block.y}, button={btn!r})")

    elif isinstance(block, MoveBlock):
        lines.append(f"{indent}pyautogui.moveTo({block.x}, {block.y}, duration={block.duration!r})")

    elif isinstance(block, DragBlock):
        lines.append(f"{indent}pyautogui.moveTo({block.start_x}, {block.start_y})")
        lines.append(
            f"{indent}pyautogui.dragTo({block.end_x}, {block.end_y}, "
            f"duration={block.duration!r}, button={block.button!r})"
        )

    elif isinstance(block, ScrollBlock):
        signed = block.signed_amount()
        if block.use_position and block.x is not None and block.y is not None:
            lines.append(f"{indent}pyautogui.scroll({signed}, x={block.x}, y={block.y})")
        else:
            lines.append(f"{indent}pyautogui.scroll({signed})")

    elif isinstance(block, TypeTextBlock):
        if has_row_context and block.placeholders():
            expr = f"interpolate({block.text!r}, row)"
        else:
            expr = repr(block.text)

        if block.input_mode == "paste_utf8":
            lines.append(f"{indent}paste_text({expr})")
        else:
            effective_interval = max(float(block.interval), MIN_ASCII_KEY_INTERVAL)
            lines.append(f"{indent}pyautogui.write({expr}, interval={effective_interval!r})")

    elif isinstance(block, HotkeyBlock):
        if len(block.keys) == 1:
            if block.presses > 1:
                lines.append(f"{indent}pyautogui.press({block.keys[0]!r}, presses={block.presses})")
            else:
                lines.append(f"{indent}pyautogui.press({block.keys[0]!r})")
        else:
            args = ", ".join(repr(k) for k in block.keys)
            if block.presses > 1:
                lines.append(f"{indent}for _ in range({block.presses}):")
                lines.append(f"{indent}    pyautogui.hotkey({args})")
            else:
                lines.append(f"{indent}pyautogui.hotkey({args})")

    elif isinstance(block, WaitBlock):
        seconds = block.to_seconds()
        unit_comment = f"# {block.summary()}"
        lines.append(f"{indent}wait_with_failsafe({seconds!r})  {unit_comment}")

    return lines


def export_python_script(
    project: AutomationProject,
    preferences: AppPreferences | None = None,
) -> str:
    """Gera o código-fonte Python standalone equivalente ao projeto."""
    if not project.blocks:
        raise ValueError("Não há blocos na sequência para exportar.")

    prefs = preferences or AppPreferences()
    pg = prefs.pyautogui
    pg_defaults = PyAutoGUISettings()

    use_paste = _uses_paste_utf8(project.blocks)
    has_placeholders = _uses_placeholders(project.blocks)
    use_spreadsheet = project.spreadsheet is not None and (
        project.execution.mode == "spreadsheet" or has_placeholders
    )
    use_interpolate = use_spreadsheet and has_placeholders
    sheet_cfg = project.spreadsheet if use_spreadsheet else None
    sheet_ext = Path(sheet_cfg.file_path).suffix.lower() if sheet_cfg is not None else ""

    lines: list[str] = [
        '"""',
        f"Script exportado pelo PyAutoGUI-UI — Projeto: {project.name}",
        "Compatível com Windows e Linux (X11).",
        "Parada de emergência: mova o cursor do mouse para um canto da tela (FAILSAFE).",
        '"""',
        "",
        "from __future__ import annotations",
        "",
    ]

    if use_spreadsheet:
        if sheet_ext != ".xlsx":
            lines.append("import csv")
        lines.append("import datetime as dt")
        lines.append("from pathlib import Path")
    if use_interpolate:
        lines.append("import re")
    lines.append("import time")
    if use_paste:
        lines.append("import tkinter as tk")
    lines.append("")
    if use_spreadsheet and sheet_ext == ".xlsx":
        lines.append("import openpyxl")
    lines.append("import pyautogui")
    lines.append("")
    lines.append("# Parada de emergência do PyAutoGUI")
    lines.append(f"pyautogui.FAILSAFE = {bool(pg.failsafe)!r}")
    lines.append("")
    lines.append("# Configurações editáveis")
    lines.append(f"COUNTDOWN_SECONDS = {project.execution.countdown_seconds}")
    lines.append(f"PAUSE_SECONDS = {float(project.execution.pause_seconds)!r}")
    lines.append("pyautogui.PAUSE = PAUSE_SECONDS")
    if float(pg.minimum_duration) != pg_defaults.minimum_duration:
        lines.append(f"pyautogui.MINIMUM_DURATION = {float(pg.minimum_duration)!r}")
    if float(pg.minimum_sleep) != pg_defaults.minimum_sleep:
        lines.append(f"pyautogui.MINIMUM_SLEEP = {float(pg.minimum_sleep)!r}")
    if float(pg.darwin_catch_up_time) != pg_defaults.darwin_catch_up_time:
        lines.append(f"pyautogui.DARWIN_CATCH_UP_TIME = {float(pg.darwin_catch_up_time)!r}")
    if bool(pg.log_screenshots) != pg_defaults.log_screenshots:
        lines.append(f"pyautogui.LOG_SCREENSHOTS = {bool(pg.log_screenshots)!r}")
    if int(pg.log_screenshots_limit) != pg_defaults.log_screenshots_limit:
        lines.append(f"pyautogui.LOG_SCREENSHOTS_LIMIT = {int(pg.log_screenshots_limit)!r}")
    if project.execution.mode == "fixed_loop":
        lines.append(f"REPEAT_COUNT = {project.execution.repeat_count}")

    if sheet_cfg is not None:
        normalized_path = str(Path(sheet_cfg.file_path))
        lines.append(f"SPREADSHEET_PATH = Path({normalized_path!r})")
        lines.append(f"SHEET_NAME = {sheet_cfg.sheet_name!r}")
        lines.append(f"HAS_HEADER = {sheet_cfg.has_header!r}")
        lines.append(f"ROW_START = {sheet_cfg.row_start!r}")
        lines.append(f"ROW_END = {sheet_cfg.row_end!r}")
        filters_literal = [f.to_dict() for f in sheet_cfg.filters]
        lines.append(f"FILTERS = {filters_literal!r}")

    lines.extend(
        [
            "",
            "",
            "def wait_with_failsafe(seconds: float) -> None:",
            '    """Aguarda em fatias curtas checando continuamente o failsafe do PyAutoGUI."""',
            "    deadline = time.monotonic() + float(seconds)",
            "    while True:",
            "        if pyautogui.FAILSAFE:",
            "            pyautogui.failSafeCheck()",
            "        remaining = deadline - time.monotonic()",
            "        if remaining <= 0:",
            "            break",
            "        time.sleep(min(0.05, remaining))",
        ]
    )

    if use_paste:
        lines.extend(
            [
                "",
                "",
                "def paste_text(text: str) -> None:",
                '    """Cola texto UTF-8 via área de transferência do Tkinter (Windows e Linux/X11)."""',
                "    root = tk.Tk()",
                "    root.withdraw()",
                "    try:",
                "        root.clipboard_clear()",
                "        root.clipboard_append(text)",
                "        root.update()",
                "        wait_with_failsafe(0.03)",
                '        pyautogui.hotkey("ctrl", "v", interval=0.02)',
                "        # Pausa curta para o app destino (Windows 11 / X11) concluir a leitura",
                f"        wait_with_failsafe({float(prefs.paste_settle_seconds)!r})",
                "    finally:",
                "        root.destroy()",
            ]
        )

    if use_interpolate:
        lines.extend(
            [
                "",
                "",
                'PLACEHOLDER_RE = re.compile(r"\\{([^{}]+)\\}")',
                "",
                "",
                "def interpolate(template: str, row: dict[str, str]) -> str:",
                '    """Substitui {Coluna} pelos dados da linha preservando vazio como string vazia."""',
                "    def _sub(match: re.Match[str]) -> str:",
                "        col = match.group(1).strip()",
                '        return str(row.get(col, ""))',
                "    return PLACEHOLDER_RE.sub(_sub, template)",
            ]
        )

    if sheet_cfg is not None:
        lines.extend(
            [
                "",
                "",
                "def _normalize_cell(value) -> str:",
                "    if value is None:",
                '        return ""',
                "    if isinstance(value, bool):",
                '        return "True" if value else "False"',
                "    if isinstance(value, float):",
                "        return str(int(value)) if value.is_integer() else str(value)",
                "    if isinstance(value, dt.datetime):",
                "        if value.hour == 0 and value.minute == 0 and value.second == 0:",
                '            return value.strftime("%Y-%m-%d")',
                '        return value.strftime("%Y-%m-%d %H:%M:%S")',
                "    if isinstance(value, dt.date):",
                '        return value.strftime("%Y-%m-%d")',
                "    return str(value)",
                "",
                "",
                "def _normalize_headers(raw_headers: list[str]) -> list[str]:",
                "    result: list[str] = []",
                "    used: set[str] = set()",
                "    for idx, raw in enumerate(raw_headers, start=1):",
                '        base = raw.strip() if raw else f"Coluna_{idx}"',
                "        candidate = base",
                "        suffix = 2",
                "        while candidate in used:",
                '            candidate = f"{base}_{suffix}"',
                "            suffix += 1",
                "        used.add(candidate)",
                "        result.append(candidate)",
                "    return result",
                "",
                "",
                "def _matches_filter(cell_value: str, rule: dict) -> bool:",
                '    op = rule["operator"]',
                '    if op == "not_empty":',
                '        return cell_value.strip() != ""',
                '    if op == "is_empty":',
                '        return cell_value.strip() == ""',
                '    target = str(rule.get("value", ""))',
                '    if not rule.get("case_sensitive", False):',
                "        cell_cmp = cell_value.casefold()",
                "        target_cmp = target.casefold()",
                "    else:",
                "        cell_cmp = cell_value",
                "        target_cmp = target",
                '    if op == "equals":',
                "        return cell_cmp == target_cmp",
                '    if op == "not_equals":',
                "        return cell_cmp != target_cmp",
                '    if op == "contains":',
                "        return target_cmp in cell_cmp",
                '    if op == "not_contains":',
                "        return target_cmp not in cell_cmp",
                "    return False",
                "",
                "",
                "def load_filtered_rows() -> list[tuple[int, dict[str, str]]]:",
                '    """Carrega a planilha do disco, aplica intervalo 1-based e filtros AND."""',
            ]
        )

        if sheet_ext == ".xlsx":
            lines.extend(
                [
                    "    wb = openpyxl.load_workbook(SPREADSHEET_PATH, read_only=False, data_only=True)",
                    "    try:",
                    "        sheet = SHEET_NAME or wb.sheetnames[0]",
                    "        ws = wb[sheet]",
                    "        raw_rows = []",
                    "        for r_idx, r in enumerate(ws.iter_rows(values_only=True), start=1):",
                    "            dim = ws.row_dimensions.get(r_idx)",
                    "            if dim is not None and dim.hidden:",
                    "                continue",
                    "            raw_rows.append([_normalize_cell(c) for c in r])",
                    "    finally:",
                    "        wb.close()",
                ]
            )
        else:
            lines.extend(
                [
                    "    raw_bytes = SPREADSHEET_PATH.read_bytes()",
                    "    text = None",
                    '    for enc in ("utf-8-sig", "cp1252", "latin-1"):',
                    "        try:",
                    "            text = raw_bytes.decode(enc)",
                    "            break",
                    "        except UnicodeDecodeError:",
                    "            continue",
                    '    if text is None:',
                    '        raise RuntimeError("Não foi possível decodificar o arquivo CSV.")',
                    '    first_line = next((ln for ln in text.splitlines() if ln.strip()), "")',
                    '    delimiter = ";" if ";" in first_line else ","',
                    "    raw_rows = [[_normalize_cell(c) for c in r] for r in csv.reader(text.splitlines(), delimiter=delimiter)]",
                ]
            )

        lines.extend(
            [
                "    width = max((len(r) for r in raw_rows), default=0)",
                '    padded = [r + [""] * (width - len(r)) for r in raw_rows]',
                '    while padded and all(c.strip() == "" for c in padded[-1]):',
                "        padded.pop()",
                '    while width > 0 and padded and all(r[width - 1].strip() == "" for r in padded):',
                "        width -= 1",
                "    padded = [r[:width] for r in padded] if width > 0 else []",
                "    if not padded:",
                "        return []",
                "    if HAS_HEADER:",
                "        headers = _normalize_headers(padded[0])",
                "        data_rows = padded[1:]",
                "    else:",
                '        headers = [f"Coluna_{i}" for i in range(1, width + 1)]',
                "        data_rows = padded",
                "    start = ROW_START or 1",
                "    end = ROW_END or len(data_rows)",
                "    selected: list[tuple[int, dict[str, str]]] = []",
                "    for row_num in range(start, min(end, len(data_rows)) + 1):",
                "        row_vals = data_rows[row_num - 1]",
                "        row_dict = {h: row_vals[idx] for idx, h in enumerate(headers)}",
                '        if all(_matches_filter(row_dict.get(f["column"], ""), f) for f in FILTERS):',
                "            selected.append((row_num, row_dict))",
                "    return selected",
            ]
        )

    # Corpo principal
    lines.extend(
        [
            "",
            "",
            "def run_automation() -> None:",
            "    for sec in range(COUNTDOWN_SECONDS, 0, -1):",
            '        print(f"Iniciando em {sec}s... (mova o mouse ao canto da tela para abortar)")',
            "        wait_with_failsafe(1.0)",
            "",
        ]
    )

    if project.execution.mode == "single":
        if use_spreadsheet:
            lines.append("    rows = load_filtered_rows()")
            lines.append("    if not rows:")
            lines.append('        print("Nenhuma linha encontrada após aplicar intervalo e filtros.")')
            lines.append("        return")
            lines.append("    row_num, row = rows[0]")
            lines.append('    print(f"Execução única (Linha {row_num})...")')
        for idx, block in enumerate(project.blocks, start=1):
            lines.append(f"    # Bloco #{idx}: {block.summary()}")
            lines.extend(_render_block_lines(block, "    ", has_row_context=use_spreadsheet))
    elif project.execution.mode == "fixed_loop":
        if use_spreadsheet:
            lines.append("    rows = load_filtered_rows()")
            lines.append("    if not rows:")
            lines.append('        print("Nenhuma linha encontrada após aplicar intervalo e filtros.")')
            lines.append("        return")
            lines.append("    for iteration in range(1, REPEAT_COUNT + 1):")
            lines.append("        row_num, row = rows[(iteration - 1) % len(rows)]")
            lines.append('        print(f"Repetição {iteration} de {REPEAT_COUNT} (Linha {row_num})...")')
        else:
            lines.append("    for iteration in range(1, REPEAT_COUNT + 1):")
            lines.append('        print(f"Executando repetição {iteration} de {REPEAT_COUNT}...")')
        for idx, block in enumerate(project.blocks, start=1):
            lines.append(f"        # Bloco #{idx}: {block.summary()}")
            lines.extend(_render_block_lines(block, "        ", has_row_context=use_spreadsheet))
    elif use_spreadsheet:
        lines.append("    rows = load_filtered_rows()")
        lines.append("    if not rows:")
        lines.append('        print("Nenhuma linha encontrada após aplicar intervalo e filtros.")')
        lines.append("        return")
        lines.append("    total = len(rows)")
        lines.append("    for idx, (row_num, row) in enumerate(rows, start=1):")
        lines.append('        print(f"Registro {idx} de {total} (Linha {row_num})...")')
        for idx, block in enumerate(project.blocks, start=1):
            lines.append(f"        # Bloco #{idx}: {block.summary()}")
            lines.extend(_render_block_lines(block, "        ", has_row_context=True))
    else:
        # Fallback caso mode == "spreadsheet" mas sem planilha vinculada
        for idx, block in enumerate(project.blocks, start=1):
            lines.append(f"    # Bloco #{idx}: {block.summary()}")
            lines.extend(_render_block_lines(block, "    ", has_row_context=False))

    lines.extend(
        [
            '    print("Automação concluída com sucesso.")',
            "",
            "",
            'if __name__ == "__main__":',
            "    try:",
            "        run_automation()",
            "    except pyautogui.FailSafeException:",
            '        print("\\nExecução interrompida pelo failsafe do PyAutoGUI (cursor no canto da tela).")',
            "    except KeyboardInterrupt:",
            '        print("\\nExecução interrompida pelo usuário (Ctrl+C).")',
            "",
        ]
    )

    code = "\n".join(lines)
    # Garantia de validade sintática do código gerado
    ast.parse(code)
    return code


def write_python_script(
    project: AutomationProject,
    output_path: str | Path,
    preferences: AppPreferences | None = None,
) -> Path:
    """Exporta e grava o script .py em disco (UTF-8)."""
    path = Path(output_path)
    if path.suffix.lower() != ".py":
        path = path.with_suffix(".py")
    code = export_python_script(project, preferences=preferences)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(code, encoding="utf-8")
    return path
