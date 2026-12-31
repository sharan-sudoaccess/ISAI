#!/bin/sh
set -eu
if [ "${1:-}" = --system ]; then
    shift
    exec bash "$(dirname "$0")/packaging/system.sh" uninstall "$@"
fi
exec python3 "$(dirname "$0")/integrations/desktop_setup.py" uninstall "$@"
