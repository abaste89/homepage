#!/usr/bin/env python3
"""Read-only installed-unit checks; one temporary-file lock test, no dispatch."""
import fcntl
import subprocess
import tempfile
from pathlib import Path

for base, utc in (("2027-03-28 00:00:00 UTC", "04:30:00 UTC"),
                  ("2027-10-31 00:00:00 UTC", "05:30:00 UTC")):
    output = subprocess.check_output(["systemd-analyze", "calendar", "--base-time", base,
                                      "*-*-* 06:30:00 Europe/Paris"], text=True)
    assert utc in output, output
    print(output.strip())
with tempfile.TemporaryDirectory(prefix="homepage-watchdog-lock-test-") as temp:
    state = Path(temp) / "state.json"
    with state.with_suffix(".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        result = subprocess.run(["python3", "/opt/homepage-watchdog/homepage_watchdog.py", "--state", str(state)],
                                capture_output=True, text=True, timeout=10, check=True)
        assert "already running" in result.stdout, result.stdout
        print(result.stdout.strip())
        assert not state.exists()
subprocess.run(["systemctl", "is-enabled", "homepage-watchdog.timer"], check=True)
subprocess.run(["systemctl", "is-active", "homepage-watchdog.timer", "lifeplan", "caddy"], check=True)
