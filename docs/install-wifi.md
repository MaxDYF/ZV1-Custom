**English** | [简体中文](zh-CN/install-wifi.md)

[← Documentation Hub](README.md) · [Environment Setup](setup.md) · [LUT Install](install-lut.md) · [Recovery](recovery.md)

# Installing ZV-1 Native 5GHz Wi-Fi Menu

> [!IMPORTANT]
> **Strict Support Scope & Sole Write Manifest**
> - **Model & Firmware**: First-gen ZV-1, firmware `2.01` (`29114_04.2021031701`)
> - **Operating Region**: **Mainland China (`CN`)** only (must be explicitly stated by the owner; **never infer from host timezone**)
> - **Factory Properties**: `0x01070316=54` / `0x01071C54=00` / `0x00A5000B=09` / `0x00A5000C=09` (model / menu / AP / router); stop immediately on any other region or property set without borrowing another model's mapping
> - **Sole Menu Write**: `CautionConfig.so` offset `0xCAFB00` `15 → 0B` (original SHA-256 `5b0152c3c936a26b2638023916bc739e2ec54804240296fe8f16af36d22cd11a` → patched `34ff075845b6b897ed6b0af7e310d209ea7d4eb8ac9afbcedcddabd45823367f`, 16,453,532 bytes)
> - **Three Property Writes**: `01071C54=01` / `A5000B=02` / `A5000C=16`; **model selector `0x01070316` remains `54`**; zero raw flash writes

---

## 1. Offline Build & Gates

```powershell
uv run python tools/build/build_wifi.py
```

**Gate Requirements**: 259 menu selection/error cases, 4 band gate scenarios, 16 ARM helper tests, and 6 transaction tests must all pass. The read-only preflight can be shared prior to LUT installation (see [LUT Installation Guide](install-lut.md)).

---

## 2. Double-Backup Session

<a id="storage"></a>

### eMMC Layout & Verification

| User / B0 / B1 (MiB) | `inspect` `storage_profile` | Action After Review |
| --- | --- | --- |
| 1864 / 4 / 4 | `ORIGINAL` | Hardware-verified layout; may proceed through the full LUT/Wi-Fi/WBI workflow under owner authorization once all gates pass. |
| 1888 / 2 / 2 | `ALT_1888` | May proceed through the full LUT/Wi-Fi/WBI workflow once all 16 official 2.01 partition starts/sizes, identity, and double-backup checks pass. **Warning (`storage_warning`)**: verified offline and in a Sony ZV-1 2.01 kernel + `emmc.ko` QEMU VM, not yet hardware-verified by maintainers—ensure stable power, preserve full double backups, and stop immediately on any mismatch. |

Both profiles require a 60 MiB WBI. Scripts check all 16 non-empty partitions against the local official 2.01 `partinf.conf`. After verifying the config SHA-256 and `/proc/partitions` major/minor and sizes, the session reads `/sys/class/block/nflashaN/{dev,start,size}` via terminal—the latter two in 512-byte sectors (e.g., partition 5 is `180224 / 122880`). User area and both boot areas verify `dev` and `size` independently. Any missing entry, mixed layout, offset mismatch, or size mismatch aborts. Never read pseudo-files directly via Sony FileControl or access `ext_csd`.

For start-offset verification only, launch one authorized session, send `inspect` then `close`, and restore drivers. `geometry` outputs device name, dev, start (numbered partitions only), and length. Do not publish terminal logs or full state. To continue with double backup, execute the four-step sequence below in the same session.

Backup review parses `Backup.bin` from the setting partition in both user-area copies, compares the PMCA camera-identity digest, and verifies WBI against the mapped user-area region. Installation re-reads the live camera identity and re-verifies files. Preserve older backups lacking the new evidence intact—never reuse them directly for the updated installer or patch fields manually. Identity digests are also private data.

For development regression, run `uv run python tools/wifi/test_storage.py --full`. This requires unpacked firmware and pinned dependencies, emulates both profiles sequentially in temp directories (~4 GiB disk per pass), and touches no camera. Omit `--full` for fast tests only.

For hardware feedback status, see [Verification Record & Sanitized Manifest (in Chinese)](records/2026-12-18-emmc.md).

### Starting the Session

Prepare the USB channel per [Setup Guide Section 3](setup.md#3-usb-service-channel--driver-recovery-windows--linux) (on Windows, install `wdi` driver for `0C1A` first if needed).

**Terminal A (Session Host)** starts and stays running:

```powershell
uv run python tools/wifi/preflight.py preflight-second
```

> [!TIP]
> **Exit Code `2` & Directory Naming**  
> If the first attempt switches the camera into service mode and exits with code `2`, install the `0336` driver and reconnect using a fresh output directory; **the directory holding the final complete backup must be named `preflight-second`** (consumed by downstream installers). Never delete or overwrite an existing backup directory—archive `build_out/wifi` privately elsewhere first if occupied, then rebuild Wi-Fi tools.

**Terminal B (Atomic Request Client)** sends commands sequentially once `build_out/wifi/preflight-second/state.json` reaches `"state": "ready"` (wait for each reply before sending the next):

```powershell
uv run python tools/wifi/request.py build_out/wifi/preflight-second inspect
uv run python tools/wifi/request.py build_out/wifi/preflight-second snapshots
uv run python tools/wifi/request.py build_out/wifi/preflight-second backup --timeout 7200
uv run python tools/wifi/request.py build_out/wifi/preflight-second close
```

- `snapshots` saves full `CautionConfig.so`, `Backup.bin/.bak`, and original properties; `backup` reads two copies each of user area, B0, B1, and WBI.
- While waiting on `backup`, monitor `progress.json` only—**never resend the request**.
- After `close`, confirm `state == "closed"`, `terminal_disabled == true`, and `service_returned == true`.

Analyze double-backup differences and restore Windows USB drivers:

```powershell
uv run python tools/wifi/review_backups.py
pwsh -File scripts/restore_camera_drivers.ps1
```

**Gate Requirements**: Zero unexplained differences. Permitted user-area differences are limited to `/.etools` in the setting partition and its FAT metadata, proven by script re-parsing—never hand-write a "passed" JSON. Both copies of B0/B1/WBI must be byte-identical. All backups contain private/proprietary data and must stay local.

---

## 3. WBI Gate

The steps below apply to fully verified `ORIGINAL` (`1864 / 4 / 4 MiB`) and `ALT_1888` (`1888 / 2 / 2 MiB`) bodies whose 16-partition starts/sizes and double backups passed Section 2. On `ALT_1888`, heed the printed `storage_warning` (variant not yet hardware-verified by maintainers), keep stable power and complete double backups, and stop immediately on any mismatch.

If `inspect` reports `already-invalid`, you may proceed. Valid WBI requires separate verification and explicit owner authorization before running the write step; stop immediately on an unknown header.

```powershell
# Read-only WBI check
uv run python tools/flash/wbi.py --output private/wbi-status-01

# Run ONLY if valid_wbi_requires_explicit_write is returned AND owner explicitly authorizes:
uv run python tools/flash/wbi.py --output private/wbi-invalidate-01 --write
```

The tool verifies firmware version, partition geometry, official tool hash, `partinf`, and RAM mount, captures a double backup, runs official `ud_wbi_drop.elf`, and performs full readback confirming only the first 512 bytes changed to zero. Never retry on failure.  
*(During the historical successful Wi-Fi install, WBI was already invalid so no write tool ran; this standalone wrapper was added during repo consolidation and has not yet been executed on live hardware.)*

---

## 4. Scoped Authorized Installation

Replace `--owner-statement` with the **owner's exact verbatim authorization for this installation**—never copy historical examples:

```powershell
uv run python tools/wifi/confirm_scope.py --country CN --owner-statement 'Exact owner statement authorizing the write scope above'
```

**Terminal A** starts the write session (prep `0C1A`/`0336` driver if needed):

```powershell
uv run python tools/wifi/apply_session.py install-01 --owner-authorized-write
```

**Terminal B** sends sequentially once `state.json` is `ready`:

```powershell
uv run python tools/wifi/request.py build_out/wifi/install-01 review
uv run python tools/wifi/request.py build_out/wifi/install-01 apply --timeout 600
uv run python tools/wifi/request.py build_out/wifi/install-01 review
uv run python tools/wifi/request.py build_out/wifi/install-01 close
```

Always run `pwsh -File scripts/restore_camera_drivers.ps1` afterward.

**Gate Requirements**: Transaction reports `verified_waiting_for_restart`, full patched library hash matches, only the single expected byte (`0xCAFB00`) changed, inode preserved, saved properties match on readback, `/usr` remounted read-only, RAM helper removed, and session closed cleanly. An already-patched byte is not a reason to re-apply; the installer rejects unknown/mixed states. **On timeout or lost response, inspect transaction and live device state first—never auto-retry.**

---

## 5. Cold Start & Wireless Functional Verification

1. Confirm USB drivers are restored (`USBSTOR / usbstor.inf`) and the service session is closed.
2. Owner disconnects USB, powers off, waits for the access lamp to go out, **removes the battery for ~30 seconds**, reinserts it, and powers on.
3. Owner confirms native **Network → Wi-Fi Settings → Frequency Band** shows `2.4GHz / 5GHz`.
4. Open a fresh read-only verification session:

**Terminal A**:

```powershell
uv run python tools/wifi/verify_session.py verify-01
```

**Terminal B** (sequentially after `ready`, then close and restore drivers):

```powershell
uv run python tools/wifi/request.py build_out/wifi/verify-01 menu
uv run python tools/wifi/request.py build_out/wifi/verify-01 properties
uv run python tools/wifi/request.py build_out/wifi/verify-01 radio --query country
uv run python tools/wifi/request.py build_out/wifi/verify-01 radio --query chanspec
uv run python tools/wifi/request.py build_out/wifi/verify-01 close
```

Run `pwsh -File scripts/restore_camera_drivers.ps1` afterward.

**Gate Requirements**: `menu` returns `Type01 / count=5`, and patched library and properties are verified in the fresh session. Owner selects `5GHz`, connects a smartphone, transfers one photo, and records actual channel and transfer results (historical observations were `XR/76` and `161/80`; channel numbers vary by environment, and menu presence alone does not prove RF transfer). If the old menu persists, check WBI and boot logs—do not blindly re-patch.

---

## 6. Rollback

Preserve the current `state`, `transaction`, and full backups, and read back live file/property state first. While the service channel remains reachable, send `rollback` in a new write session (accepts only known original/target values, reverses the 1-byte helper with full readback, and restores original properties one by one):

**Terminal A**:

```powershell
uv run python tools/wifi/apply_session.py rollback-01 --owner-authorized-write
```

**Terminal B** (after `ready`, then restore drivers and cold-start verify):

```powershell
uv run python tools/wifi/request.py build_out/wifi/rollback-01 rollback --timeout 600
uv run python tools/wifi/request.py build_out/wifi/rollback-01 review
uv run python tools/wifi/request.py build_out/wifi/rollback-01 close
```

Rollback requires owner authorization and must reuse the same camera's original backup and scope records—never overwrite one body with another body's Backup database. The reverse helper passed ARM emulation; the integrated rollback wrapper has not yet been tested on live hardware.
