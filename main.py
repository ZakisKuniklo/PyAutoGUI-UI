"""Ponto de entrada da aplicação desktop PyAutoGUI-UI (suporta --dry-run)."""

from __future__ import annotations

import argparse
import sys
import tkinter as tk
from pathlib import Path

from pyautogui_ui.ui.app import PyAutoGUIApp


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="PyAutoGUI-UI",
        description="Interface gráfica visual multiplataforma para automação com PyAutoGUI.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Executa em modo simulado sem mover o mouse nem enviar teclas reais.",
    )
    parser.add_argument(
        "--project",
        type=str,
        default=None,
        help="Caminho opcional de um arquivo .json para abrir automaticamente na inicialização.",
    )
    parser.add_argument(
        "--auto-run",
        action="store_true",
        help="Inicia automaticamente a execução após carregar o projeto informado em --project.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    root = tk.Tk()
    app = PyAutoGUIApp(root, dry_run=args.dry_run)

    if args.project:
        proj_path = Path(args.project)
        if proj_path.exists():
            loaded = app.open_project_file(proj_path)
            if loaded and args.auto_run:
                root.after(800, app.start_execution)

    root.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
