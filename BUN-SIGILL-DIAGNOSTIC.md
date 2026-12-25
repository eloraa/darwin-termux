# Bun SIGILL diagnostic

This is the next focused check for Bun's standalone iKernel crash. The existing log captures Bun's later `brk` crash-report breakpoint, not the SIGILL that caused Bun to panic. iDroid already has software fallbacks for JSCVT, address PAuth, PACGA, SHA3, and other ARM instructions; the missing host features alone do not explain this failure.

## Diagnostic added to iDroid

The diagnostic is implemented in `idroid/kernel/signals.cpp` and pushed to iDroid `main` as commit `8e07678e` (`signals: log unhandled guest SIGILL details`). It records the guest PC, instruction word, signal code/address, and host ARM HWCAP values when both the ISA compatibility handler and sysreg emulation decline a SIGILL. It is gated by `--log missing`; it does not enable the high-volume syscall trace from `--log trap`.

Pull the parent project and its pinned iDroid commit on the PC:

```sh
git pull
git submodule update --init --recursive
```

Check that `git -C idroid rev-parse --short HEAD` prints `8e07678e` or a later commit containing it.

## Build and run

On the x86-64 Linux PC, from the iDroid source checkout, build the Android arm64 kernel with the project's NDK 29 setup:

```sh
scripts/build.sh
```

The output is `build/android/ikernel`. Bring that executable back to the SM-S901E and use it temporarily in place of the standalone `ikernel`; do not replace the installed iDroid app binary. Keep the existing Darwin root and use a fresh scratch directory. Run the same Bun `next dev --webpack` command that reproduces the crash, adding:

```sh
--log missing
```

No browser request is needed: the previous Bun failure happened shortly after Next printed `Ready`. Save stdout and stderr together.

## Bring back

Please include:

- the exact temporary source diff;
- the complete diagnostic run log, especially the `unhandled guest SIGILL` line;
- the iDroid source commit and `sha256sum build/android/ikernel`;
- confirmation that this is the SM-S901E standalone run.

The PC can build the binary, but the run must happen on the SM-S901E to reproduce this fault. The S22 Ultra's successful Bun run is useful as a comparison, but it does not replace the failing-device trace.
