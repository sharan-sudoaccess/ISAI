#!/bin/sh
set -eu
if [ "${1:-}" = --system ]; then
    shift
    exec bash "$(dirname "$0")/packaging/system.sh" install "$@"
fi
exec python3 "$(dirname "$0")/integrations/desktop_setup.py" install "$@"
