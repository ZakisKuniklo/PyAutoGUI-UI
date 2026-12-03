"""Facade de serviço de internacionalização (re-exporta pyautogui_ui.i18n)."""

from ..i18n import (
    DEFAULT_LANGUAGE,
    LANGUAGE_DISPLAY_NAMES,
    SUPPORTED_LANGUAGES,
    get_catalog,
    get_language,
    set_language,
    t,
)

__all__ = [
    "DEFAULT_LANGUAGE",
    "LANGUAGE_DISPLAY_NAMES",
    "SUPPORTED_LANGUAGES",
    "get_catalog",
    "get_language",
    "set_language",
    "t",
]
