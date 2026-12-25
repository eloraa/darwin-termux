# Roadmap

This project is an early launcher and runtime manager for arm64 Darwin command-line programs on Termux. It depends on the iDroid `ikernel` source in the `idroid/` submodule and on a Darwin runtime supplied by the user. This file records what has been tried and what remains.

## Verified so far

- An iDroid `ikernel` build launched Darwin arm64 `uname`, Node.js 26, and Bun 1.5.0 on the Android device.
- `darwin register` creates a Termux command shim for a guest executable. Bun is registered locally as `dbun` because Termux already has its own `bun` command.
- `darwin init` stages the `dyld_shared_cache_arm64e*` files and `/usr/lib/dyld` from a user-provided macOS root. The tested cache directory was about 6.8 GiB.
- The original `levelaxis` checkout was copied into the Darwin root at `/Users/darwin/levelaxis`. It was not modified by the Darwin-side install attempt.
- `dbun install --cwd=/Users/darwin/levelaxis` recognized that guest directory and migrated its `pnpm-lock.yaml` in memory. It did not complete package installation.

## Known blockers and behavior

### Guest working directory and host files

iKernel and `darwin run` accept an initial guest cwd (`--cwd /Users/darwin/project`). When no explicit cwd or bind is supplied, `darwin run` uses the shell's current directory. If it is under Termux's `files` directory, `proot` binds that directory at `/Users/darwin/Termux` and preserves the relative cwd. A cwd outside it is bound at `/Users/darwin/.termux-cwd`. Thus registered commands such as `dbun install` use and update the current Termux project directly. `--bind HOST_DIR GUEST_DIR` chooses another guest mount path; `--cwd GUEST_DIR` opts into a directory already inside the Darwin root. Registered shims also accept `DARWIN_CWD`, `DARWIN_BIND_HOST`, and `DARWIN_BIND_GUEST`.

This mapping is implemented but not yet exercised end to end. Validate it by reading, creating, overwriting, renaming, and deleting files through a Darwin command, confirming the same changes in Termux, and checking nested cwd behavior. A mapped guest path must be below the configured Darwin root.

### DNS and package downloads

The iDroid source's `NetworkLink` publishes `network-dns` beside the Darwin root and holds a POSIX write lock on `network-dns.lock`. The project includes a user-space publisher for that interface. On this standalone Termux launch, however, Android's `dnsproxyd` socket accepts the connection but returns no usable result, so ikernel does not fall back to the published resolver list.

A working user-space workaround is now available for selected hostnames: `darwin config --host-map registry.npmjs.org` queries Android's own resolver before launch and refreshes IPv4 entries in the guest `/etc/hosts`. Darwin Node then resolved the registry and completed an HTTPS request with status 200. This is a per-host mapping bridge, not general DNS.

Bun 1.5.0 basic JavaScript and `Bun.serve` work; a Bun HTTP server returned HTTP 200 to Termux `curl` on `127.0.0.1`. Bun client `fetch` and `install` both trigger Bun's `SIGILL` panic. The install reached dependency resolution before crashing, including with `--backend=hardlink` and `--backend=symlink`. An ikernel `--log missing` trace showed no missing-syscall entries, so the exact trigger is still unidentified. The copied `levelaxis` project has no successful dependency install; its original Termux checkout was not modified. The native Bun cache was only about 219 KiB and could not satisfy this dependency tree offline.

This panic is separate from the known Node `fs.copyFileSync()` `ENOSYS`: the Bun install crashes before package copying starts. The copyfile limitation may independently affect npm after it downloads packages, but npm has not been tested.

**Needed:** fix or bypass the standalone Android resolver path in ikernel, then provide general DNS without maintaining a hostname list. Separately isolate the Bun `SIGILL`/guest breakpoint with the trace and a minimal package; network DNS and Node HTTPS now work, so do not treat the Bun panic as a DNS failure. Re-test a one-package install before retrying the full project.


#### S22 Ultra comparison and memory

The same Bun 1.5.0 binary (SHA-256 `1a41a4c1…f3a3a00`), Next 16.2.9 project, and Darwin SWC addon (SHA-256 `1614550f…c1daa8bc`) were checked on both devices. On the S22 Ultra running iDroid, Bun compiled the page with Webpack while macOS and Safari were open. On the SM-S901E standalone run, Bun printed Next's ready message and then panicked with `Illegal instruction` before any HTTP request; Bun reported about 0.40 GB peak RSS. That Bun failure was not an OOM.

The host CPUs differ: the Ultra (SM-S908N / SM8450) advertises ARM `paca`, `pacg`, and `bti`; the SM-S901E does not advertise PAuth. The iDroid app's iKernel contains the `hw.optional.arm.FEAT_PAuth` sysctl, and the checked-in kernel maps it from host HWCAP. The Ultra is running the bundled iDroid 0.12.0 iKernel, while the standalone run used the local source build at `873056e7`. The checked-in kernel has software paths for absent JSCVT, address PAuth, PACGA, SHA3, and other listed instructions, so absence of those host features by itself does not explain Bun's failure. The captured Bun panic says `Illegal instruction`, but the subsequent logged `brk` is Bun's crash reporter breakpoint, not the original illegal instruction. The exact faulting instruction and whether it escaped the compatibility handler remain unknown.

The separate Webpack OOM was a Node run on the SM-S901E, not the successful Bun run on the Ultra. After a browser request triggered compilation, the kernel killed Node at about 3.9 GB resident memory; Android also recorded Termux and Samsung Launcher as `LOW_MEMORY`. The phone had 8 GiB swap with about 6 GiB still free, so adding swap alone is unlikely to solve it. The Ultra has 11.47 GB physical RAM and the same 8 GB swap, and the Bun compile completed with several GiB still available.

**Needed:** identify Bun's original SIGILL PC and instruction bytes, determine whether iKernel's SIGILL compatibility handler received and rejected it, and compare the guest feature values and iKernel builds. Separately reduce and measure Webpack dev memory on the 8 GB device; do not infer Bun's memory behavior from the Node OOM. The existing Next `experimental.cpus` setting is used by the installed `next build` implementation, so it is not yet established as a control for `next dev`.

The iDroid submodule has since been merged with `tiann/iDroid` upstream `main` through `3b16fdf4`, retaining the SIGILL diagnostic. Relevant upstream additions include a macOS FSEvents implementation for filesystem watchers, a memory fix that avoids faulting in WebKit's 512 MiB JIT mapping at startup, and `isacompattest` coverage for software ARM instruction fallbacks. These are useful for Next dev/watch behavior, Android memory pressure, and verifying the feature-fallback assumption. The updated source has not yet been built on the PC.

### ikernel startup output

Every invocation prints `ikernel: cpu_topo: 8 CPUs (4 P, 4 E)` to stderr. This is an ikernel startup diagnostic and is not Bun's error.

**Needed:** consider an ikernel quiet/diagnostic option that suppresses informational startup output while retaining warnings and failures. The launcher should not filter all stderr because application errors also use it.

### Runtime preparation

The repository does not contain macOS files. `darwin init` expects an already-expanded, readable macOS root and copies the dyld cache and loader only. It does not unpack an IPSW/DMG, export another app's private data, install applications, or provide all libraries that an app may need.

**Needed:** add a helper that validates a user-selected source and stages only required files from an accessible iDroid/macOS root. Keep acquisition and transfer explicit; never bundle or publish Apple's runtime files. Add version/architecture checks and clearer storage estimates.

## Next steps

1. **Runtime setup helper:** validate the source layout, cache pieces, loader, architecture, and available destination space before copying. Report exactly what was staged.
2. **Host-directory mapping:** validate automatic `proot` binding against live Termux files, including nested cwd, file replacement/rename, and package-manager writes.
3. **Standalone networking:** replace per-host mappings with general DNS through Android's active network; continue to test registry metadata and one package before a complete install.
4. **Launcher diagnostics:** support quiet startup or structured logging so command output is easier to use interactively.
5. **Package workflow:** after cwd and networking work, test Bun install in a copied project, verify Darwin-native optional dependencies, and decide how managed packages and registered commands should be tracked.
6. **Portability:** document a supported x86_64 Linux NDK build and a release artifact flow for Android arm64 ikernel. Keep the source submodule pinned and update its pointer deliberately.

## Repository boundary

Keep the manager, helper scripts, documentation, and iDroid source submodule in Git. Keep macOS images, dyld caches, extracted macOS binaries/libraries, package payloads, and local runtime roots outside the repository.
