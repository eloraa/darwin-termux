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

The project installs the `darwin` command and records the local iDroid source path. It does not include macOS files. Build and install ikernel from the checked-out fork with:

```sh
export ANDROID_NDK=/path/to/android-sdk/ndk/29.0.14206865
darwin build-ikernel
```

This runs the fork's `scripts/build.sh` and installs `build/android/ikernel` at `$PREFIX/libexec/darwin/ikernel`. CMake, Ninja, and an Android NDK are required. Alternatively, configure a compatible prebuilt binary with `darwin config --ikernel /path/to/ikernel`.

## Prepare the Darwin environment

This project does not download, extract, or redistribute macOS. Before setup, provide a readable macOS root from a source you are authorized to use. It must already be expanded as a directory; this command does not process an IPSW, DMG, or installer package. On Android, the source may need to be exported from iDroid or copied from another device into a path Termux can read.

If you are using iDroid, its installed macOS root is normally under the app data directory at `files/mac/root` (for `dev.idroid.panel`, the full path is commonly `/data/user/0/dev.idroid.panel/files/mac/root`). This is the macOS root, not the iOS root. Termux may not be allowed to read another app's private files directly; make the needed files readable or copy them to a Termux-accessible location first. You do not need to transfer iDroid's entire root: the current initializer only needs the dyld cache directory and `/usr/lib/dyld` listed below.

The source root must contain these matching arm64 Darwin runtime files:

```text
<macOS-root>/System/Volumes/Preboot/Cryptexes/OS/System/Library/dyld/dyld_shared_cache_arm64e
<macOS-root>/usr/lib/dyld
```

The cache may also have numbered `dyld_shared_cache_arm64e.*` pieces beside the base file. Keep the pieces from the same macOS runtime together. `darwin init` checks the base cache and loader, then copies the cache directory and loader into the managed root. It leaves the source untouched. The cache alone took about 6.8 GiB in the tested setup, so leave at least that much free space plus room for programs and scratch files.

Set the source path and initialize the managed root:

```sh
MACOS_ROOT=/path/to/expanded/macOS/root
darwin init --from-macos "$MACOS_ROOT"
```

The resulting layout is:

```text
$PREFIX/var/lib/darwin/root/
├── System/Volumes/Preboot/Cryptexes/OS/System/Library/dyld/
└── usr/lib/dyld
```

`init` only stages the dynamic loader and shared cache. It does not copy a full macOS filesystem, install apps, or make every Darwin program compatible. The test Node executable was added separately under `/usr/local/bin`; libraries and frameworks outside the shared cache may also be needed by other programs.

If `darwin build-ikernel` succeeded, it already configured the installed ikernel. Otherwise, point the manager at a compatible binary:

```sh
darwin config --ikernel /path/to/ikernel
```

To run a program, place its Mach-O executable and any required files inside the managed Darwin root, preserving their guest paths and executable permissions. A simple payload can be installed from a tar archive:

```sh
mkdir -p payload/usr/local/bin
cp /path/to/darwin-tool payload/usr/local/bin/darwin-tool
chmod 755 payload/usr/local/bin/darwin-tool
tar -czf darwin-tool.tar.gz -C payload .
darwin install ./darwin-tool.tar.gz
darwin run /usr/local/bin/darwin-tool --help
```

The archive paths are relative to the Darwin root. The current installer handles tar archives only; it does not run Apple `.pkg` installers or resolve dependencies. Once a program launches, register its guest path to call it by name in Termux (`darwin register /usr/local/bin/darwin-tool`).

To put runtime data somewhere else, configure explicit paths:

```sh
darwin config --root "$HOME/.local/share/darwin/root" \
  --scratch "$HOME/.local/share/darwin/scratch" \
  --ikernel "$HOME/.local/libexec/ikernel"
```

## Networking

Standalone ikernel launches cannot currently resolve arbitrary hostnames through Android's resolver on the tested device. The manager has a user-space hostname bridge for this case. It asks Termux/Android to resolve configured names and refreshes those IPv4 entries in the Darwin root's `/etc/hosts` before each launch. TCP then connects directly through ikernel; this is not an HTTP proxy.

Install Python and configure the hostnames your programs need:

```sh
pkg install python
darwin config --host-map registry.npmjs.org
```

Use a comma-separated list for more hosts, such as `darwin config --host-map registry.npmjs.org,github.com`. Each run refreshes these addresses, so Android network changes are picked up on the next launch. Only configured hostnames are bridged; this is not yet a general DNS service.

On the tested device, Darwin Node resolved `registry.npmjs.org` and completed an HTTPS request with status 200. Bun 1.5.0 runs simple JavaScript and `Bun.serve`, but its client `fetch` and `install` paths crash with `SIGILL`; package installs are not working yet. See [ROADMAP.md](ROADMAP.md) for details.

## Run a Darwin program

Guest paths are paths inside the Darwin root. `darwin run` automatically uses the shell's current directory: directories already inside the Darwin root get their matching guest path, and other Termux directories are live-bound into the guest. The latter requires the Termux `proot` package. This makes registered commands use the project you launched them from:

```sh
cd ~/dev/my-project
dbun install
```

The Termux files directory is mounted at `/Users/darwin/Termux`, preserving your path under `files` (for example, `~/dev/app` maps to `/Users/darwin/Termux/home/dev/app`). Darwin reads and writes the original Termux files. A cwd outside Termux's files directory is mounted at `/Users/darwin/.termux-cwd`. Use `--bind HOST_DIR GUEST_DIR` to choose a guest mount path, or `--cwd GUEST_DIR` to explicitly use an existing directory inside the Darwin root without automatically binding the host directory. `DARWIN_BIND_HOST`, `DARWIN_BIND_GUEST`, and `DARWIN_CWD` provide the same controls to registered command shims.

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

## Project status

Known runtime limitations and the next development steps are tracked in [ROADMAP.md](ROADMAP.md). Host-directory binding through `proot` is automatic for the current working directory and still needs an end-to-end check. Standalone DNS and Bun package installation also remain open.

## Runtime and licensing

This repository contains the manager plus the iDroid source as a submodule. It does not include Apple software, firmware, shared caches, extracted libraries, or a prebuilt ikernel. Users must supply runtime files and comply with their applicable licenses. iDroid/ikernel is GPL-3.0-or-later; this project uses the same license for compatibility. See [LICENSE](LICENSE).
