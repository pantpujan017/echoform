#!/bin/zsh
cd "$(dirname "$0")/.." || exit 1
if [[ ! -x mac/.venv/bin/python ]]; then
  echo "Echoform is not set up yet."
  echo "Follow the setup steps in mac/README.md first."
  read -k 1 "?Press any key to close."
  exit 1
fi
exec mac/.venv/bin/python mac/companion.py
