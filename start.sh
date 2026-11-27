#!/usr/bin/env bash
# DPS-150 Control – start script for Linux (and macOS).
# Creates a virtual environment on the first run, installs dependencies and starts the app.
# Extra arguments are passed to the app, e.g.:  ./start.sh --demo   or   ./start.sh --lang en
set -euo pipefail
cd "$(dirname "$(readlink -f "$0" 2>/dev/null || echo "$0")")"

PYTHON="${PYTHON:-python3}"
if ! command -v "$PYTHON" >/dev/null 2>&1; then
    echo "[DPS-150 Control] python3 not found – install Python 3.10+ (e.g. sudo apt install python3 python3-venv)" >&2
    exit 1
fi

if [ ! -x .venv/bin/python ]; then
    echo "[DPS-150 Control] Creating virtual environment…"
    "$PYTHON" -m venv .venv
    .venv/bin/python -m pip install --upgrade pip >/dev/null
    .venv/bin/python -m pip install -r requirements.txt
fi

# Serial port access: the DPS-150 appears as /dev/ttyACM*; the user must be in the
# "dialout" group (Debian/Ubuntu) or "uucp" group (Arch) to open it.
if [ "$(uname -s)" = "Linux" ] && ! id -nG | grep -qwE "dialout|uucp"; then
    echo "[DPS-150 Control] Hint: add yourself to the serial group to access the supply:"
    echo "    sudo usermod -aG dialout \$USER   # then log out and back in"
fi

exec .venv/bin/python main.py "$@"
