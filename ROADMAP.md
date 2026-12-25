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

A normal `dbun` invocation starts with Darwin's working directory at `/`. The Termux working directory is not automatically visible inside the Darwin root, so `dbun install` without an explicit guest cwd looked for `package.json` at `/` and failed.

Bun's `--cwd` can select a directory that already exists inside the Darwin root. It does not make a Termux host directory visible, and files written into a staged copy do not appear in the original Termux project.

**Needed:** an ikernel interface for an initial guest cwd plus a safe host-directory mapping or mount. Define how read/write/delete operations reach the host directory, then test from nested Termux directories. A copy-only workaround is not equivalent because generated files would need syncing back.

### DNS and package downloads

The staged project install failed while fetching registry metadata and tarballs, with repeated `DNSResolveFailed` errors. The device's native Bun cache was only about 219 KiB and could not satisfy this dependency tree offline.

**Needed:** determine why standalone ikernel launches cannot resolve package registry hosts on this device. Check Android `dnsproxyd` access, resolver configuration, DNS results, and guest TCP/TLS separately. Then verify a small registry request before retrying a full package install. Do not treat the failed install as a successful package-manager test.

### ikernel startup output

Every invocation prints `ikernel: cpu_topo: 8 CPUs (4 P, 4 E)` to stderr. This is an ikernel startup diagnostic and is not Bun's error.

**Needed:** consider an ikernel quiet/diagnostic option that suppresses informational startup output while retaining warnings and failures. The launcher should not filter all stderr because application errors also use it.

### Runtime preparation

The repository does not contain macOS files. `darwin init` expects an already-expanded, readable macOS root and copies the dyld cache and loader only. It does not unpack an IPSW/DMG, export another app's private data, install applications, or provide all libraries that an app may need.

**Needed:** add a helper that validates a user-selected source and stages only required files from an accessible iDroid/macOS root. Keep acquisition and transfer explicit; never bundle or publish Apple's runtime files. Add version/architecture checks and clearer storage estimates.

## Next steps

1. **Runtime setup helper:** validate the source layout, cache pieces, loader, architecture, and available destination space before copying. Report exactly what was staged.
2. **ikernel cwd/filesystem bridge:** add and document a guest cwd option and a safe mapping for a selected Termux directory; preserve normal file semantics for package managers and build tools.
3. **Standalone networking:** diagnose DNS and TCP/TLS, then test registry metadata and one tarball before attempting a complete install.
4. **Launcher diagnostics:** support quiet startup or structured logging so command output is easier to use interactively.
5. **Package workflow:** after cwd and networking work, test Bun install in a copied project, verify Darwin-native optional dependencies, and decide how managed packages and registered commands should be tracked.
6. **Portability:** document a supported x86_64 Linux NDK build and a release artifact flow for Android arm64 ikernel. Keep the source submodule pinned and update its pointer deliberately.

## Repository boundary

Keep the manager, helper scripts, documentation, and iDroid source submodule in Git. Keep macOS images, dyld caches, extracted macOS binaries/libraries, package payloads, and local runtime roots outside the repository.
