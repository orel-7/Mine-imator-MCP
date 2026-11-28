#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then
  echo "Creating local Python environment..."
  python3 -m venv .venv
fi
if ! .venv/bin/python -c 'import mineimator_mcp' >/dev/null 2>&1; then
  echo "Installing Mine-imator AI Bridge dependencies..."
  .venv/bin/python -m pip install --upgrade pip
  .venv/bin/python -m pip install --no-cache-dir --retries 5 --timeout 60 -e '.[dev]'
fi
exec .venv/bin/python -m mineimator_mcp.cli serve
