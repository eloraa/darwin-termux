#!/data/data/com.termux/files/usr/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
set -eu
PREFIX=${PREFIX:-/data/data/com.termux/files/usr}
SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
mkdir -p "$PREFIX/bin" "$PREFIX/libexec/darwin"
install -m 755 "$SCRIPT_DIR/bin/darwin" "$PREFIX/bin/darwin"
install -m 755 "$SCRIPT_DIR/network-bridge.py" "$PREFIX/libexec/darwin/network-bridge.py"
if [ -x "$SCRIPT_DIR/idroid/scripts/build.sh" ]; then
  "$PREFIX/bin/darwin" config --idroid-source "$SCRIPT_DIR/idroid"
else
  printf 'iDroid submodule is missing; run git submodule update --init --recursive\n' >&2
fi
printf 'Installed %s/bin/darwin\n' "$PREFIX"
printf 'Next: darwin init --from-macos /path/to/macOS/root\n'
printf 'Then: darwin config --ikernel /path/to/ikernel\n'
