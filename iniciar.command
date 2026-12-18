#!/bin/bash
set -e
cd "$(dirname "$0")"
python3 -m venv .venv
.venv/bin/python -m pip install 'playwright>=1.50,<2' 'Pillow>=10'
.venv/bin/python -m playwright install chromium
.venv/bin/python scan.py --headed "$@"
