**English** | [简体中文](zh-CN/README.md)

[← Project Home](../README.md) · [Changelog](../CHANGELOG.md) · [Records Archive](records/README.md)

# ZV1-Custom Documentation Hub

Complete documentation index for the first-generation **Sony ZV-1 (firmware `2.01` / `29114_04.2021031701`)**.

---

## 1. Installation & Everyday Use

| Document | Contents |
| --- | --- |
| [Environment & Firmware Setup](setup.md) | Host dependencies, official firmware unpack & SHA-256 fingerprints, Windows USB drivers (`0C1A`/`0336`), and QEMU setup |
| [eMMC Layout & Verification](install-wifi.md#storage) | Shared across LUT and Wi-Fi. Supports both `1864 / 4 / 4 MiB` (`ORIGINAL`) and `1888 / 2 / 2 MiB` (`ALT_1888`, emits unverified-hardware warning) once all 16 official partition starts/sizes pass; see [Offline Verification Record (in Chinese)](records/2026-12-18-emmc.md) |
| [Custom LUT Installation](install-lut.md) | Offline build, native QEMU gate, read-only probe, RAM preflight, persistent install, cold-start check, and full upgrade |
| [5GHz Wi-Fi Installation](install-wifi.md) | Double-backup session (`preflight-second`), WBI gate, scoped authorized write, cold start, radio check, and rollback |
| [Adapted LUT Catalog](../looks/README.md) | Three built-in packs (`original18` / `sigma4` / `fuji12`), historical 18, limited recipes, and compatibility aliases |
| [Recovery & Troubleshooting](recovery.md) | Quick triage table, LUT disable (`zvc.disable`), startup recovery, and hardware unbrick boundaries |

---

## 2. Architecture & Technical Reference

| Document | Contents |
| --- | --- |
| [4-Page Native Menu & Screen Color](screen-color.md) | 7th-tab 4-page feature architecture (LUT, LCD calibration, live icon toggle), 26-look 4-brand deduplicated library, 8-update cap, and read-only probing |
| [LUT Menu UI Design & Dev Status](menu-development.md) | 4-page menu & View 32 layout specs, dual-style custom Sony-aligned icons (`Mutsumi`/`Normal`), binary hook details, and module integration status |
| [Original Adaptation Method & Research Workflow](adaptation-method.md) | Layered reuse principles, imaging hook offsets, menu mapping, LUT fitting & highlight audit, and Wi-Fi disassembly derivation |
| [Provenance, Licenses & Release Boundaries](../THIRD_PARTY_NOTICES.md) | Pinned upstream commits, MIT/GPL-2.0/GPL-3.0 licenses, recipe copyright notice, and Git exclusions |

---

## 3. AI One-Click Installation & Automation

| Document | Contents |
| --- | --- |
| [AI Agent Execution Spec (AGENTS.md)](../AGENTS.md) | Phase 0–5 state machine, hard invariant red lines, and honest completion criteria for all AI agents |
| [AI One-Click Playbook & Prompts](ai-install.md) | 6 ready-to-copy prompt templates, Phase 0 intake table, cross-OS playbook, and summary delivery template |
| [Machine-Readable Workflow (ai-workflow.json)](ai-workflow.json) | Stages, commands, SHA-256 gates, assertions, and output contract for AI toolchains |
| [Claude Code Guide (CLAUDE.md)](../CLAUDE.md) | Quick rules and 8 hard red lines for Claude Code |
| [GitHub Copilot Instructions](../.github/copilot-instructions.md) | Automatic context rules for Copilot / VS Code |
| [Portable Agent Skill (SKILL.md)](../.agents/skills/zv1-oneclick-install/SKILL.md) | Portable one-click guided installation skill |

---

## 4. Changelog, Hardware Experience & Incident Records

| Document | Contents |
| --- | --- |
| [Changelog (CHANGELOG.md)](../CHANGELOG.md) | Reverse-chronological feature evolution, bug fixes, and hardware verification milestones |
| [Records Archive Index](records/README.md) | Index of 2026-12-04/05 incident investigations, historical failed packages, benchmarks, and production fixes (dated records in Chinese) |
| [ZV-1 Experience & Verified Boundaries](experience.md) | 2026-11-28/29 initial LUT & Wi-Fi hardware checks, key offsets/properties, and shared hardware lessons |
| [Offline Verification & Hardware Feedback (verification.json)](verification.json) | Machine-readable offline gate coverage, SHA-256 hashes, and verified scope boundaries |

---

## 5. Bilingual Documentation Sync Policy

- **English** is the canonical default language for this repository (`README.md`, `CHANGELOG.md`, `docs/*.md`, `docs/records/README.md`, `looks/README.md`, `looks/builtin/README.md`). AI instruction and workflow files (`AGENTS.md`, `CLAUDE.md`, `.github/copilot-instructions.md`, `.agents/skills/zv1-oneclick-install/SKILL.md`, `docs/ai-workflow.json`) are maintained in English only.
- **Simplified Chinese (`zh-CN`)** mirrors are maintained in sync for user-facing core docs (`README.zh-CN.md`, `CHANGELOG.zh-CN.md`, `docs/zh-CN/*.md`, `docs/records/README.zh-CN.md`, `looks/README.zh-CN.md`, `looks/builtin/README.zh-CN.md`). Historical dated records (`docs/records/2026-12-*.md`) remain in their original Chinese.
- **Any substantive update to an English core document must be mirrored to its corresponding `zh-CN` document in the same change set.**
