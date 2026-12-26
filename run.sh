#!/usr/bin/env bash
cd "$(dirname "$0")" && exec nix-shell --run '
  set -e
  [ -x .venv/bin/python ] || python -m venv .venv
  .venv/bin/python -c "import arcade" 2>/dev/null || .venv/bin/pip install -r requirements.txt
  .venv/bin/python main.py'
