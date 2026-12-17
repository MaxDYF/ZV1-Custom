[← Project Home](README.md) · [Documentation Hub](docs/README.md) · [Changelog](CHANGELOG.md)

# Provenance, Credits & Licenses

---

## 1. Main Project License & Local Adaptation

This repository as a whole is licensed under the **[GNU General Public License v3.0 (GPL-3.0)](LICENSE)** (aligned with the GPL-3.0 components linked into the final plugin binaries `libzvc_preload.so` and `zvc_boot.elf`).

Early architecture and documentation were derived from ZV-1-specific source files in local `ZVE10-Astra-Public` (`ZVE10-ASTRA-Port Contributors`) and original source in Wi-Fi working notes, whose original MIT license notice is preserved in [licenses/zve10-astra-MIT.txt](licenses/zve10-astra-MIT.txt). New documentation, integration scripts, and combined binaries are governed by the root [LICENSE](LICENSE) (GPL-3.0); original MIT and GPL-2.0 upstream files retain their own copyright and license headers and do not grant rights to Sony firmware or third-party assets.

`zvcolor/devprobe.py`, `ramhello.py` (bounded exchange portion only), `acquisition.py`, and the USB driver scripts came from the owner's local `ZV1-hack` research code, importing only the source files needed for this pipeline.

---

## 2. Reference & Upstream Repositories

| Scope / Purpose | Upstream Repository & Pinned Revision | Upstream License |
| --- | --- | --- |
| `vendor/custom-lut` (LUT core protocol, kernel module & boot chain) | [`dino2048/ZV-E10-Custom-LUT`](https://github.com/dino2048/ZV-E10-Custom-LUT), `660c5dcb35c15c13299cb2c5d87329a7c3354427` | MIT ([custom-lut-MIT.txt](licenses/custom-lut-MIT.txt)) |
| `vendor/toolkit` (Backup & common interfaces) | [`dino2048/zv-e10-toolkit`](https://github.com/dino2048/zv-e10-toolkit), pinned local snapshot | MIT ([toolkit-MIT.txt](licenses/toolkit-MIT.txt)) |
| `tools/wifi/patch.s`, `restore.s` (5GHz Wi-Fi unlock) | [`dino2048/ZV-E10-5GHz-WiFi-Unlock`](https://github.com/dino2048/ZV-E10-5GHz-WiFi-Unlock), ZV-1 byte/offset adaptation | MIT ([wifi-MIT.txt](licenses/wifi-MIT.txt)) |
| `src/enhancements/` (LCD calibration core & MTF2 touch helper) | [`nolan2628/ZVE10-Plugin`](https://github.com/nolan2628/ZVE10-Plugin), `44d74f5b82184b7c4cb60d2d9e1e9399e49f7114` | GPL-3.0 ([src/enhancements/LICENSE](src/enhancements/LICENSE)) |
| `tools/Sony-PMCA-RE` (fetched during setup, untracked) | [`ma1co/Sony-PMCA-RE`](https://github.com/ma1co/Sony-PMCA-RE), `a82f5baaa8e9c3d9f28f94699e860fb2e48cc8e0` | Upstream MIT |
| `tools/fwtool` (fetched during setup, untracked) | [`ma1co/fwtool.py`](https://github.com/ma1co/fwtool.py), `cdba742b73eed5981480c326aeb30033aabf0223` | Upstream MIT |
| `vendor/qemu` & derived modifications (CXD90045 emulation) | [`ma1co/qemu`](https://github.com/ma1co/qemu), `1909382c0d3533051cead7fde70ca8e84807ee14` | GPL-2.0 ([qemu-GPL-2.0.txt](licenses/qemu-GPL-2.0.txt); per-file headers preserved) |
| `tools/wdi/x64/wdi-simple.exe` (user-supplied on Windows, not distributed) | [`pbatard/libwdi`](https://github.com/pbatard/libwdi) (`libusb0` driver switching host utility) | LGPL-3.0 |

- QEMU patches and board-level derivatives remain under GPL-2.0 (`vendor/qemu/` also includes GPL-2.0 CXD90045 diagnostic device models imported from local `ZV1-hack`: `bionz_wdt_observe.c`, `a5_private_wdt.c`, `a5mp_private_wdt.c`, `sony_xdmac_diagnostic.c`, `zv1_gles_clock_config.c`). This repository does not distribute QEMU executables or `wdi-simple.exe`.
- `manifests/custom-lut-source.json` pins every source file hash and marks local test modifications (allowing 1–18 user-supplied recipes). ZV-E10 identifiers inside upstream protocol/source files are kept for protocol compatibility; never run upstream default hardware CLIs against a ZV-1.

---

## 3. Menu, Screen Calibration Enhancements & LUT Recipes

- **Menu Derivatives**: `src/menu/` is a ZV-1 menu derivative of the pinned MIT upstream above, preserving [src/menu/LICENSE](src/menu/LICENSE). `original18` and `fuji12` under `looks/builtin/` are losslessly decoded from the same pinned commit and verified byte-for-byte; see [Menu UI Design & Dev Status](docs/menu-development.md).
- **GPL-3.0 Calibration Enhancements**: Calibration math and touch helper functions in `src/enhancements/` are derived from [`nolan2628/ZVE10-Plugin`](https://github.com/nolan2628/ZVE10-Plugin/tree/44d74f5b82184b7c4cb60d2d9e1e9399e49f7114), preserving an independent `LICENSE` and source hash manifest under GPL-3.0. Calibration math is now linked with GPL-3.0 `src/menu/system_menu.c` and the ZV-1 LCD client into `libzvc_preload.so`; calibration math and the resident LCD service are also linked into `zvc_boot.elf`, so both combined binaries and the repository release as a whole are distributed under GPL-3.0, while original MIT files retain their original licenses. The MTF2 touch helper remains unintegrated.
- **LUT Recipe Boundaries**: `looks/` includes final adapted parameters requested by the owner, selecting the best-evidenced version per look with per-entry provenance and limitations recorded in `catalog.json`. These are not official brand profiles and include no original DCP, XMP, `.cube`, photos, RAW, TIFF, or training assets. This repository makes no warranty that all intellectual property rights for derived style parameters are cleared.

---

## 4. Git Exclusions & Release Packaging

Sony official updaters, `av-cam`, system/menu libraries, kernels, proprietary ELFs, firmware images, body snapshots, Backup databases, wireless NVRAM/calibration data, private logs, and photos are excluded from version control. Only source code, final `.zvelook` files, metadata, documentation, and licenses are tracked; build outputs and downloaded tools reside in ignored directories. Always package releases with `git archive`, never by copying the working tree.
