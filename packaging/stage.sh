#!/usr/bin/env bash
# Build an isolated payload with the target distribution's Python.
set -euo pipefail
dest=${1:?Pass an empty staging directory}
[[ $dest = /* && ! -e $dest/lib/isai && ! -e $dest/bin/isai ]]
root=$(cd "$(dirname "$0")/.." && pwd)
python=/usr/bin/python3
"$python" -c 'import sys; assert sys.version_info >= (3, 12), "Python 3.12+ required"'
app="$dest/lib/isai"
umask 022
mkdir -p "$dest/bin" "$dest/lib"
"$python" -m venv --without-pip --symlinks "$app"
site=$("$app/bin/python" -I -c 'import sysconfig; print(sysconfig.get_path("purelib"))')
# Avoid embedding activation scripts and the build directory in the package.
rm -f "$app"/bin/activate* "$app/bin/Activate.ps1" "$app/.gitignore"
sed -i '/^command =/d' "$app/pyvenv.cfg"
if command -v uv >/dev/null; then
  uv pip install --link-mode copy --python "$python" --target "$site" "$root"
else
  builder=$(mktemp -d)
  trap 'rm -rf -- "$builder"' EXIT
  "$python" -m venv "$builder"
  "$builder/bin/python" -m pip install --no-compile --target "$site" "$root"
fi
# Both CFFI modules call mkdir(exist_ok=True) on import. Ship these
# directories so an unprivileged user never needs write access to /usr.
for module in pangocffi pangocairocffi; do
  install -d -m755 "$site/$module/_generated"
  touch "$site/$module/_generated/__init__.py"
done
rm -rf "$site/bin"
find "$site" -name direct_url.json -delete
install -m644 "$root/LICENSE" "$app/LICENSE"
cat > "$app/isai" <<'LAUNCH'
#!/bin/sh
set -eu
base=$(dirname "$(readlink -f "$0")")
exec "$base/bin/python" -I -B -m main "$@"
LAUNCH
chmod 755 "$app/isai"
ln -s ../lib/isai/isai "$dest/bin/isai"
