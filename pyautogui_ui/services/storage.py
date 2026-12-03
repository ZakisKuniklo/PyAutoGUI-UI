"""Serialização e carregamento de projetos de automação em formato JSON versionado."""

from __future__ import annotations

import json
from pathlib import Path

from ..models.project import AutomationProject


class StorageError(Exception):
    """Erro ao salvar ou carregar um arquivo de projeto .json."""


def save_project(project: AutomationProject, file_path: str | Path) -> Path:
    """Grava o AutomationProject em disco como JSON UTF-8 estruturado."""
    path = Path(file_path)
    if path.suffix.lower() != ".json":
        path = path.with_suffix(".json")

    payload = project.to_dict()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        serialized = json.dumps(payload, indent=2, ensure_ascii=False)
        path.write_text(serialized + "\n", encoding="utf-8")
    except OSError as exc:
        raise StorageError(f"Erro ao salvar projeto em '{path}': {exc}") from exc

    return path


def load_project(file_path: str | Path) -> AutomationProject:
    """Lê e valida um arquivo .json retornando o AutomationProject correspondente."""
    path = Path(file_path)
    if not path.exists() or not path.is_file():
        raise StorageError(f"Arquivo de projeto não encontrado: '{path}'.")

    try:
        raw_text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise StorageError(f"Não foi possível ler o arquivo '{path.name}': {exc}") from exc

    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise StorageError(
            f"JSON inválido em '{path.name}' (linha {exc.lineno}, coluna {exc.colno}): {exc.msg}"
        ) from exc

    try:
        return AutomationProject.from_dict(data)
    except ValueError as exc:
        raise StorageError(f"Estrutura de projeto inválida em '{path.name}': {exc}") from exc


def resolve_spreadsheet_path(project_file: str | Path | None, raw_sheet_path: str) -> Path:
    """Resolve caminhos de planilha absolutos ou relativos ao arquivo .json do projeto."""
    candidate = Path(raw_sheet_path)
    if candidate.is_absolute() or project_file is None:
        return candidate
    return (Path(project_file).resolve().parent / candidate).resolve()
