**English** | [简体中文](zh-CN/recovery.md)

[← Documentation Hub](README.md) · [Environment Setup](setup.md) · [Records Archive](records/README.md) · [Changelog](../CHANGELOG.md)

# Recovery & Troubleshooting

## Quick Triage Table

| Symptom | Immediate Stop Action | Primary Triage & Handling |
| --- | --- | --- |
| **USB disconnect / Request timeout / Abnormal exit code** | **Never auto-retry**; do not blindly power off | Preserve logs and request files, read back current state first, restore drivers if needed |
| **Repeated `Pipe error` / `ERROR_GEN_FAILURE` during `/dev/nflasha` backup (often exact offset `0x025B8000` / `39,550,976` B)** | Stop retries; restore drivers; power-cycle camera if `Terminal control not acknowledged` | Marginal Micro-USB cable failing USB 2.0 HS NRZI DC-bias packet `0x025B9C00` (`c0 ef` × 620 in `/system/av-cam.bin`, even if normal MSC copy works). Switch to a short, well-shielded direct USB-A → Micro-USB data cable on a direct motherboard port (no hub/adapter) and use a fresh session directory |
| **Exit code 2 / Not connected** | Do not overwrite an existing backup directory | Check MSC (`0C1A`) / service (`0336`) PID and driver; reconnect with a fresh output directory |
| **`Unexpected block geometry` or partition start mismatch** | Stop; never widen allowed sizes | Compare against the [layout table](install-wifi.md#storage). If older tools hit `1888 / 2 / 2 MiB`, preserve old records and switch to updated tools (`ALT_1888`). If updated tools still reject, keep evidence and never guess missing starts. |
| **`ALT_1888` / `storage_warning`** | Review warning before continuing writes | `1888 / 2 / 2 MiB` passed offline & ZV-1 2.01 kernel `emmc.ko` QEMU checks and may proceed once all 16 partition starts/sizes and double backups pass, but has not been hardware-verified by maintainers—ensure stable power, keep full double backups, and stop on any mismatch. |
| **`Missing geometry and identity evidence`** | Preserve the old directory and all its files | New tools cannot reconstruct measured starts from legacy logs. Archive the old folder privately and re-capture per [double-backup steps](install-wifi.md#storage). On identity mismatch, verify camera and backup provenance. |
| **Double-backup mismatch** | Stop all writes | Inspect FAT contents via `review_backups.py`; stop on any difference outside `/.etools` |
| **Import error / Dependency failure** | Never bypass firmware fingerprints | Verify pinned commits, `uv.lock`, `tools/setup_sources.py`, and `tools/doctor.py` |
| **Wi-Fi write failure or partial state** | Do not re-send `apply` | Inspect library hash, properties, and `/usr` ro mount; use `restore-ro` / `rollback` |
| **Old Wi-Fi menu persists after cold start** | Do not blindly re-patch | Inspect WBI state and boot logs (see [Wi-Fi Guide Section 3](install-wifi.md#3-wbi-gate)) |
| **Need to disable LUT on next cold boot** | Never delete libraries or force-clear preload | Run `tools/flash/disable_lut.py` to write `zvc.disable` |

---

## 1. General Rules

> [!CAUTION]
> **First Principle After Any Anomaly**  
> Record the last verified state and the last potentially executed write action first. **USB disconnects, command timeouts, and abnormal exit codes never prove "nothing was written."** Stop automatic retries and preserve all backups, logs, and request files. Do not power-cycle blindly hoping for recovery, and never leave `/usr` mounted writable. Inspect state before rebooting.

- **Module / library import failure**: Check pinned commits, `uv.lock`, and `tools/doctor.py`; never bypass firmware fingerprints.
- **USB disconnected / exit code 2**: Check MSC/service PID and driver; switch only the matching PID and use a fresh output directory on reconnect.
- **USB 2.0 HS cable drops during raw backup (`Pipe error` / `ERROR_GEN_FAILURE`, especially at `0x025B8000`)**: Do not assume a cable is healthy merely because MSC photo copying succeeds. Replace with a short, shielded direct USB-A to Micro-USB data cable plugged directly into a motherboard port (no external hub or USB-C adapter), and if the failed run ended with `Terminal control not acknowledged`, unplug and power-cycle the camera once to reset `usbg_sen` before retrying in a fresh directory.
- **Double-backup mismatch**: Explain strictly via FAT contents; abort on anything outside `/.etools`. Two live snapshots do not guarantee an atomic mirror.
- **Wi-Fi write failure**: Check full library hash, properties, and `/usr` read-only status; never repeat `apply` on unknown state. See [Wi-Fi Guide Section 6](install-wifi.md#6-rollback) for rollback.
- **WBI already invalid**: Never re-run WBI invalidation. Keep the body's original backup and confirm only the first 512 bytes changed.
- **Sony FileControl & eMMC Restrictions**: Never read `/proc` or `/sys` pseudo-files directly via Sony FileControl (`st_size` mismatches can trigger camera-side `Serialize/abort`), and never `cat` the eMMC driver's `ext_csd` entry (its live-read helper can mutate config on error paths).
- **Windows driver cleanup**: After any aborted hardware interaction, always run `pwsh -File scripts/restore_camera_drivers.ps1` and confirm restoration to `USBSTOR`.

---

## 2. LUT Disable

When the camera menu is accessible, set the LUT toggle to **"关闭" (OFF)** first. To prevent the plugin from loading on the next cold boot:

```powershell
uv run python tools/flash/disable_lut.py --output private/lut-disable-01 --write
```

- This checks the firmware version and existing preload entries, writes only `/setting/zvc/zvc.disable`, and reads it back without wiping user configs or look packs.
- Returns `disabled_waiting_for_cold_start` (an already-loaded kernel module does not unload live). Close the service, restore drivers, cold-start, and confirm stock behavior; handle any valid legacy WBI separately per [WBI Gate](install-wifi.md#3-wbi-gate).
- Upstream maintenance-lock/preload removal lives in `vendor/custom-lut/tools/uninstall.py`, whose default transport targets upstream models—**never run it directly against a ZV-1**. Use `disable_lut.py` above on ZV-1.

---

## 3. Broken Startup Entry with Sony File Channel Still Reachable

Past incidents were recovered via direct Sony file protocol without launching a shell or new binaries. **Only when the corresponding install report proves no prior preload existed and the saved `preload-before.bin` is empty**, run:

```powershell
uv run python tools/flash/recover_zv1_lut_startup.py --pmca-root tools/Sony-PMCA-RE --previous private/lut-install-01 --output private/lut-recovery-01
```

Require `startup_preload_cleared` and an empty file readback. Bodies that originally had other preload entries **must not** use this clear script; restore line-by-line from the body's original file while preserving other plugins. The script intentionally rejects inputs that do not match the historical condition.

---

## 4. USB Completely Unreachable

The minimal known repair target on ZV-1 is the startup entry in the working FAT partition `/dev/nflasha10`, but **this project has no verified hardware unbrick implementation for ZV-1**.  
Never use ZV-E10 fastboot payloads, WBI offset `0x2C000`, `300MB /usr` images, or backups from another camera. Preserve your body's complete double backup and seek someone equipped for ZV-1 hardware recovery. Recovery tooling here explicitly depends on the service channel remaining reachable and cannot claim universal unbrick capability.

---

## Related Archives

- For historical incident investigations, lifecycle fix records, and network suspend lock conflict archives, see the [Records Archive Index](records/README.md) and [Changelog](../CHANGELOG.md).
