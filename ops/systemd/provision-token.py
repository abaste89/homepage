#!/usr/bin/env python3
"""Run interactively as root on VPS. Never paste the credential into chat."""
import getpass
import os
import sys
from pathlib import Path

sys.path.insert(0, "/opt/homepage-watchdog")
from homepage_watchdog import CheckError, HTTP

if os.geteuid() != 0:
    raise SystemExit("Run as root")
if not sys.stdin.isatty():
    raise SystemExit("Interactive terminal required; never pass token on command line")
token = getpass.getpass("Fine-grained GitHub token (homepage only, Actions read/write): ").strip()
if not token or any(c.isspace() for c in token):
    raise SystemExit("Invalid credential")
try:
    HTTP(token).active()  # Read-only authentication test; never dispatch to test.
except CheckError:
    raise SystemExit("Token could not read homepage workflow runs; nothing saved") from None
path = Path("/etc/homepage-watchdog/credentials/github-token")
tmp = path.with_suffix(".new")
fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
with os.fdopen(fd, "w") as handle:
    handle.write(token + "\n")
tmp.replace(path)
print("Credential installed root-only; Actions write permission must be granted in GitHub token settings.")
print("Run: systemctl start homepage-watchdog.service")
