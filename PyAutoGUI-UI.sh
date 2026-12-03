#!/usr/bin/env bash
set -euo pipefail

# Resolve o diretorio do projeto mesmo se chamado por symlink
SOURCE="${BASH_SOURCE[0]}"
while [ -L "$SOURCE" ]; do
  DIR="$(cd -P "$(dirname "$SOURCE")" >/dev/null 2>&1 && pwd)"
  SOURCE="$(readlink "$SOURCE")"
  [[ "$SOURCE" != /* ]] && SOURCE="$DIR/$SOURCE"
done
APP_DIR="$(cd -P "$(dirname "$SOURCE")" >/dev/null 2>&1 && pwd)"

CHECK_ONLY=0
APP_ARGS=()
for arg in "$@"; do
  if [ "$arg" = "--check-only" ]; then
    CHECK_ONLY=1
  else
    APP_ARGS+=("$arg")
  fi
done

notify_error() {
  local msg="$1"
  echo "[ERRO] $msg" >&2
  if [ -n "${DISPLAY:-}" ] && command -v zenity >/dev/null 2>&1; then
    zenity --error --title="PyAutoGUI-UI" --text="$msg" >/dev/null 2>&1 || true
  elif [ -n "${DISPLAY:-}" ] && command -v notify-send >/dev/null 2>&1; then
    notify-send "PyAutoGUI-UI" "$msg" >/dev/null 2>&1 || true
  fi
}

try_python() {
  local candidate="$1"
  if [ -x "$candidate" ] || command -v "$candidate" >/dev/null 2>&1; then
    if "$candidate" -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >/dev/null 2>&1; then
      echo "$candidate"
      return 0
    fi
  fi
  return 1
}

PYTHON_BIN=""
for cand in \
  "$APP_DIR/.venv/bin/python" \
  "$APP_DIR/venv/bin/python" \
  "python3" \
  "python"; do
  if PYTHON_BIN="$(try_python "$cand")"; then
    break
  fi
done

if [ -z "$PYTHON_BIN" ]; then
  notify_error "Python 3.10+ nao encontrado. Instale o Python 3 e o pacote python3-tk."
  exit 1
fi

# Verifica Tkinter (pacote de sistema no Linux)
if ! "$PYTHON_BIN" -c "import tkinter" >/dev/null 2>&1; then
  notify_error "Modulo 'tkinter' nao encontrado. Instale o pacote de sistema:\n  Ubuntu/Debian: sudo apt install python3-tk\n  Fedora: sudo dnf install python3-tkinter\n  Arch: sudo pacman -S tk"
  exit 1
fi

# Verifica dependencias Python (pyautogui e openpyxl)
if ! "$PYTHON_BIN" -c "import pyautogui, openpyxl" >/dev/null 2>&1; then
  echo "[INFO] Instalando dependencias de requirements.txt..." >&2
  if ! "$PYTHON_BIN" -m pip install -r "$APP_DIR/requirements.txt"; then
    notify_error "Falha ao instalar dependencias. Execute manualmente:\n  $PYTHON_BIN -m pip install -r \"$APP_DIR/requirements.txt\""
    exit 1
  fi
fi

# Aviso nao bloqueante caso esteja em Wayland puro
if [ "${XDG_SESSION_TYPE:-}" = "wayland" ]; then
  echo "[AVISO] Sessao Wayland detectada. Para controle global confiavel de mouse/teclado com PyAutoGUI, recomenda-se sessao X11 (Xorg)." >&2
fi

if [ "$CHECK_ONLY" -eq 1 ]; then
  echo "[OK] Python: $PYTHON_BIN"
  exit 0
fi

cd "$APP_DIR"
if [ "${#APP_ARGS[@]}" -gt 0 ]; then
  exec "$PYTHON_BIN" "$APP_DIR/main.py" "${APP_ARGS[@]}"
else
  exec "$PYTHON_BIN" "$APP_DIR/main.py"
fi
