#!/bin/zsh
set -e
cd "$(dirname "$0")"
if ! command -v uv >/dev/null 2>&1; then
  echo "uv n'est pas installé. Installer uv ou suivre le README."
  read "?Appuyer sur Entrée pour fermer..."
  exit 1
fi
if [[ ! -x .venv/bin/streamlit ]]; then
  uv venv --python 3.13
  uv pip install -r requirements.txt
fi
exec .venv/bin/streamlit run app.py
