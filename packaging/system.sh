#!/usr/bin/env bash
# Only the final file operations require administrator privileges.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
app=/usr/local/lib/isai
launcher=/usr/local/bin/isai
admin=()
if (( EUID != 0 )); then admin=(sudo); fi
case "${1:-}" in
  install)
    /usr/bin/python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 12) else "Python 3.12+ required")'
    if ! command -v uv >/dev/null; then
      /usr/bin/python3 -c 'import ensurepip, venv'
    fi
    if [[ -e $app || -L $app || -e $launcher || -L $launcher ]]; then
      echo "Existing installation under /usr/local. Review it before installing." >&2
      exit 1
    fi
    ;;
  uninstall)
    if [[ -L $app || ! -f $app/.isai-system || $(readlink "$launcher") != ../lib/isai/isai ]]; then
      echo "No matching ISAI system installation under /usr/local." >&2
      exit 1
    fi
    ;;
  *) exit 2 ;;
esac
echo "$1 ISAI for all users via $launcher and $app"
if [[ ${2:-} == --check && $# == 2 ]]; then exit 0; fi
if (( $# != 1 )); then echo "Only --check is supported with --system." >&2; exit 2; fi
if [[ $1 == uninstall ]]; then
  "${admin[@]}" rm -- "$launcher"
  "${admin[@]}" rm -r -- "$app"
  exit 0
fi
stage=$(mktemp -d)
trap 'rm -rf -- "$stage"' EXIT
bash "$root/packaging/stage.sh" "$stage"
touch "$stage/lib/isai/.isai-system"
"${admin[@]}" mkdir -p /usr/local/bin /usr/local/lib
"${admin[@]}" mkdir -m755 "$app"
if ! "${admin[@]}" cp -R --no-preserve=ownership "$stage/lib/isai/." "$app/" ||
   ! "${admin[@]}" ln -sT ../lib/isai/isai "$launcher"; then
  "${admin[@]}" rm -r -- "$app"
  exit 1
fi
