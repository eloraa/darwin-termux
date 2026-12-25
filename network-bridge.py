#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Bridge Android host DNS results and resolver addresses into a Darwin root."""
import argparse
import fcntl
import ipaddress
import os
import signal
import socket
import sys
import tempfile
import threading
from pathlib import Path

BEGIN = "# BEGIN darwin-termux host mappings"
END = "# END darwin-termux host mappings"


def publish_hosts(root: Path, names: list[str]) -> None:
    if not names:
        return
    hosts_path = root / "etc/hosts"
    hosts_path.parent.mkdir(parents=True, exist_ok=True)
    old = hosts_path.read_text(encoding="utf-8") if hosts_path.exists() else ""
    lines = old.splitlines()
    kept = []
    inside = False
    for line in lines:
        if line == BEGIN:
            inside = True
            continue
        if line == END:
            inside = False
            continue
        if not inside:
            kept.append(line)
    entries = []
    for name in names:
        name = name.strip().rstrip(".")
        if not name or any(c.isspace() for c in name) or "/" in name:
            raise ValueError(f"invalid host name: {name!r}")
        addresses = []
        for result in socket.getaddrinfo(name, None, socket.AF_INET, socket.SOCK_STREAM):
            address = result[4][0]
            if address not in addresses:
                addresses.append(address)
        if not addresses:
            raise OSError(f"host resolver returned no IPv4 address for {name}")
        entries.extend(f"{ip} {name}" for ip in addresses)
    body = "\n".join(kept).rstrip()
    if body:
        body += "\n"
    body += BEGIN + "\n" + "\n".join(entries) + "\n" + END + "\n"
    fd, temp_name = tempfile.mkstemp(prefix=".hosts.", dir=hosts_path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(body)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temp_name, 0o644)
        os.replace(temp_name, hosts_path)
    finally:
        try:
            os.unlink(temp_name)
        except FileNotFoundError:
            pass


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True, help="Darwin root passed to ikernel")
    parser.add_argument("--dns", help="comma-separated DNS server IPs to publish while running")
    parser.add_argument("--hosts", help="comma-separated hostnames to resolve through Android")
    args = parser.parse_args()
    root = Path(args.root).resolve()
    servers = []
    if args.dns:
        for item in args.dns.split(","):
            item = item.strip()
            if not item:
                continue
            address = ipaddress.ip_address(item)
            if address.is_loopback or address.is_unspecified or address.is_multicast:
                parser.error(f"DNS server must be a unicast address: {item}")
            if str(address) not in servers:
                servers.append(str(address))
        if not servers:
            parser.error("provide at least one DNS server IP")

    names = [name for name in (args.hosts or "").split(",") if name.strip()]
    try:
        publish_hosts(root, names)
    except (OSError, ValueError) as exc:
        print(f"darwin network bridge: {exc}", file=sys.stderr)
        return 1

    if not servers:
        return 0
    home = root.parent
    lock_path = home / "network-dns.lock"
    dns_path = home / "network-dns"
    tmp_path = home / f"network-dns.tmp.{os.getpid()}"
    lock_fd = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        fcntl.lockf(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as exc:
        os.close(lock_fd)
        print(f"darwin network bridge: cannot hold {lock_path}: {exc}", file=sys.stderr)
        return 1
    try:
        with open(tmp_path, "w", encoding="ascii") as stream:
            stream.write("".join(server + "\n" for server in servers))
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp_path, dns_path)
        done = threading.Event()
        for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
            signal.signal(sig, lambda _sig, _frame: done.set())
        done.wait()
    finally:
        try:
            tmp_path.unlink()
        except FileNotFoundError:
            pass
        try:
            dns_path.unlink()
        except FileNotFoundError:
            pass
        os.close(lock_fd)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
