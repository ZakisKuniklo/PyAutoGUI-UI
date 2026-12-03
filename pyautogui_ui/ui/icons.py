"""Ícones vetoriais desenhados em Canvas (zero dependência de emojis ou fontes de SO)."""

from __future__ import annotations

import math
import tkinter as tk


def draw_icon(
    canvas: tk.Canvas,
    name: str,
    cx: float,
    cy: float,
    size: float = 16,
    color: str = "#F3F4F6",
    tags: str | tuple[str, ...] = (),
) -> None:
    """Desenha um ícone vetorial centralizado em (cx, cy) usando primitivas do Canvas."""
    r = size / 2.0
    x0, y0, x1, y1 = cx - r, cy - r, cx + r, cy + r
    w = max(1.4, size / 10.0)

    if name == "click":
        # Ponteiro do mouse + anel de clique
        canvas.create_oval(
            x0 + 1, y0 + 1, cx + r * 0.15, cy + r * 0.15,
            outline=color, width=w, tags=tags,
        )
        canvas.create_polygon(
            cx - r * 0.2, cy - r * 0.2,
            cx - r * 0.2, y1 - 1,
            cx + r * 0.18, cy + r * 0.45,
            x1 - 1, cy + r * 0.2,
            fill=color, outline=color, width=1, tags=tags,
        )

    elif name == "move":
        # Setas direcionais em cruz (mover cursor)
        canvas.create_line(cx, y0 + 2, cx, y1 - 2, fill=color, width=w, tags=tags)
        canvas.create_line(x0 + 2, cy, x1 - 2, cy, fill=color, width=w, tags=tags)
        a = r * 0.34
        canvas.create_line(cx - a, y0 + 2 + a, cx, y0 + 2, cx + a, y0 + 2 + a, fill=color, width=w, tags=tags)
        canvas.create_line(cx - a, y1 - 2 - a, cx, y1 - 2, cx + a, y1 - 2 - a, fill=color, width=w, tags=tags)
        canvas.create_line(x0 + 2 + a, cy - a, x0 + 2, cy, x0 + 2 + a, cy + a, fill=color, width=w, tags=tags)
        canvas.create_line(x1 - 2 - a, cy - a, x1 - 2, cy, x1 - 2 - a, cy + a, fill=color, width=w, tags=tags)

    elif name == "drag":
        # Nó origem -> seta -> nó destino
        nr = r * 0.28
        canvas.create_oval(x0 + 1, cy - nr, x0 + 1 + 2 * nr, cy + nr, fill=color, outline=color, tags=tags)
        canvas.create_rectangle(
            x1 - 1 - 2 * nr, cy - nr, x1 - 1, cy + nr,
            outline=color, width=w, tags=tags,
        )
        lx0 = x0 + 2 + 2 * nr
        lx1 = x1 - 2 - 2 * nr
        canvas.create_line(lx0, cy, lx1, cy, fill=color, width=w, tags=tags)
        canvas.create_line(lx1 - 3, cy - 3, lx1, cy, lx1 - 3, cy + 3, fill=color, width=w, tags=tags)

    elif name == "scroll":
        # Corpo de mouse com setas verticais
        mw = r * 0.62
        canvas.create_oval(cx - mw, y0 + 1, cx + mw, y1 - 1, outline=color, width=w, tags=tags)
        canvas.create_line(cx, y0 + r * 0.45, cx, cy + r * 0.45, fill=color, width=w, tags=tags)
        canvas.create_line(cx - 2.5, y0 + r * 0.65, cx, y0 + r * 0.35, cx + 2.5, y0 + r * 0.65, fill=color, width=w, tags=tags)
        canvas.create_line(cx - 2.5, cy + r * 0.25, cx, cy + r * 0.55, cx + 2.5, cy + r * 0.25, fill=color, width=w, tags=tags)

    elif name == "type_text":
        # Cursor de texto "I-beam" + linhas de texto
        canvas.create_line(x0 + 2, y0 + 2, cx + 1, y0 + 2, fill=color, width=w, tags=tags)
        canvas.create_line(x0 + r * 0.55, y0 + 2, x0 + r * 0.55, y1 - 2, fill=color, width=w, tags=tags)
        canvas.create_line(x0 + 2, y1 - 2, cx + 1, y1 - 2, fill=color, width=w, tags=tags)
        canvas.create_line(cx + 2, cy - 2, x1 - 1, cy - 2, fill=color, width=w, tags=tags)
        canvas.create_line(cx + 2, cy + 2.5, x1 - 2.5, cy + 2.5, fill=color, width=w, tags=tags)

    elif name == "hotkey":
        # Tecla de teclado com símbolo interno
        canvas.create_rectangle(x0 + 1, y0 + 2, x1 - 1, y1 - 2, outline=color, width=w, tags=tags)
        canvas.create_line(cx - r * 0.35, cy, cx + r * 0.35, cy, fill=color, width=w, tags=tags)
        canvas.create_line(cx, cy - r * 0.35, cx, cy + r * 0.35, fill=color, width=w, tags=tags)

    elif name == "wait":
        # Relógio
        canvas.create_oval(x0 + 1.5, y0 + 1.5, x1 - 1.5, y1 - 1.5, outline=color, width=w, tags=tags)
        canvas.create_line(cx, cy, cx, y0 + r * 0.42, fill=color, width=w, tags=tags)
        canvas.create_line(cx, cy, cx + r * 0.48, cy + r * 0.18, fill=color, width=w, tags=tags)

    elif name == "play":
        canvas.create_polygon(
            x0 + r * 0.35, y0 + 2,
            x1 - 2, cy,
            x0 + r * 0.35, y1 - 2,
            fill=color, outline=color, tags=tags,
        )

    elif name == "stop":
        pad = r * 0.32
        canvas.create_rectangle(x0 + pad, y0 + pad, x1 - pad, y1 - pad, fill=color, outline=color, tags=tags)

    elif name == "up":
        canvas.create_line(
            x0 + r * 0.3, cy + r * 0.25,
            cx, cy - r * 0.3,
            x1 - r * 0.3, cy + r * 0.25,
            fill=color, width=w + 0.3, capstyle="round", joinstyle="round", tags=tags,
        )

    elif name == "down":
        canvas.create_line(
            x0 + r * 0.3, cy - r * 0.25,
            cx, cy + r * 0.3,
            x1 - r * 0.3, cy - r * 0.25,
            fill=color, width=w + 0.3, capstyle="round", joinstyle="round", tags=tags,
        )

    elif name == "edit":
        # Lápis diagonal
        canvas.create_line(x0 + 2.5, y1 - 2.5, x1 - 3, y0 + 3, fill=color, width=w + 0.5, tags=tags)
        canvas.create_polygon(
            x0 + 1.5, y1 - 1.5,
            x0 + 2, y1 - 5.5,
            x0 + 5.5, y1 - 2,
            fill=color, outline=color, tags=tags,
        )

    elif name == "duplicate":
        # Dois quadrados sobrepostos
        canvas.create_rectangle(x0 + 1.5, y0 + 1.5, cx + r * 0.35, cy + r * 0.35, outline=color, width=w, tags=tags)
        canvas.create_rectangle(cx - r * 0.25, cy - r * 0.25, x1 - 1.5, y1 - 1.5, outline=color, width=w, tags=tags)

    elif name == "delete":
        pad = r * 0.32
        canvas.create_line(x0 + pad, y0 + pad, x1 - pad, y1 - pad, fill=color, width=w + 0.3, capstyle="round", tags=tags)
        canvas.create_line(x1 - pad, y0 + pad, x0 + pad, y1 - pad, fill=color, width=w + 0.3, capstyle="round", tags=tags)

    elif name == "new_file":
        canvas.create_rectangle(x0 + 2.5, y0 + 1.5, x1 - 2.5, y1 - 1.5, outline=color, width=w, tags=tags)
        canvas.create_line(cx, cy - 3, cx, cy + 3, fill=color, width=w, tags=tags)
        canvas.create_line(cx - 3, cy, cx + 3, cy, fill=color, width=w, tags=tags)

    elif name == "open_file":
        canvas.create_polygon(
            x0 + 1.5, y0 + 3,
            cx - 1, y0 + 3,
            cx + 1, y0 + 5,
            x1 - 1.5, y0 + 5,
            x1 - 1.5, y1 - 2,
            x0 + 1.5, y1 - 2,
            fill="", outline=color, width=w, tags=tags,
        )

    elif name == "save":
        canvas.create_rectangle(x0 + 2, y0 + 2, x1 - 2, y1 - 2, outline=color, width=w, tags=tags)
        canvas.create_rectangle(x0 + 4.5, y0 + 2, x1 - 4.5, cy - 0.5, outline=color, width=w, tags=tags)
        canvas.create_rectangle(x0 + 4.5, cy + 2, x1 - 4.5, y1 - 2, outline=color, width=w, tags=tags)

    elif name == "export":
        # Caixa com seta saindo para cima/direita
        canvas.create_line(x0 + 2, cy - 1, x0 + 2, y1 - 2, x1 - 2, y1 - 2, x1 - 2, cy + 1, fill=color, width=w, tags=tags)
        canvas.create_line(cx - 1, cy + 1, x1 - 2, y0 + 2, fill=color, width=w, tags=tags)
        canvas.create_line(cx + 2, y0 + 2, x1 - 2, y0 + 2, x1 - 2, cy - 2, fill=color, width=w, tags=tags)

    elif name == "spreadsheet":
        canvas.create_rectangle(x0 + 1.5, y0 + 2, x1 - 1.5, y1 - 2, outline=color, width=w, tags=tags)
        canvas.create_line(x0 + 1.5, y0 + 6, x1 - 1.5, y0 + 6, fill=color, width=w, tags=tags)
        canvas.create_line(cx, y0 + 6, cx, y1 - 2, fill=color, width=w, tags=tags)
        canvas.create_line(x0 + 1.5, cy + 2.5, x1 - 1.5, cy + 2.5, fill=color, width=w, tags=tags)

    elif name == "filter":
        canvas.create_polygon(
            x0 + 1.5, y0 + 2,
            x1 - 1.5, y0 + 2,
            cx + 2, cy + 1,
            cx + 2, y1 - 2,
            cx - 2, y1 - 2,
            cx - 2, cy + 1,
            fill="", outline=color, width=w, tags=tags,
        )

    elif name == "reload":
        canvas.create_arc(
            x0 + 2, y0 + 2, x1 - 2, y1 - 2,
            start=40, extent=275, style="arc", outline=color, width=w, tags=tags,
        )
        canvas.create_polygon(
            x1 - 2.5, y0 + 2,
            x1 - 2, y0 + 6.5,
            x1 - 6.5, y0 + 5.5,
            fill=color, outline=color, tags=tags,
        )

    elif name == "target":
        canvas.create_oval(x0 + 3, y0 + 3, x1 - 3, y1 - 3, outline=color, width=w, tags=tags)
        canvas.create_line(cx, y0 + 1, cx, y0 + 4.5, fill=color, width=w, tags=tags)
        canvas.create_line(cx, y1 - 4.5, cx, y1 - 1, fill=color, width=w, tags=tags)
        canvas.create_line(x0 + 1, cy, x0 + 4.5, cy, fill=color, width=w, tags=tags)
        canvas.create_line(x1 - 4.5, cy, x1 - 1, cy, fill=color, width=w, tags=tags)

    elif name == "plus":
        pad = r * 0.28
        canvas.create_line(cx, y0 + pad, cx, y1 - pad, fill=color, width=w + 0.4, capstyle="round", tags=tags)
        canvas.create_line(x0 + pad, cy, x1 - pad, cy, fill=color, width=w + 0.4, capstyle="round", tags=tags)

    elif name == "settings":
        # Engrenagem vetorial (8 dentes + anel externo + furo central)
        outer_r = r * 0.62
        tooth_r = r * 0.90
        inner_r = r * 0.28
        for i in range(8):
            angle = i * (math.pi / 4.0)
            tx0 = cx + math.cos(angle) * (outer_r - 0.5)
            ty0 = cy + math.sin(angle) * (outer_r - 0.5)
            tx1 = cx + math.cos(angle) * tooth_r
            ty1 = cy + math.sin(angle) * tooth_r
            canvas.create_line(tx0, ty0, tx1, ty1, fill=color, width=w + 0.6, capstyle="round", tags=tags)
        canvas.create_oval(
            cx - outer_r, cy - outer_r, cx + outer_r, cy + outer_r,
            outline=color, width=w, tags=tags,
        )
        canvas.create_oval(
            cx - inner_r, cy - inner_r, cx + inner_r, cy + inner_r,
            outline=color, width=w, tags=tags,
        )
