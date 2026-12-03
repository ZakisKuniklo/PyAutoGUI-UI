"""Modelos de preferências por usuário e parâmetros globais do PyAutoGUI."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Literal

from .project import ExecutionConfig

PREFERENCES_SCHEMA_VERSION = 1
LanguageCode = Literal["pt_BR", "en_US"]
VALID_LANGUAGES: frozenset[str] = frozenset({"pt_BR", "en_US"})


def _is_valid_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_valid_number(value: Any) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return math.isfinite(float(value))


@dataclass
class PyAutoGUISettings:
    """Todos os parâmetros globais configuráveis da biblioteca pyautogui."""

    pause: float = 0.1
    failsafe: bool = True
    minimum_duration: float = 0.1
    minimum_sleep: float = 0.05
    darwin_catch_up_time: float = 0.01
    log_screenshots: bool = False
    log_screenshots_limit: int = 10

    def validate(self) -> list[str]:
        errors: list[str] = []
        for label, val in (
            ("PAUSE", self.pause),
            ("MINIMUM_DURATION", self.minimum_duration),
            ("MINIMUM_SLEEP", self.minimum_sleep),
            ("DARWIN_CATCH_UP_TIME", self.darwin_catch_up_time),
        ):
            if not _is_valid_number(val) or float(val) < 0:
                errors.append(f"{label} deve ser um número >= 0.")
        if not isinstance(self.failsafe, bool):
            errors.append("FAILSAFE deve ser booleano.")
        if not isinstance(self.log_screenshots, bool):
            errors.append("LOG_SCREENSHOTS deve ser booleano.")
        if not _is_valid_int(self.log_screenshots_limit) or self.log_screenshots_limit < 1:
            errors.append("LOG_SCREENSHOTS_LIMIT deve ser um inteiro >= 1.")
        return errors

    def to_dict(self) -> dict[str, Any]:
        return {
            "pause": float(self.pause),
            "failsafe": bool(self.failsafe),
            "minimum_duration": float(self.minimum_duration),
            "minimum_sleep": float(self.minimum_sleep),
            "darwin_catch_up_time": float(self.darwin_catch_up_time),
            "log_screenshots": bool(self.log_screenshots),
            "log_screenshots_limit": int(self.log_screenshots_limit),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> PyAutoGUISettings:
        if not isinstance(data, dict):
            raise ValueError("Seção 'pyautogui' das preferências deve ser um objeto JSON.")
        settings = cls(
            pause=float(data.get("pause", 0.1)),
            failsafe=bool(data.get("failsafe", True)),
            minimum_duration=float(data.get("minimum_duration", 0.1)),
            minimum_sleep=float(data.get("minimum_sleep", 0.05)),
            darwin_catch_up_time=float(data.get("darwin_catch_up_time", 0.01)),
            log_screenshots=bool(data.get("log_screenshots", False)),
            log_screenshots_limit=int(data.get("log_screenshots_limit", 10)),
        )
        errors = settings.validate()
        if errors:
            raise ValueError("; ".join(errors))
        return settings


@dataclass
class AppPreferences:
    """Preferências globais persistidas por usuário (idioma, padrões e PyAutoGUI)."""

    language: LanguageCode = "pt_BR"
    default_countdown_seconds: int = 3
    default_minimize_on_run: bool = False
    paste_settle_seconds: float = 0.15
    pyautogui: PyAutoGUISettings = field(default_factory=PyAutoGUISettings)
    schema_version: int = PREFERENCES_SCHEMA_VERSION

    def validate(self) -> list[str]:
        errors: list[str] = []
        if self.language not in VALID_LANGUAGES:
            errors.append(f"Idioma não suportado: '{self.language}'.")
        if not _is_valid_int(self.default_countdown_seconds) or not (1 <= self.default_countdown_seconds <= 10):
            errors.append("Contagem regressiva padrão deve ser um inteiro entre 1 e 10 segundos.")
        if not isinstance(self.default_minimize_on_run, bool):
            errors.append("Minimizar automaticamente por padrão deve ser booleano.")
        if not _is_valid_number(self.paste_settle_seconds) or float(self.paste_settle_seconds) < 0:
            errors.append("Pausa de acomodação do clipboard deve ser um número >= 0.")
        errors.extend(self.pyautogui.validate())
        return errors

    def default_execution_config(self) -> ExecutionConfig:
        """Gera a ExecutionConfig inicial para novos projetos a partir das preferências (RN-12)."""
        return ExecutionConfig(
            mode="single",
            repeat_count=1,
            countdown_seconds=self.default_countdown_seconds,
            pause_seconds=float(self.pyautogui.pause),
            minimize_on_run=bool(self.default_minimize_on_run),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "language": self.language,
            "default_countdown_seconds": int(self.default_countdown_seconds),
            "default_minimize_on_run": bool(self.default_minimize_on_run),
            "paste_settle_seconds": float(self.paste_settle_seconds),
            "pyautogui": self.pyautogui.to_dict(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> AppPreferences:
        if not isinstance(data, dict):
            raise ValueError("Arquivo de preferências deve conter um objeto JSON.")
        lang_raw = str(data.get("language", "pt_BR")).replace("-", "_")
        if lang_raw not in VALID_LANGUAGES:
            lang_raw = "pt_BR"
        raw_pg = data.get("pyautogui", {})
        prefs = cls(
            language=lang_raw,  # type: ignore[arg-type]
            default_countdown_seconds=int(data.get("default_countdown_seconds", 3)),
            default_minimize_on_run=bool(data.get("default_minimize_on_run", False)),
            paste_settle_seconds=float(data.get("paste_settle_seconds", 0.15)),
            pyautogui=PyAutoGUISettings.from_dict(raw_pg if isinstance(raw_pg, dict) else {}),
            schema_version=PREFERENCES_SCHEMA_VERSION,
        )
        errors = prefs.validate()
        if errors:
            raise ValueError("; ".join(errors))
        return prefs
