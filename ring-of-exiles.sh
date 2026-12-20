#!/bin/sh
# Starts Ring of Exiles on Mac and Linux. Not tried on either yet.
cd "$(dirname "$0")" || exit 1
command -v python3 >/dev/null || { echo "Python 3 is needed: https://www.python.org/downloads/"; exit 1; }
exec python3 server.py
