#!/bin/sh
# Scoped installation only: no packages, reboot, proxy, app or SSH changes.
set -eu
[ "$(id -u)" = 0 ] || { echo 'Run as root'; exit 1; }
source_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
# This installer is staged beside the Python script and unit files.
for name in homepage_watchdog.py homepage-watchdog.service homepage-watchdog.timer; do
    test -f "$source_dir/$name"
done
if [ -e /opt/homepage-watchdog ] || [ -e /etc/systemd/system/homepage-watchdog.service ] || [ -e /etc/systemd/system/homepage-watchdog.timer ]; then
    echo 'Existing watchdog installation detected; inspect before replacing'; exit 1
fi
systemctl is-active --quiet lifeplan
systemctl is-active --quiet caddy
install -d -m 0755 /opt/homepage-watchdog
install -d -m 0700 /etc/homepage-watchdog /etc/homepage-watchdog/credentials
install -m 0755 "$source_dir/homepage_watchdog.py" /opt/homepage-watchdog/homepage_watchdog.py
install -m 0644 "$source_dir/homepage-watchdog.service" /etc/systemd/system/homepage-watchdog.service
install -m 0644 "$source_dir/homepage-watchdog.timer" /etc/systemd/system/homepage-watchdog.timer
systemd-analyze verify /etc/systemd/system/homepage-watchdog.service /etc/systemd/system/homepage-watchdog.timer
systemctl daemon-reload
systemctl enable --now homepage-watchdog.timer
systemctl start homepage-watchdog.service
systemctl is-enabled homepage-watchdog.timer
systemctl list-timers homepage-watchdog.timer --no-pager
systemctl is-active lifeplan caddy
