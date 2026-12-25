# Darwin on Termux

A small user-space manager for running arm64 Darwin command-line programs on Android through [iDroid's ikernel](https://github.com/eloraa/iDroid). It keeps the Darwin filesystem under Termux's prefix and leaves Android/Termux packages alone. It does not emulate a CPU or provide a complete macOS installation.

This is an experimental project. The tested combination is an Android arm64 device, an `ikernel` build that supports the supplied macOS runtime, and a macOS root containing its matching dyld shared cache. Only a minimal runtime was proven so far; many Darwin syscalls and framework-dependent apps may not work. `fs.copyFileSync()` currently fails with `ENOSYS` in the tested Node runtime.

## Install in Termux

Clone with the iDroid source submodule, install build tools, and install the command:

```sh
pkg install git cmake ninja tar coreutils
git clone --recurse-submodules <darwin-termux-repository-url>
cd darwin-termux
./install.sh
```

The `idroid/` directory is your iDroid fork checked out as a Git submodule. If you cloned without `--recurse-submodules`, run `git submodule update --init --recursive` before building. The project pins a specific fork commit; to update it, update the `idroid` checkout and commit the new submodule pointer in this repository.

The project installs the `darwin` command and records the local iDroid source path. It does not include macOS files. Build and install ikernel with:

```sh
export ANDROID_NDK=/path/to/android-sdk/ndk/29.0.14206865
darwin build-ikernel
```

This runs the fork's `scripts/build.sh` and installs `build/android/ikernel` at `$PREFIX/libexec/darwin/ikernel`. CMake, Ninja, and an Android NDK are required. Alternatively, configure a compatible prebuilt binary with `darwin config --ikernel /path/to/ikernel`. Set up the runtime from a macOS root you already have access to:

```sh
darwin init --from-macos /path/to/macOS/root
darwin config --ikernel /path/to/ikernel
```

`init` copies the dyld cache directory and `/usr/lib/dyld` into `$PREFIX/var/lib/darwin/root`. The shared cache is several gigabytes, so allow free space. The original source root is not modified. The project currently expects the cache at `System/Volumes/Preboot/Cryptexes/OS/System/Library/dyld`.

To put runtime data somewhere else, configure explicit paths:

```sh
darwin config --root "$HOME/.local/share/darwin/root" \
  --scratch "$HOME/.local/share/darwin/scratch" \
  --ikernel "$HOME/.local/libexec/ikernel"
```

## Run a Darwin program

Guest paths are paths inside the Darwin root. Host paths are not passed through automatically.

```sh
darwin run /usr/bin/uname -a
darwin run /usr/local/bin/node --version
darwin run /usr/local/bin/node -e 'console.log(process.platform, process.arch)'
```

To call any installed Darwin program by a Termux command name, register its guest path:

```sh
darwin register /usr/local/bin/node
node --version
darwin commands
```

The default Termux command name is the guest binary's basename. You can choose another name, and remove the registration later:

```sh
darwin register /opt/homebrew/bin/tool darwin-tool
darwin-tool --help
darwin unregister darwin-tool
```

If a Darwin package manager such as Homebrew works with the current ikernel/runtime and installs a command-line executable, register that executable path to call it from the Termux shell. Homebrew compatibility itself has not been verified. Each registration creates a tiny Termux-side forwarding script; it refuses to replace an existing Termux command and checks that the guest file exists and is executable. `darwin commands` lists registrations. The shim starts ikernel for each invocation; Android does not directly load Mach-O executables.

## Manage simple package archives

The initial package format is a tar archive containing files at paths relative to the guest root. For example, `tool-1.0.tar.gz` may contain `usr/local/bin/tool` and `usr/local/share/tool/data`. Install and remove it with:

```sh
darwin install ./tool-1.0.tar.gz
darwin list
darwin remove tool-1.0
```

Each install records a file list under `$PREFIX/var/lib/darwin/packages`. Removal deletes those paths and leaves empty directories. Avoid packages that overwrite files owned by another package; this first version does not resolve dependencies, run Apple `.pkg` installers, or implement rollback. Only install packages you trust.

Termux packages continue to be managed by `pkg`/`apt`. Darwin package files live inside the separate Darwin root. A future release can add a package index and verified downloads once the package format and runtime compatibility are established.

## Reproducing the successful local probe

The command used by the current proof of concept is equivalent to:

```sh
ikernel --root "$PREFIX/var/lib/darwin/root" \
  --scratch "$PREFIX/var/lib/darwin/scratch" --panel-port 0 \
  /usr/local/bin/node --version
```

The `--panel-port 0` option avoids requiring the iDroid panel service for standalone execution.

## Runtime and licensing

This repository contains the manager plus the iDroid source as a submodule. It does not include Apple software, firmware, shared caches, extracted libraries, or a prebuilt ikernel. Users must supply runtime files and comply with their applicable licenses. iDroid/ikernel is GPL-3.0-or-later; this project uses the same license for compatibility. See [LICENSE](LICENSE).
