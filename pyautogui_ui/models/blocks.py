"""Modelos de domínio para os 7 blocos de ação do PyAutoGUI-UI."""

from __future__ import annotations

import copy
import math
import re
from dataclasses import asdict, dataclass, field
from typing import Any, Literal, Union

from ..i18n import t

PLACEHOLDER_PATTERN = re.compile(r"\{([^{}]+)\}")
MIN_ASCII_KEY_INTERVAL: float = 0.02

KEY_ALIASES: dict[str, str] = {
    "control": "ctrl",
    "ctrl_l": "ctrl",
    "ctrl_r": "ctrl",
    "control_l": "ctrl",
    "control_r": "ctrl",
    "alt_l": "alt",
    "alt_r": "alt",
    "shift_l": "shift",
    "shift_r": "shift",
    "super": "win",
    "super_l": "win",
    "meta": "win",
    "windows": "win",
    "cmd": "command",
    "return": "enter",
    "kp_enter": "enter",
    "escape": "esc",
    "del": "delete",
    "bs": "backspace",
    "pgup": "pageup",
    "pgdn": "pagedown",
    "prior": "pageup",
    "next": "pagedown",
    "arrowup": "up",
    "arrowdown": "down",
    "arrowleft": "left",
    "arrowright": "right",
    " ": "space",
}

VALID_PYAUTOGUI_KEYS: frozenset[str] = frozenset(
    {
        # Letras e dígitos
        *[chr(c) for c in range(ord("a"), ord("z") + 1)],
        *[str(d) for d in range(10)],
        # Teclas de função
        *[f"f{n}" for n in range(1, 25)],
        # Numpad
        *[f"num{d}" for d in range(10)],
        "add",
        "subtract",
        "multiply",
        "divide",
        "decimal",
        # Controle e navegação
        "enter",
        "return",
        "tab",
        "esc",
        "escape",
        "space",
        "backspace",
        "delete",
        "del",
        "insert",
        "home",
        "end",
        "pageup",
        "pagedown",
        "pgup",
        "pgdn",
        "up",
        "down",
        "left",
        "right",
        # Modificadores
        "ctrl",
        "ctrlleft",
        "ctrlright",
        "alt",
        "altleft",
        "altright",
        "shift",
        "shiftleft",
        "shiftright",
        "win",
        "winleft",
        "winright",
        "command",
        "option",
        "fn",
        # Sistema / mídia
        "capslock",
        "numlock",
        "scrolllock",
        "printscreen",
        "prtsc",
        "prtscr",
        "pause",
        "apps",
        "clear",
        "help",
        "select",
        "sleep",
        "volumeup",
        "volumedown",
        "volumemute",
        "playpause",
        "nexttrack",
        "prevtrack",
        "stop",
        # Pontuação e símbolos aceitos pelo PyAutoGUI
        "!",
        '"',
        "#",
        "$",
        "%",
        "&",
        "'",
        "(",
        ")",
        "*",
        "+",
        ",",
        "-",
        ".",
        "/",
        ":",
        ";",
        "<",
        "=",
        ">",
        "?",
        "@",
        "[",
        "\\",
        "]",
        "^",
        "_",
        "`",
        "{",
        "|",
        "}",
        "~",
    }
)

KEY_DISPLAY_NAMES: dict[str, str] = {
    "ctrl": "Ctrl",
    "ctrlleft": "Ctrl",
    "ctrlright": "Ctrl",
    "alt": "Alt",
    "altleft": "Alt",
    "altright": "Alt",
    "shift": "Shift",
    "shiftleft": "Shift",
    "shiftright": "Shift",
    "win": "Win",
    "winleft": "Win",
    "winright": "Win",
    "command": "Cmd",
    "enter": "Enter",
    "tab": "Tab",
    "esc": "Esc",
    "space": "Espaço",
    "backspace": "Backspace",
    "delete": "Delete",
    "insert": "Insert",
    "home": "Home",
    "end": "End",
    "pageup": "PageUp",
    "pagedown": "PageDown",
    "up": "Seta Cima",
    "down": "Seta Baixo",
    "left": "Seta Esq.",
    "right": "Seta Dir.",
    "printscreen": "PrintScreen",
    "capslock": "CapsLock",
}


def _is_valid_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_valid_number(value: Any) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return math.isfinite(float(value))


def normalize_key_name(raw_key: str) -> str:
    """Normaliza um nome de tecla para o padrão aceito pelo PyAutoGUI."""
    if not isinstance(raw_key, str):
        return ""
    if raw_key == " ":
        return "space"
    cleaned = raw_key.strip().lower()
    return KEY_ALIASES.get(cleaned, cleaned)


def format_key_display(key: str) -> str:
    """Formata o nome de uma tecla para exibição amigável na interface."""
    norm = normalize_key_name(key)
    if norm in KEY_DISPLAY_NAMES:
        return KEY_DISPLAY_NAMES[norm]
    if len(norm) == 1:
        return norm.upper()
    if norm.startswith("f") and norm[1:].isdigit():
        return norm.upper()
    return norm.capitalize()


def extract_placeholders(text: str) -> list[str]:
    """Retorna os nomes únicos (em ordem de aparição) dos placeholders {Coluna}."""
    seen: set[str] = set()
    ordered: list[str] = []
    for match in PLACEHOLDER_PATTERN.finditer(text or ""):
        name = match.group(1).strip()
        if name and name not in seen:
            seen.add(name)
            ordered.append(name)
    return ordered


def _format_num(value: float) -> str:
    if float(value).is_integer():
        return str(int(value))
    return f"{value:g}"


@dataclass
class ClickBlock:
    x: int = 0
    y: int = 0
    click_type: Literal["left", "right", "double_left"] = "left"
    duration: float = 0.0
    type: str = field(default="click", init=False)

    def validate(self) -> list[str]:
        errors: list[str] = []
        if not _is_valid_int(self.x):
            errors.append("Coordenada X do clique deve ser um número inteiro.")
        if not _is_valid_int(self.y):
            errors.append("Coordenada Y do clique deve ser um número inteiro.")
        if self.click_type not in ("left", "right", "double_left"):
            errors.append(f"Tipo de clique inválido: '{self.click_type}'.")
        if not _is_valid_number(self.duration) or float(self.duration) < 0:
            errors.append("Duração do clique deve ser maior ou igual a 0.")
        return errors

    def summary(self) -> str:
        dur = f" ({_format_num(self.duration)}s)" if (self.duration and float(self.duration) > 0) else ""
        key_map = {
            "left": "summary.click_left",
            "right": "summary.click_right",
            "double_left": "summary.click_double",
        }
        return t(key_map.get(self.click_type, "summary.click_left"), x=self.x, y=self.y, dur=dur)


@dataclass
class MoveBlock:
    x: int = 0
    y: int = 0
    duration: float = 0.2
    type: str = field(default="move", init=False)

    def validate(self) -> list[str]:
        errors: list[str] = []
        if not _is_valid_int(self.x):
            errors.append("Coordenada X do movimento deve ser um número inteiro.")
        if not _is_valid_int(self.y):
            errors.append("Coordenada Y do movimento deve ser um número inteiro.")
        if not _is_valid_number(self.duration) or float(self.duration) < 0:
            errors.append("Duração do movimento deve ser maior ou igual a 0.")
        return errors

    def summary(self) -> str:
        if self.duration and float(self.duration) > 0:
            return t("summary.move_dur", x=self.x, y=self.y, dur=_format_num(self.duration))
        return t("summary.move", x=self.x, y=self.y)


@dataclass
class DragBlock:
    start_x: int = 0
    start_y: int = 0
    end_x: int = 0
    end_y: int = 0
    button: Literal["left", "right"] = "left"
    duration: float = 0.4
    type: str = field(default="drag", init=False)

    def validate(self) -> list[str]:
        errors: list[str] = []
        for field_label, val in (
            ("X origem", self.start_x),
            ("Y origem", self.start_y),
            ("X destino", self.end_x),
            ("Y destino", self.end_y),
        ):
            if not _is_valid_int(val):
                errors.append(f"Coordenada {field_label} do arraste deve ser um número inteiro.")
        if self.button not in ("left", "right"):
            errors.append(f"Botão de arraste inválido: '{self.button}'.")
        if not _is_valid_number(self.duration) or float(self.duration) <= 0:
            errors.append("Duração do arraste deve ser maior que 0.")
        return errors

    def summary(self) -> str:
        btn_label = t("summary.button_left") if self.button == "left" else t("summary.button_right")
        return t(
            "summary.drag",
            button=btn_label,
            sx=self.start_x,
            sy=self.start_y,
            ex=self.end_x,
            ey=self.end_y,
            dur=_format_num(self.duration),
        )


@dataclass
class ScrollBlock:
    direction: Literal["up", "down"] = "down"
    amount: int = 300
    use_position: bool = False
    x: int | None = None
    y: int | None = None
    type: str = field(default="scroll", init=False)

    def signed_amount(self) -> int:
        return int(self.amount) if self.direction == "up" else -int(self.amount)

    def validate(self) -> list[str]:
        errors: list[str] = []
        if self.direction not in ("up", "down"):
            errors.append(f"Direção de rolagem inválida: '{self.direction}'.")
        if not _is_valid_int(self.amount) or self.amount <= 0:
            errors.append("Intensidade da rolagem deve ser um inteiro maior que 0.")
        if not isinstance(self.use_position, bool):
            errors.append("Opção de posição na rolagem deve ser booleana.")
        if self.use_position:
            if not _is_valid_int(self.x) or not _is_valid_int(self.y):
                errors.append("Coordenadas X e Y inteiras são obrigatórias ao usar posição na rolagem.")
        return errors

    def summary(self) -> str:
        dir_label = t("summary.dir_up") if self.direction == "up" else t("summary.dir_down")
        if self.use_position and self.x is not None and self.y is not None:
            return t("summary.scroll_pos", direction=dir_label, amount=self.amount, x=self.x, y=self.y)
        return t("summary.scroll", direction=dir_label, amount=self.amount)


@dataclass
class TypeTextBlock:
    text: str = ""
    input_mode: Literal["paste_utf8", "type_ascii"] = "paste_utf8"
    interval: float = 0.0
    type: str = field(default="type_text", init=False)

    def placeholders(self) -> list[str]:
        return extract_placeholders(self.text)

    def validate(self) -> list[str]:
        errors: list[str] = []
        if not isinstance(self.text, str) or len(self.text) == 0:
            errors.append("Texto do bloco 'Digitar Texto' não pode estar vazio.")
        if self.input_mode not in ("paste_utf8", "type_ascii"):
            errors.append(f"Modo de entrada inválido: '{self.input_mode}'.")
        if not _is_valid_number(self.interval) or float(self.interval) < 0:
            errors.append("Intervalo entre teclas deve ser maior ou igual a 0.")
        return errors

    def summary(self) -> str:
        preview = self.text.replace("\n", "\\n")
        if len(preview) > 42:
            preview = preview[:39] + "..."
        mode_tag = "UTF-8" if self.input_mode == "paste_utf8" else "ASCII"
        return t("summary.type_text", preview=preview, mode=mode_tag)


@dataclass
class HotkeyBlock:
    keys: list[str] = field(default_factory=lambda: ["enter"])
    presses: int = 1
    type: str = field(default="hotkey", init=False)

    def __post_init__(self) -> None:
        if isinstance(self.keys, (list, tuple)):
            self.keys = [normalize_key_name(str(k)) for k in self.keys if str(k) != ""]

    def validate(self) -> list[str]:
        errors: list[str] = []
        if not isinstance(self.keys, list) or len(self.keys) == 0:
            errors.append("Informe ao menos uma tecla ou atalho.")
        else:
            for key in self.keys:
                norm = normalize_key_name(key)
                if norm not in VALID_PYAUTOGUI_KEYS:
                    errors.append(f"Tecla inválida para o PyAutoGUI: '{key}'.")
        if not _is_valid_int(self.presses) or self.presses < 1:
            errors.append("Quantidade de repetições da tecla deve ser um inteiro >= 1.")
        return errors

    def summary(self) -> str:
        formatted = " + ".join(format_key_display(k) for k in self.keys)
        suffix = f" ({self.presses}x)" if self.presses > 1 else ""
        key = "summary.key_single" if len(self.keys) == 1 else "summary.key_combo"
        return t(key, keys=formatted, suffix=suffix)


@dataclass
class WaitBlock:
    value: float = 1.0
    unit: Literal["ms", "s"] = "s"
    type: str = field(default="wait", init=False)

    def to_seconds(self) -> float:
        val = float(self.value)
        return val / 1000.0 if self.unit == "ms" else val

    def validate(self) -> list[str]:
        errors: list[str] = []
        if not _is_valid_number(self.value) or float(self.value) <= 0:
            errors.append("O tempo de espera deve ser um número maior que 0.")
        if self.unit not in ("ms", "s"):
            errors.append(f"Unidade de tempo inválida: '{self.unit}' (use 'ms' ou 's').")
        return errors

    def summary(self) -> str:
        return t("summary.wait", value=_format_num(self.value), unit=self.unit)


ActionBlock = Union[
    ClickBlock,
    MoveBlock,
    DragBlock,
    ScrollBlock,
    TypeTextBlock,
    HotkeyBlock,
    WaitBlock,
]

BLOCK_TYPE_MAP: dict[str, type] = {
    "click": ClickBlock,
    "move": MoveBlock,
    "drag": DragBlock,
    "scroll": ScrollBlock,
    "type_text": TypeTextBlock,
    "hotkey": HotkeyBlock,
    "wait": WaitBlock,
}


def block_to_dict(block: ActionBlock) -> dict[str, Any]:
    """Converte um bloco de ação em dicionário pronto para serialização JSON."""
    data = asdict(block)
    # Garante que 'type' venha primeiro no JSON gerado
    ordered: dict[str, Any] = {"type": block.type}
    for key, val in data.items():
        if key != "type":
            ordered[key] = val
    return ordered


def block_from_dict(data: dict[str, Any]) -> ActionBlock:
    """Reconstrói um bloco tipado a partir de um dicionário JSON."""
    if not isinstance(data, dict):
        raise ValueError("Cada bloco deve ser um objeto JSON.")
    block_type = data.get("type")
    if block_type not in BLOCK_TYPE_MAP:
        raise ValueError(f"Tipo de bloco desconhecido: {block_type!r}.")

    if block_type == "click":
        block: ActionBlock = ClickBlock(
            x=data.get("x", 0),
            y=data.get("y", 0),
            click_type=data.get("click_type", "left"),
            duration=float(data.get("duration", 0.0)),
        )
    elif block_type == "move":
        block = MoveBlock(
            x=data.get("x", 0),
            y=data.get("y", 0),
            duration=float(data.get("duration", 0.2)),
        )
    elif block_type == "drag":
        block = DragBlock(
            start_x=data.get("start_x", 0),
            start_y=data.get("start_y", 0),
            end_x=data.get("end_x", 0),
            end_y=data.get("end_y", 0),
            button=data.get("button", "left"),
            duration=float(data.get("duration", 0.4)),
        )
    elif block_type == "scroll":
        use_pos = bool(data.get("use_position", False))
        block = ScrollBlock(
            direction=data.get("direction", "down"),
            amount=data.get("amount", 300),
            use_position=use_pos,
            x=data.get("x") if use_pos else None,
            y=data.get("y") if use_pos else None,
        )
    elif block_type == "type_text":
        block = TypeTextBlock(
            text=data.get("text", ""),
            input_mode=data.get("input_mode", "paste_utf8"),
            interval=float(data.get("interval", 0.0)),
        )
    elif block_type == "hotkey":
        raw_keys = data.get("keys", [])
        if not isinstance(raw_keys, list):
            raise ValueError("Campo 'keys' do bloco 'hotkey' deve ser uma lista.")
        block = HotkeyBlock(
            keys=list(raw_keys),
            presses=data.get("presses", 1),
        )
    elif block_type == "wait":
        block = WaitBlock(
            value=data.get("value", 1.0),
            unit=data.get("unit", "s"),
        )
    else:
        raise ValueError(f"Tipo de bloco não suportado: {block_type!r}.")

    errors = block.validate()
    if errors:
        raise ValueError(f"Bloco '{block_type}' inválido: {'; '.join(errors)}")
    return block


def clone_block(block: ActionBlock) -> ActionBlock:
    """Retorna uma cópia independente de um bloco de ação."""
    return copy.deepcopy(block)
