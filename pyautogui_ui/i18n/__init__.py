"""Catálogo e motor de internacionalização (i18n) sem dependências externas."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

DEFAULT_LANGUAGE = "pt_BR"
SUPPORTED_LANGUAGES: tuple[str, ...] = ("pt_BR", "en_US")
LANGUAGE_DISPLAY_NAMES: dict[str, str] = {
    "pt_BR": "Português (Brasil)",
    "en_US": "English (US)",
}

_I18N_DIR = Path(__file__).resolve().parent
_CATALOG_CACHE: dict[str, dict[str, str]] = {}
_current_language: str = DEFAULT_LANGUAGE


def _load_catalog(lang_code: str) -> dict[str, str]:
    if lang_code not in _CATALOG_CACHE:
        path = _I18N_DIR / f"{lang_code}.json"
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            _CATALOG_CACHE[lang_code] = {str(k): str(v) for k, v in data.items()}
        else:
            _CATALOG_CACHE[lang_code] = {}
    return _CATALOG_CACHE[lang_code]


def get_catalog(lang_code: str) -> dict[str, str]:
    """Retorna uma cópia do catálogo JSON de um idioma suportado."""
    return dict(_load_catalog(lang_code))


def get_language() -> str:
    """Retorna o código do idioma ativo ('pt_BR' ou 'en_US')."""
    return _current_language


def set_language(lang_code: str) -> str:
    """Define o idioma ativo com fallback seguro para pt_BR."""
    global _current_language
    normalized = lang_code.replace("-", "_") if isinstance(lang_code, str) else DEFAULT_LANGUAGE
    if normalized not in SUPPORTED_LANGUAGES:
        normalized = DEFAULT_LANGUAGE
    _load_catalog(DEFAULT_LANGUAGE)
    _load_catalog(normalized)
    _current_language = normalized
    return _current_language


def t(key: str, **kwargs: Any) -> str:
    """Traduz uma chave para o idioma ativo com fallback automático para pt_BR."""
    catalog = _load_catalog(_current_language)
    template = catalog.get(key)
    if template is None:
        template = _load_catalog(DEFAULT_LANGUAGE).get(key, key)
    if kwargs:
        try:
            return template.format(**kwargs)
        except (KeyError, ValueError):
            return template
    return template
