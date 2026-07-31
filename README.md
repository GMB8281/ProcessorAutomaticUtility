# ProcessorAutomaticUtility

Automated boot-time utility for AMD BC-250 systems.

This project runs two BC-250 utilities automatically at boot:

- `bc250-unlock-cores.py`: unlocks the two disabled CPU cores
  - expected result: `12 threads -> 16 threads`
- `bc250memcfg UMA_SIZE 512`: sets UMA VRAM to `512 MiB`

The main script only acts when `nproc` reports **12 threads**.  
If the system already reports a different thread count, it exits without doing anything.

> **WARNING**
>
> This project modifies low-level hardware registers and can reboot the machine automatically.
>
> Use only on hardware you understand and control.  
> The BC-250 core unlock may be volatile across cold power cycles, and disabled cores may have been disabled for a reason.  
> Stress-test the system before trusting it for production workloads.

---

## What the automation does

At boot, the systemd service runs `scripts/run.sh`.

The script:

1. Checks `nproc`
2. If `nproc` is **not 12**, it exits immediately
3. If `nproc` is **12**, it:
   - stops `cyan-skillfish-governor-smu.service` if present
   - runs `bc250-unlock-cores.py`
   - runs `bc250memcfg UMA_SIZE 512`
   - waits 2 seconds
   - reboots the system

After a successful unlock and reboot, the system should report **16 threads**.

The service continues to run on every boot and always checks `nproc`.
If the system reports 16 threads, the script exits normally without applying the unlock/reboot actions.
If a future boot reports 12 threads again, the configuration will be applied again.

---

## Requirements

- Linux with `systemd`
- Root privileges
- `python3`
- AMD BC-250 hardware
- The following files present in the repository:
  - `binaries/bc250memcfg`
  - `binaries/bc250-unlock-cores.py`

---

## Recommended installation path

This guide installs the project to:

```text
/opt/ProcessorAutomaticUtility
```

The provided systemd unit is written for this path.

---

## Install

From the root of cloned repository:

```bash
sudo mkdir -p /opt/ProcessorAutomaticUtility
sudo cp -r binaries scripts service /opt/ProcessorAutomaticUtility/

sudo chown -R root:root /opt/ProcessorAutomaticUtility
sudo chmod 755 /opt/ProcessorAutomaticUtility

sudo chmod 755 /opt/ProcessorAutomaticUtility/scripts/run.sh
sudo chmod 755 /opt/ProcessorAutomaticUtility/binaries/bc250-unlock-cores.py
sudo chmod 755 /opt/ProcessorAutomaticUtility/binaries/bc250memcfg

sudo cp /opt/ProcessorAutomaticUtility/service/processor-automatic-utility.service /etc/systemd/system/
sudo chmod 644 /etc/systemd/system/processor-automatic-utility.service

sudo systemctl daemon-reload
sudo systemctl enable processor-automatic-utility.service
```

Then reboot:

```bash
sudo reboot
```

If the machine currently reports 12 threads, the utility will apply the configuration and reboot automatically.

---

## Manual test

You can test the script manually:

```bash
sudo /opt/ProcessorAutomaticUtility/scripts/run.sh
```

> **Note**
>
> If the system currently reports 12 threads, this command may reboot the machine.

---

## Logs

The Python script is silent and does not print to stdout.  
Use the journal to inspect failures.

```bash
sudo journalctl -b -u processor-automatic-utility.service
```

or:

```bash
sudo journalctl -t processor-automatic-utility
```

---

## Disable temporarily

To prevent the utility from running without uninstalling it:

```bash
sudo mkdir -p /etc/processor-automatic-utility
sudo touch /etc/processor-automatic-utility/disable
```

To re-enable:

```bash
sudo rm -f /etc/processor-automatic-utility/disable
```

---

## Exit codes

### `run.sh`

| Code | Meaning |
|---|---|
| 0 | Ignored or completed successfully |
| 10 | `bc250-unlock-cores.py` not found |
| 11 | `bc250memcfg` not found or not executable |
| 12 | `python3` not found |

If `run.sh` calls the Python unlocker and it fails, the Python exit code is propagated.

---

### `bc250-unlock-cores.py`

| Code | Meaning |
|---|---|
| 0 | Success, or mask already `0xFF` |
| 1 | Not running as root |
| 2 | Unexpected core presence mask |
| 3 | SMU message did not return success |
| 4 | Mask did not read back as `0xFF` |
| 5 | SMU mailbox timeout |
| 6 | Cannot open PCI config space |
| 7 | Unexpected I/O or Python error |

Example manual check:

```bash
sudo python3 /opt/ProcessorAutomaticUtility/binaries/bc250-unlock-cores.py
echo $?
```

---

## Customization

If you want a different UMA size, edit this line in `/opt/ProcessorAutomaticUtility/scripts/run.sh`:

```bash
run_priv "$BIN_DIR/bc250memcfg" UMA_SIZE 512
```

For example:

```bash
run_priv "$BIN_DIR/bc250memcfg" UMA_SIZE 1024
```

---

## Uninstall

```bash
sudo systemctl disable --now processor-automatic-utility.service
sudo rm -f /etc/systemd/system/processor-automatic-utility.service
sudo systemctl daemon-reload
sudo rm -rf /opt/ProcessorAutomaticUtility
```

---

## Safety notes

- This project is intended for AMD BC-250 systems.
- Do not use it on unrelated hardware.
- The unlock script expects the core presence mask to be `0x77`.
- If the mask is already `0xFF`, the unlock script exits successfully.
- If the mask is neither `0x77` nor `0xFF`, the unlock script aborts.
- The core unlock may need to be reapplied after a cold power cycle.
- Automatic reboot is intentional.

---

## Debugging tips

If you need more visibility:

1. Temporarily edit the service:

```bash
sudo systemctl edit --full processor-automatic-utility.service
```

2. Change:

```ini
StandardOutput=null
```

to:

```ini
StandardOutput=journal
```

3. Reload and test:

```bash
sudo systemctl daemon-reload
```

---

## Expected behavior

### Before unlock

```bash
nproc
```

Output:

```text
12
```

### After unlock and reboot

```bash
nproc
```

Output:

```text
16
```

## Useful links

https://github.com/fanoush/bc250_memcfg
https://github.com/rw-r-r-0644/bc250-core-unlock

---