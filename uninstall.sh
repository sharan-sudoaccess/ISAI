#!/bin/sh
set -eu
exec python3 "$(dirname "$0")/integrations/desktop_setup.py" uninstall "$@"
