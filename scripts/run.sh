#!/usr/bin/env bash
set -Eeuo pipefail

SCRIPT_PATH="$(readlink -f -- "${BASH_SOURCE[0]}" 2>/dev/null || echo "${BASH_SOURCE[0]}")"
SCRIPT_DIR="$(cd -- "$(dirname -- "$SCRIPT_PATH")" >/dev/null 2>&1 && pwd)"
ROOT_DIR="$(dirname -- "$SCRIPT_DIR")"
BIN_DIR="$ROOT_DIR/binaries"

log() {
    logger -t processor-automatic-utility -- "$@" 2>/dev/null || true
}

trap 'rc=$?; log "run.sh failed with exit code ${rc}"; exit "${rc}"' ERR

run_priv() {
    if [ "$(id -u)" -eq 0 ]; then
        "$@"
    else
        sudo "$@"
    fi
}

# Disable switch: create /etc/processor-automatic-utility/disable to prevent execution.
if [ -e /etc/processor-automatic-utility/disable ]; then
    exit 0
fi

threads="$(nproc 2>/dev/null || true)"
if ! [[ "$threads" =~ ^[0-9]+$ ]]; then
    exit 0
fi

if [ "$threads" -ne 12 ]; then
    exit 0
fi

# Extra safety: only proceed on AMD host bridge (vendor 0x1022), if sysfs is available.
VENDOR_FILE="/sys/bus/pci/devices/0000:00:00.0/vendor"
if [ -r "$VENDOR_FILE" ]; then
    vendor="$(cat "$VENDOR_FILE" 2>/dev/null || true)"
    if [ "$vendor" != "0x1022" ]; then
        exit 0
    fi
else
    exit 0
fi

if ! command -v python3 >/dev/null 2>&1; then
    log "python3 not found"
    exit 12
fi

if [ ! -f "$BIN_DIR/bc250-unlock-cores.py" ]; then
    log "missing $BIN_DIR/bc250-unlock-cores.py"
    exit 10
fi

if [ ! -x "$BIN_DIR/bc250memcfg" ]; then
    log "missing or not executable $BIN_DIR/bc250memcfg"
    exit 11
fi

log "12 threads detected; applying BC-250 configuration"

cd "$BIN_DIR"

# The original unlock script requires the SMU governor to be stopped.
if systemctl list-unit-files --type=service 2>/dev/null | grep -q '^cyan-skillfish-governor-smu\.service'; then
    run_priv systemctl stop cyan-skillfish-governor-smu.service || true
fi

run_priv python3 "$BIN_DIR/bc250-unlock-cores.py"
run_priv "$BIN_DIR/bc250memcfg" UMA_SIZE 512

sleep 2
sync || true

log "rebooting to apply BC-250 configuration"
run_priv systemctl reboot