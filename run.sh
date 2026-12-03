#!/bin/sh
# Starts the Accident Risk Zone Analyzer on macOS / Linux.
cd "$(dirname "$0")"
if command -v python3 >/dev/null 2>&1; then exec python3 server.py "$@"; else exec python server.py "$@"; fi
