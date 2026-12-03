"""Persistência por usuário de preferences.json (Windows %APPDATA% e Linux ~/.config)."""

from __future__ import annotations

import json
import os
from pathlib import Path

from ..models.preferences import AppPreferences


class PreferencesError(Exception):
    """Erro ao gravar ou validar preferências do usuário."""


def get_preferences_path(custom_path: str | Path | None = None) -> Path:
    """Resolve o caminho padrão de preferences.json no SO atual (RN-12)."""
    if custom_path is not None:
        return Path(custom_path)

    if os.name == "nt":
        appdata = os.environ.get("APPDATA")
        if appdata:
            return Path(appdata) / "PyAutoGUI-UI" / "preferences.json"
        return Path.home() / ".config" / "pyautogui-ui" / "preferences.json"

    xdg = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg) if xdg else (Path.home() / ".config")
    return base / "pyautogui-ui" / "preferences.json"


def load_preferences(custom_path: str | Path | None = None) -> AppPreferences:
    """Carrega preferences.json ou retorna padrões seguros caso ausente/inválido."""
    path = get_preferences_path(custom_path)
    if not path.exists() or not path.is_file():
        return AppPreferences()
    try:
        raw = path.read_text(encoding="utf-8")
        data = json.loads(raw)
        return AppPreferences.from_dict(data)
    except Exception:
        return AppPreferences()


def save_preferences(
    prefs: AppPreferences,
    custom_path: str | Path | None = None,
) -> Path:
    """Valida e grava preferences.json em UTF-8 no diretório do usuário."""
    errors = prefs.validate()
    if errors:
        raise PreferencesError("; ".join(errors))

    path = get_preferences_path(custom_path)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        serialized = json.dumps(prefs.to_dict(), indent=2, ensure_ascii=False)
        path.write_text(serialized + "\n", encoding="utf-8")
    except OSError as exc:
        raise PreferencesError(f"Erro ao salvar preferências em '{path}': {exc}") from exc
    return path
