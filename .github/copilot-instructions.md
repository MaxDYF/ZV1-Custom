# GitHub Copilot Instructions — ZV1-Custom

This repository targets ONLY the first-generation **Sony ZV-1 (firmware `2.01` / `29114_04.2021031701`)**.

## Required Entrypoints

- Agent execution spec: [AGENTS.md](../AGENTS.md)
- One-click playbook & prompts: [docs/ai-install.md](../docs/ai-install.md)
- Machine-readable gate manifest: [docs/ai-workflow.json](../docs/ai-workflow.json)
- Setup & recovery: [docs/setup.md](../docs/setup.md), [docs/recovery.md](../docs/recovery.md)

## Core Constraints

1. **Never Bypass Gates**: Never alter or skip firmware SHA-256 checks, original-byte gates, native-loader QEMU checks (`test_zv1_lut_loader_qemu.py`), or double-backup diff review (`review_backups.py`).
2. **Hardware Authorization Boundary**: Repo/documentation edits or offline build requests never authorize operating a camera. Execute offline commands only unless explicitly authorized.
3. **Single USB Session & Windows Driver Pre-Check / Restore**: Never run concurrent USB agents. On Windows, verify `tools/wdi/x64/wdi-simple.exe` (open-source `libwdi` with `libusb0` resources) and Administrator PowerShell 7 before hardware operations (stop and guide user if missing); always run `pwsh -File scripts/restore_camera_drivers.ps1` afterward and verify `USBSTOR`.
4. **Windows / WSL QEMU Boundary**: Windows Python `--qemu` must point to a Windows executable; if using a Linux ELF QEMU built under WSL, run the full Python test chain inside WSL.
5. **Release & Privacy Boundary**: Never place official firmware, unpacked outputs, camera backups, `private/`, `logs/`, photos, or serial numbers in tracked paths; run `uv run python tools/audit_release.py` after code or doc changes.
6. **Honest Completion Definition**: `installed_waiting_for_activation` and `verified_waiting_for_restart` are not final success; deliver `private/installation-summary.json` only after owner cold start and physical confirmation.
7. **Bilingual Doc Sync**: English is the default documentation language. Any substantive edit to a bilingual English doc (`README.md`, `CHANGELOG.md`, `docs/*.md`, `docs/records/README.md`, `looks/README.md`, `looks/builtin/README.md`) must be synced to its `zh-CN` mirror in the same change set.
