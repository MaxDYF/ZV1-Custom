**English** | [简体中文](zh-CN/adaptation-method.md)

[← Documentation Hub](README.md) · [Experience & Boundaries](experience.md) · [Records Archive](records/README.md) · [Changelog](../CHANGELOG.md)

# ZV-1 Original Adaptation Method & Research Workflow

> [!NOTE]
> **Technical Research Archive Notice**  
> This page preserves the evolution, derivation, and verification methodology of the original port as technical documentation separate from the standard install flow. The main source tree uses the finalized passing implementation; historical failed approaches remain documented here and are never restored as installable entrypoints. The original `ZVE10-Astra-Public` workspace was left untouched.

---

## 1. Layered Reuse Instead of Cross-Generation Porting

Distinguish ASTRA cross-generation UI porting from this ZV-1 feature adaptation: LUTs reuse the open-source `ZV-E10-Custom-LUT` recipe protocol, kernel module, stock menu hooks, and install transaction; Wi-Fi reuses open-source Sony service-channel and Backup save primitives. ZV-1 continues running its native stock OS without porting ZV-1M2 `appFw.so`, `libObj`, or ASTRA assets.

Pin upstream commits and verify every source file, establishing ZV-1 2.01 fingerprints and original-byte gates first. Supporting a new firmware version is never a one-line version string edit—entrypoints, ABIs, mappings, and kernel structs must all be re-derived.

---

## 2. Imaging Module Porting

### Addresses & ABI

Confirmed LIRO load base `0x635c6000`. Four hook sites are located by file offset plus load base:

| Hook | File Offset | Runtime VA |
| --- | --- | --- |
| Matrix / Chroma Coordinator | `0x82e7a8` | `0x63df47a8` |
| Grid Adapter | `0x831ee4` | `0x63df7ee4` |
| Live-View Gamma | `0x8608f2` | `0x63e268f2` |
| Still Capture Gamma Tail | `0x86c744` | `0x63e32744` |

Each site was derived from original instructions, register inputs, struct fields, and return conventions—never matched by symbol name or similar disassembly alone. Capture reconstructs `S+0x3ca0` and `S+0x3e20` and hooks the 20-byte tail of the capture function itself to avoid relying on unverified code caves. Kernel modules require stock vermagic `3.0.27_nl-rt106+ SMP preempt mod_unload ARMv7`, `struct module` size `0x13c`, ARM32 `ET_REL`, and supported `ABS32`/`CALL`/`JUMP24` relocations.

### Layered Verification

1. Offline SHA / original-byte / ELF section verification.
2. Unicorn execution of real ARM code: color arithmetic, 4-site install, per-site rejection and write-fault rollback, and OFF-state ABI comparison against stock.
3. On-camera read-only probe checking original instructions and LIRO, then unloading cleanly.
4. RAM imaging module starts OFF; enabled only after recording calls across all 4 hooks. Recipes are read back byte-for-byte checking `generation`/`selection`/`mask`.
5. Fixed-exposure and white-balance live-view/JPEG comparison; OFF must restore stock behavior. Video must be verified separately.

`off` disables the effect only—the module has no unload entrypoint; full removal requires a cold boot. Original tests prove the functional pipeline and JPEG output only, not cross-body color model accuracy.

---

## 3. Stock Menu Porting & Boot Chain

The legacy `map_zv1_lut_ui.py` analyzer derived UI mappings from PLT relocation symbols, exports, and instruction similarity across private functions, rejecting tied candidates. This repo retains the analyzer, while regular builds consume pinned ZV-1 mapping metadata so users do not need ZV-E10 firmware. Future firmware ports can re-run the analyzer.

Stock icon IDs, 19-row list layout, titles, and cursor restoration were verified individually. `ViewCreativeStyleToInstance` is registered at **32** on ZV-1 (33 is White Balance). RW file offset differs from RVA by `0x8000`. Confirm/save/cancel/save-failure preserve stock behavior; unmapped SD import popups stay hidden.

An early custom `dlopen` preload library triggered BusyBox `PC=0`, proving byte readback alone is insufficient for boot safety. The final chain keeps upstream's `libc`/`libdl`-free `DT_INIT` entry and static loader while reserving a plugin-owned 12 KiB executable arena instead of overwriting 12,000-byte zero regions inside Sony libraries. Long-range value jumps use 14-byte original-instruction gates and absolute branches.

At boot, version and 6-file lengths/CRCs are checked; all threads are paused, entrypoints and the plugin arena are re-verified, writes use a rollback journal, and threads are resumed. `boot.guard` bounds boot failures and `zvc.disable` allows disabling. Full-system QEMU with Sony `ld-2.11.2` + stock BusyBox verifies environment preload, global preload, child processes, `im` branches, disable, guard, and clear paths before testing identical hashes in camera RAM.

---

## 4. Original LUT Fitting Method & Subsequent Corrections

### Native Recipe Representation

Final recipes contain a `3×3` matrix, 8 chroma parameters, a 96-point monotonic 10-bit gamma curve, and an optional `5×9×9` grid (405 packed words). `zve10-look/1` / `ZVLOOK01` are kept as compatible protocol names. Per-entry and bundle CRCs protect integrity, stable IDs index saved configs, and the stock menu holds at most 18 entries.

### Upstream Response Model & ZV-1 Proxy Adaptation

The original scheme fits parameters from upstream default recipes and input/target pairs, cross-checking linear and nonlinear chroma-grid models across matrix, chroma, gamma, and grid components. Lacking full measured ZV-1 ISP calibration, a neighboring-model/front-end proxy assumption is used and must stay documented—a shared RAW matrix does not imply identical downstream ISPs.

### Original Sigma / HNCS Notes

Early Sigma fits extracted portable targets from DCP/LookTable/tone curves and XMP RGBTables, distinguishing linear RAW, ProPhoto, and Sony-Standard-encoded sRGB inputs rather than feeding already tone-mapped JPEGs through a full DCP curve as linear raw.

Early HNCS baked CLAHE-processed outputs into a static LUT, hitting a fundamental limitation: CLAHE depends on spatial neighborhoods that a point-color LUT cannot replicate. Revisions used non-CLAHE global variants with floating-point processing and explicit WB/exposure transforms. Legacy HNCS styles are retained at the owner's request as `limited` and must not be represented as quality-passed.

### Highlight Audit & Best-Version Selection

Beyond mean ΔE00, audits check random independent colors, exposure rays, 10,001-point grayscales, highlight colors, first single/all-channel clipping, grayscale monotonicity, highlight slope, and error percentiles. The 2026-11-28 audit caught highlight shifts from proxy calibration, restoring original upstream entries for `FL2`, `SH`, `Astia`, `Velvia`, `ProNegHi`, `Provia`, `GR_Positive`, and `GR_Negative`. Quality verdicts are never altered just because a user wants a candidate installed.

Later Sigma 4 fits used Sony Standard L50 / full ColorChecker targets; HNCS used Phocus 16-bit full-scene outputs with spatial holdouts, color holdouts, and skin-tone checks. Five candidates passed offline checks and joined the 18-look installed batch, still without claiming multi-scene colorimeter accuracy on an independent ZV-1.

`looks/catalog.json` records every selection and alias; `looks/selection-evidence.json` stores metric summaries. Passed and installed versions take priority per target; highlight-failing candidates are excluded; metrics across different input domains or targets are never ranked blindly. Only final parameters are stored—never original commercial reference assets.

---

## 5. Wi-Fi Derivation & Persistent Modification

Model-property reads and the Thumb TBB jump table were traced from `_ZN34CmnViewSettingNodeWiFiSettingPage111_getSubNodeEv` in `CautionConfig`. ZV-1 uses `selector=0x54` into table `0xCAFAF8`, corresponding to file offset `0xCAFB00`, changing `0x15` (`TypeYF/4`) to `0x0B` (`Type01/5`). Full 256-selector ARM emulation proved only this model branch changes, alongside property-read error-path tests. `viewUnified2`'s zero-check on `0x01071C54` was verified independently.

Writing the three properties via the common Backup API saves original values and full DB snapshots, invokes Sony's `saveBackup`, and reads back immediately without raw BK4 editing. The menu library uses a 1-byte syscall ARM helper checking full length, SHA-256, single-byte diff, and inode before and after, remounting `/usr` `rw` only inside the short transaction, restoring `ro` in `finally`, and removing the RAM helper. Even an `fsync` error could mean a committed write, requiring readback after stopping.

After reboot, inspecting the live Page1 object in `im.elf` confirms `Type01/5`, followed by smartphone 5GHz association and photo transfer tests. Valid WBI can revert the menu, so matching files on flash alone do not guarantee the new menu is active.

---

## 6. Recommended Order for Future Firmware Ports

```text
Preserve raw inputs & fingerprints → Static mapping → Real ARM fault-injection tests → Native loader QEMU
    → On-camera double backup → Read-only probe → RAM test → Readback-verified minimal write → Cold start & functional check
```

Passing one layer proves only that layer; re-establish corresponding evidence whenever sources, look packs, firmware, or compilers change.
