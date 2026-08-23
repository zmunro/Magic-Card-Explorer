#!/bin/bash
# Double-click launcher for the Magic card viewer.
cd "$(dirname "$0")"
if ! command -v uv >/dev/null 2>&1; then
  export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
fi
exec uv run magic_card.py
