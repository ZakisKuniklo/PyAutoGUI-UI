"""Leitura de planilhas (.xlsx e .csv), matriz interna, intervalo e filtros condicionais."""

from __future__ import annotations

import csv
import datetime as dt
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from ..models.blocks import ActionBlock, PLACEHOLDER_PATTERN, TypeTextBlock
from ..models.project import FilterRule, SpreadsheetConfig


class SpreadsheetError(Exception):
    """Erro ao ler, interpretar ou filtrar uma planilha."""


@dataclass(frozen=True)
class IndexedRow:
    """Linha de dados preservando seu índice 1-based original na matriz."""

    row_number: int
    values: dict[str, str]


@dataclass
class SpreadsheetMatrix:
    """Matriz interna normalizada de uma planilha carregada em memória."""

    file_path: str
    file_type: Literal["xlsx", "csv"]
    sheet_names: list[str]
    sheet_name: str | None
    has_header: bool
    headers: list[str]
    rows: list[list[str]]

    @property
    def total_rows(self) -> int:
        return len(self.rows)

    @property
    def total_columns(self) -> int:
        return len(self.headers)

    def row_as_dict(self, row_index_zero_based: int) -> dict[str, str]:
        row = self.rows[row_index_zero_based]
        return {
            header: (row[col_idx] if col_idx < len(row) else "")
            for col_idx, header in enumerate(self.headers)
        }

    def preview_rows(self, limit: int = 4) -> list[list[str]]:
        return self.rows[: max(0, limit)]


def normalize_cell(value: Any) -> str:
    """Converte qualquer valor de célula para string limpa (RN-05: None -> '')."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "True" if value else "False"
    if isinstance(value, float):
        if value.is_integer():
            return str(int(value))
        return str(value)
    if isinstance(value, dt.datetime):
        if value.hour == 0 and value.minute == 0 and value.second == 0 and value.microsecond == 0:
            return value.strftime("%Y-%m-%d")
        return value.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(value, dt.date):
        return value.strftime("%Y-%m-%d")
    return str(value).replace("\r\n", "\n").replace("\r", "\n")


def normalize_headers(raw_headers: list[str]) -> list[str]:
    """Normaliza cabeçalhos: vazios -> Coluna_N; duplicados -> sufixo _2, _3... (RN-04)."""
    normalized: list[str] = []
    used: set[str] = set()

    for idx, raw in enumerate(raw_headers, start=1):
        base = raw.strip() if isinstance(raw, str) else ""
        if not base:
            base = f"Coluna_{idx}"

        candidate = base
        suffix = 2
        while candidate in used:
            candidate = f"{base}_{suffix}"
            suffix += 1
        used.add(candidate)
        normalized.append(candidate)

    return normalized


def _strip_trailing_empty_rows(rows: list[list[str]]) -> list[list[str]]:
    trimmed = list(rows)
    while trimmed and all(cell.strip() == "" for cell in trimmed[-1]):
        trimmed.pop()
    return trimmed


def _strip_trailing_empty_columns(rows: list[list[str]]) -> list[list[str]]:
    if not rows:
        return []
    width = len(rows[0])
    while width > 0 and all(row[width - 1].strip() == "" for row in rows):
        width -= 1
    if width == 0:
        return []
    if width == len(rows[0]):
        return rows
    return [row[:width] for row in rows]


def _pad_rows(rows: list[list[str]]) -> list[list[str]]:
    if not rows:
        return []
    width = max(len(r) for r in rows)
    if width == 0:
        return []
    return [r + [""] * (width - len(r)) for r in rows]


def _read_xlsx(path: Path, sheet_name: str | None) -> tuple[list[str], str, list[list[str]]]:
    try:
        import openpyxl
    except ImportError as exc:
        raise SpreadsheetError(
            "A biblioteca 'openpyxl' não está instalada. Instale com: pip install openpyxl"
        ) from exc

    try:
        # read_only=False evita truncamento por metadado 'dimension' desatualizado e permite checar linhas ocultas
        wb = openpyxl.load_workbook(path, read_only=False, data_only=True)
    except Exception as exc:
        raise SpreadsheetError(f"Não foi possível abrir o arquivo Excel '{path.name}': {exc}") from exc

    try:
        sheet_names = list(wb.sheetnames)
        if not sheet_names:
            raise SpreadsheetError("O arquivo Excel não contém nenhuma aba.")

        selected_sheet = sheet_name if sheet_name else sheet_names[0]
        if selected_sheet not in sheet_names:
            raise SpreadsheetError(
                f"Aba '{selected_sheet}' não encontrada em '{path.name}'. "
                f"Abas disponíveis: {', '.join(sheet_names)}."
            )

        ws = wb[selected_sheet]
        raw_rows: list[list[str]] = []
        for row_idx, row in enumerate(ws.iter_rows(values_only=True), start=1):
            row_dim = ws.row_dimensions.get(row_idx)
            if row_dim is not None and row_dim.hidden:
                continue
            raw_rows.append([normalize_cell(cell) for cell in row])
        return sheet_names, selected_sheet, raw_rows
    finally:
        wb.close()


def _detect_csv_delimiter(sample_text: str) -> str:
    first_non_empty = ""
    for line in sample_text.splitlines():
        if line.strip():
            first_non_empty = line
            break

    try:
        dialect = csv.Sniffer().sniff(sample_text[:4096], delimiters=";,\t")
        if dialect.delimiter in (";", ",", "\t"):
            return dialect.delimiter
    except csv.Error:
        pass

    if ";" in first_non_empty:
        return ";"
    return ","


def _read_csv(path: Path) -> list[list[str]]:
    raw_bytes = path.read_bytes()
    decoded_text: str | None = None
    last_error: Exception | None = None

    for encoding in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            decoded_text = raw_bytes.decode(encoding)
            break
        except UnicodeDecodeError as exc:
            last_error = exc

    if decoded_text is None:
        raise SpreadsheetError(f"Não foi possível decodificar o CSV '{path.name}': {last_error}")

    delimiter = _detect_csv_delimiter(decoded_text)
    reader = csv.reader(decoded_text.splitlines(), delimiter=delimiter)
    return [[normalize_cell(cell) for cell in row] for row in reader]


def load_spreadsheet(
    file_path: str | Path,
    sheet_name: str | None = None,
    has_header: bool = True,
) -> SpreadsheetMatrix:
    """Carrega um arquivo .xlsx ou .csv em uma SpreadsheetMatrix normalizada."""
    path = Path(file_path)
    if not path.exists() or not path.is_file():
        raise SpreadsheetError(f"Arquivo de planilha não encontrado: '{path}'.")

    suffix = path.suffix.lower()
    if suffix == ".xlsx":
        file_type: Literal["xlsx", "csv"] = "xlsx"
        sheet_names, selected_sheet, raw_rows = _read_xlsx(path, sheet_name)
    elif suffix == ".csv":
        file_type = "csv"
        sheet_names = []
        selected_sheet = None
        try:
            raw_rows = _read_csv(path)
        except SpreadsheetError:
            raise
        except Exception as exc:
            raise SpreadsheetError(f"Erro ao ler o arquivo CSV '{path.name}': {exc}") from exc
    else:
        raise SpreadsheetError(
            f"Formato não suportado: '{suffix}'. Utilize arquivos .xlsx ou .csv."
        )

    cleaned = _strip_trailing_empty_columns(_strip_trailing_empty_rows(_pad_rows(raw_rows)))
    if not cleaned:
        raise SpreadsheetError(f"A planilha '{path.name}' não possui linhas de dados.")

    if has_header:
        headers = normalize_headers(cleaned[0])
        data_rows = cleaned[1:]
    else:
        headers = [f"Coluna_{idx}" for idx in range(1, len(cleaned[0]) + 1)]
        data_rows = cleaned

    return SpreadsheetMatrix(
        file_path=str(path),
        file_type=file_type,
        sheet_names=sheet_names,
        sheet_name=selected_sheet,
        has_header=has_header,
        headers=headers,
        rows=data_rows,
    )


def matches_filter(cell_value: str, rule: FilterRule) -> bool:
    """Avalia uma regra condicional contra o valor string de uma célula."""
    cell = "" if cell_value is None else str(cell_value)
    target = rule.value

    if rule.operator == "not_empty":
        return cell.strip() != ""
    if rule.operator == "is_empty":
        return cell.strip() == ""

    if not rule.case_sensitive:
        cell_cmp = cell.casefold()
        target_cmp = target.casefold()
    else:
        cell_cmp = cell
        target_cmp = target

    if rule.operator == "equals":
        return cell_cmp == target_cmp
    if rule.operator == "not_equals":
        return cell_cmp != target_cmp
    if rule.operator == "contains":
        return target_cmp in cell_cmp
    if rule.operator == "not_contains":
        return target_cmp not in cell_cmp
    raise SpreadsheetError(f"Operador de filtro desconhecido: '{rule.operator}'.")


def resolve_rows(
    matrix: SpreadsheetMatrix,
    config: SpreadsheetConfig | None = None,
) -> list[IndexedRow]:
    """Aplica primeiro o intervalo 1-based e depois os filtros condicionais AND (RN-10)."""
    total = matrix.total_rows
    if total == 0:
        return []

    start = 1 if (config is None or config.row_start is None) else config.row_start
    end = total if (config is None or config.row_end is None) else config.row_end

    if start < 1 or end < 1:
        raise SpreadsheetError("Linha inicial e linha final devem ser maiores ou iguais a 1.")
    if start > total or end > total:
        raise SpreadsheetError(
            f"Intervalo ({start}–{end}) excede o total de linhas da planilha ({total})."
        )
    if start > end:
        raise SpreadsheetError(
            f"Linha inicial ({start}) não pode ser maior que a linha final ({end})."
        )

    filters = list(config.filters) if config is not None else []
    for rule in filters:
        if rule.column not in matrix.headers:
            raise SpreadsheetError(
                f"Coluna '{rule.column}' usada no filtro não existe na planilha atual."
            )

    selected: list[IndexedRow] = []
    for row_number in range(start, end + 1):
        row_dict = matrix.row_as_dict(row_number - 1)
        if all(matches_filter(row_dict.get(rule.column, ""), rule) for rule in filters):
            selected.append(IndexedRow(row_number=row_number, values=row_dict))

    return selected


def interpolate_template(template: str, row_values: dict[str, str]) -> str:
    """Substitui placeholders {Coluna} pelos valores da linha (RN-05: None -> '')."""

    def _replace(match: Any) -> str:
        col_name = match.group(1).strip()
        if col_name not in row_values:
            raise KeyError(col_name)
        val = row_values[col_name]
        return "" if val is None else str(val)

    return PLACEHOLDER_PATTERN.sub(_replace, template)


def find_missing_placeholders(
    blocks: list[ActionBlock],
    available_headers: list[str] | None,
) -> list[tuple[int, str]]:
    """Retorna lista de (indice_1_based_bloco, coluna_ausente) para placeholders inválidos."""
    headers_set = set(available_headers or [])
    missing: list[tuple[int, str]] = []
    for idx, block in enumerate(blocks, start=1):
        if isinstance(block, TypeTextBlock):
            for col in block.placeholders():
                if col not in headers_set:
                    missing.append((idx, col))
    return missing
