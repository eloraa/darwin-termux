#!/data/data/com.termux/files/usr/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
set -eu
PREFIX=${PREFIX:-/data/data/com.termux/files/usr}
SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
mkdir -p "$PREFIX/bin"
install -m 755 "$SCRIPT_DIR/bin/darwin" "$PREFIX/bin/darwin"
printf 'Installed %s/bin/darwin\n' "$PREFIX"
printf 'Next: darwin init --from-macos /path/to/macOS/root\n'
printf 'Then: darwin config --ikernel /path/to/ikernel\n'
