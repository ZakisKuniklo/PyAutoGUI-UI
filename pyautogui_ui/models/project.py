"""Modelos de projeto, configuração de execução, planilha e filtros condicionais."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Literal

from .blocks import ActionBlock, block_from_dict, block_to_dict
from ..i18n import t

SCHEMA_VERSION = 1

ExecutionMode = Literal["single", "fixed_loop", "spreadsheet"]
FilterOperator = Literal[
    "equals",
    "not_equals",
    "contains",
    "not_contains",
    "not_empty",
    "is_empty",
]

VALID_EXECUTION_MODES: frozenset[str] = frozenset({"single", "fixed_loop", "spreadsheet"})
VALID_FILTER_OPERATORS: frozenset[str] = frozenset(
    {"equals", "not_equals", "contains", "not_contains", "not_empty", "is_empty"}
)

FILTER_OPERATOR_LABELS: dict[str, str] = {
    "equals": "igual a",
    "not_equals": "diferente de",
    "contains": "contém",
    "not_contains": "não contém",
    "not_empty": "não está vazio",
    "is_empty": "está vazio",
}


def get_filter_operator_labels() -> dict[str, str]:
    """Retorna os rótulos traduzidos dos operadores de filtro no idioma ativo."""
    return {
        "equals": t("filter.op.equals"),
        "not_equals": t("filter.op.not_equals"),
        "contains": t("filter.op.contains"),
        "not_contains": t("filter.op.not_contains"),
        "not_empty": t("filter.op.not_empty"),
        "is_empty": t("filter.op.is_empty"),
    }


def _is_valid_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_valid_number(value: Any) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return math.isfinite(float(value))


@dataclass
class ExecutionConfig:
    mode: ExecutionMode = "single"
    repeat_count: int = 1
    countdown_seconds: int = 3
    pause_seconds: float = 0.1
    minimize_on_run: bool = False

    def validate(self) -> list[str]:
        errors: list[str] = []
        if self.mode not in VALID_EXECUTION_MODES:
            errors.append(f"Modo de execução inválido: '{self.mode}'.")
        if not _is_valid_int(self.repeat_count) or self.repeat_count < 1:
            errors.append("Número de repetições deve ser um inteiro >= 1.")
        if not _is_valid_int(self.countdown_seconds) or not (1 <= self.countdown_seconds <= 10):
            errors.append("Contagem regressiva deve ser um inteiro entre 1 e 10 segundos.")
        if not _is_valid_number(self.pause_seconds) or float(self.pause_seconds) < 0:
            errors.append("Delay padrão entre comandos (PAUSE) deve ser um número >= 0.")
        if not isinstance(self.minimize_on_run, bool):
            errors.append("Opção de minimização automática deve ser booleana.")
        return errors

    def to_dict(self) -> dict[str, Any]:
        return {
            "mode": self.mode,
            "repeat_count": self.repeat_count,
            "countdown_seconds": self.countdown_seconds,
            "pause_seconds": float(self.pause_seconds),
            "minimize_on_run": self.minimize_on_run,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ExecutionConfig:
        if not isinstance(data, dict):
            raise ValueError("Configuração 'execution' deve ser um objeto JSON.")
        raw_pause = data.get("pause_seconds", 0.1)
        if not _is_valid_number(raw_pause):
            raise ValueError("Delay padrão entre comandos (PAUSE) deve ser um número >= 0.")
        cfg = cls(
            mode=data.get("mode", "single"),
            repeat_count=data.get("repeat_count", 1),
            countdown_seconds=data.get("countdown_seconds", 3),
            pause_seconds=float(raw_pause),
            minimize_on_run=bool(data.get("minimize_on_run", False)),
        )
        errors = cfg.validate()
        if errors:
            raise ValueError("; ".join(errors))
        return cfg


@dataclass
class FilterRule:
    column: str
    operator: FilterOperator = "equals"
    value: str = ""
    case_sensitive: bool = False

    def validate(self, available_headers: list[str] | None = None) -> list[str]:
        errors: list[str] = []
        if not isinstance(self.column, str) or not self.column.strip():
            errors.append("Coluna do filtro não pode estar vazia.")
        elif available_headers is not None and self.column not in available_headers:
            errors.append(f"Coluna '{self.column}' do filtro não existe na planilha carregada.")
        if self.operator not in VALID_FILTER_OPERATORS:
            errors.append(f"Operador de filtro inválido: '{self.operator}'.")
        if not isinstance(self.value, str):
            errors.append("Valor do filtro deve ser texto.")
        if not isinstance(self.case_sensitive, bool):
            errors.append("Opção 'diferenciar maiúsculas' deve ser booleana.")
        return errors

    def summary(self) -> str:
        op_label = get_filter_operator_labels().get(self.operator, self.operator)
        if self.operator in ("not_empty", "is_empty"):
            return f"{self.column} {op_label}"
        cs = " (Aa)" if self.case_sensitive else ""
        return f'{self.column} {op_label} "{self.value}"{cs}'

    def to_dict(self) -> dict[str, Any]:
        return {
            "column": self.column,
            "operator": self.operator,
            "value": self.value,
            "case_sensitive": self.case_sensitive,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> FilterRule:
        if not isinstance(data, dict):
            raise ValueError("Cada regra de filtro deve ser um objeto JSON.")
        rule = cls(
            column=str(data.get("column", "")),
            operator=data.get("operator", "equals"),
            value=str(data.get("value", "")),
            case_sensitive=bool(data.get("case_sensitive", False)),
        )
        errors = rule.validate()
        if errors:
            raise ValueError("; ".join(errors))
        return rule


@dataclass
class SpreadsheetConfig:
    file_path: str
    sheet_name: str | None = None
    has_header: bool = True
    row_start: int | None = None
    row_end: int | None = None
    filters: list[FilterRule] = field(default_factory=list)

    def validate(
        self,
        total_rows: int | None = None,
        available_headers: list[str] | None = None,
    ) -> list[str]:
        errors: list[str] = []
        if not isinstance(self.file_path, str) or not self.file_path.strip():
            errors.append("Caminho do arquivo de planilha não informado.")
        if not isinstance(self.has_header, bool):
            errors.append("Opção '1ª linha é cabeçalho' deve ser booleana.")

        if self.row_start is not None:
            if not _is_valid_int(self.row_start) or self.row_start < 1:
                errors.append("Linha inicial deve ser um inteiro >= 1.")
            elif total_rows is not None and total_rows > 0 and self.row_start > total_rows:
                errors.append(
                    f"Linha inicial ({self.row_start}) excede o total de linhas ({total_rows})."
                )

        if self.row_end is not None:
            if not _is_valid_int(self.row_end) or self.row_end < 1:
                errors.append("Linha final deve ser um inteiro >= 1.")
            elif total_rows is not None and total_rows > 0 and self.row_end > total_rows:
                errors.append(
                    f"Linha final ({self.row_end}) excede o total de linhas ({total_rows})."
                )

        if (
            self.row_start is not None
            and self.row_end is not None
            and _is_valid_int(self.row_start)
            and _is_valid_int(self.row_end)
            and self.row_start > self.row_end
        ):
            errors.append(
                f"Linha inicial ({self.row_start}) não pode ser maior que a linha final ({self.row_end})."
            )

        for rule in self.filters:
            errors.extend(rule.validate(available_headers=available_headers))
        return errors

    def to_dict(self) -> dict[str, Any]:
        return {
            "file_path": self.file_path,
            "sheet_name": self.sheet_name,
            "has_header": self.has_header,
            "row_start": self.row_start,
            "row_end": self.row_end,
            "filters": [f.to_dict() for f in self.filters],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SpreadsheetConfig:
        if not isinstance(data, dict):
            raise ValueError("Configuração 'spreadsheet' deve ser um objeto JSON ou null.")
        raw_filters = data.get("filters", [])
        if not isinstance(raw_filters, list):
            raise ValueError("Campo 'filters' deve ser uma lista.")
        cfg = cls(
            file_path=str(data.get("file_path", "")),
            sheet_name=data.get("sheet_name"),
            has_header=bool(data.get("has_header", True)),
            row_start=data.get("row_start"),
            row_end=data.get("row_end"),
            filters=[FilterRule.from_dict(item) for item in raw_filters],
        )
        errors = cfg.validate()
        if errors:
            raise ValueError("; ".join(errors))
        return cfg


@dataclass
class AutomationProject:
    name: str = "Sem título"
    execution: ExecutionConfig = field(default_factory=ExecutionConfig)
    spreadsheet: SpreadsheetConfig | None = None
    blocks: list[ActionBlock] = field(default_factory=list)
    schema_version: int = SCHEMA_VERSION

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "name": self.name,
            "execution": self.execution.to_dict(),
            "spreadsheet": self.spreadsheet.to_dict() if self.spreadsheet is not None else None,
            "blocks": [block_to_dict(b) for b in self.blocks],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> AutomationProject:
        if not isinstance(data, dict):
            raise ValueError("O arquivo de projeto deve conter um objeto JSON.")
        version = data.get("schema_version")
        if version != SCHEMA_VERSION:
            raise ValueError(
                f"Versão de esquema incompatível: esperado {SCHEMA_VERSION}, recebido {version!r}."
            )
        raw_blocks = data.get("blocks")
        if not isinstance(raw_blocks, list):
            raise ValueError("Campo 'blocks' ausente ou inválido (esperado lista).")

        execution = ExecutionConfig.from_dict(data.get("execution", {}))
        raw_sheet = data.get("spreadsheet")
        spreadsheet = SpreadsheetConfig.from_dict(raw_sheet) if raw_sheet is not None else None
        blocks = [block_from_dict(item) for item in raw_blocks]

        return cls(
            name=str(data.get("name") or "Sem título"),
            execution=execution,
            spreadsheet=spreadsheet,
            blocks=blocks,
            schema_version=SCHEMA_VERSION,
        )
