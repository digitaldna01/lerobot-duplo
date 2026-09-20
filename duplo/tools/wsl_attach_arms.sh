#!/usr/bin/env bash
# WSL2: attach every CH343 (SO-101 arm) that Windows has shared, then show the ports.
# One-time on Windows (admin PowerShell): usbipd bind --busid <id>   for each arm.
set -euo pipefail
CMD=/mnt/c/Windows/System32/cmd.exe
cd /mnt/c
busids=$($CMD /d /c "usbipd list" | tr -d '\r' | awk '/1a86:55d3/ && /Shared/ {print $1}')
if [ -z "$busids" ]; then
  echo "no shared-but-unattached CH343 devices (already attached, or not bound yet)"
else
  for b in $busids; do
    echo "attach $b"; $CMD /d /c "usbipd attach --wsl --busid $b" | tr -d '\r' | grep -v '^usbipd: info' || true
  done
  sleep 3
fi
cd - >/dev/null
lsmod | grep -q cdc_acm || echo "WARN: cdc_acm not loaded -> sudo modprobe cdc_acm"
ls -l /dev/ttyACM* /dev/leader_* /dev/follower_* 2>/dev/null || echo "no /dev/ttyACM* yet"
