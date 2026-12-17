**English** | [简体中文](README.zh-CN.md)

# Adapted LUT Catalog & Built-in Packs

This directory preserves **42 historically adapted `.zvelook` recipes** and **4 name/legacy-version aliases**, while `builtin/` stores pinned upstream versions of the Original 18 and Fuji 12 packs. Different parameter variants sharing an ID do not overwrite one another; [catalog.json](catalog.json) records historical adaptation rationales, and the [Built-in Catalog](builtin/catalog.json) pins the contents and hashes of the three built-in packs used by the new menu.

> [!IMPORTANT]
> **18-Slot Limit & On-Camera 4-Brand Direct Picker**  
> The camera's native Custom Creative Style menu supports **at most 18 slots** at once, so the entire catalog cannot be loaded simultaneously.  
> The default install pack is **`original18` (Original 18)**, while the boot library embeds 26 completely deduplicated independent looks across 4 brands (Sony 8 / Fujifilm 12 / Ricoh GR 2 / Sigma 4) so you can swap slots in-camera via `1/3 自定义 LUT → 常用滤镜` (Favorite Looks) and auto-commit atomically with hardware `MENU`; before initial install you can also pick any 1–18 looks with `--ids`.

---

## Selection & Quality-Tier Policy

- **Three Built-in Packs (`looks/builtin/`, default `original18`)**: The new menu build defaults to `original18` without Sigma or HNCS. These new built-in packs have not undergone on-camera color measurement and do not inherit color-acceptance conclusions from historical recipes.
- **Historical Installed 18 (`installed_bundle`)**: Preserves the 2026-11-29 on-camera installed bundle record (`previous_default_selection`) for reference.
- **Optional Audited / Offline-Passed (`audited` / `offline_passed`)**: Includes the 5 restored original looks and `sigma-bf-rich` passed via neutral-RAW refitting.
- **Historically Limited (`limited_not_default`)**: Other brand/Fuji looks from the old HNCS set have only a single historical adaptation whose reference target used local spatial operators (such as CLAHE) that a fixed point-color LUT cannot reproduce. Retained per archival policy, **excluded from default packs, and must not be represented as quality-passed**; only packed when you understand the limitation and pass `--include-limited` explicitly.
- **Cross-Dataset Note**: Legacy BF PowderBlue/WarmGold/TealOrange alias the newer FP2 versions; they used different reference targets and represent practical replacements rather than a strict global ΔE optimum across datasets. HNCS Classic Chrome and Nostalgic Neg share identical parameters and are stored once. Detailed metrics appear in [selection-evidence.json](selection-evidence.json).

---

## Packing Examples

```powershell
# 1. Default built-in pack original18 (writes private/looks.bin)
uv run python tools/build/pack_catalog.py

# 2. Use either of the other two pinned built-in packs for initial install
uv run python tools/build/pack_catalog.py --pack sigma4
uv run python tools/build/pack_catalog.py --pack fuji12

# 3. Verify integrity and hashes of all three built-in packs
uv run python tools/build/pack_builtin.py

# 4. Custom selection (strictly 1..18 recipes; substitute IDs as needed)
uv run python tools/build/pack_catalog.py --ids fuji-cc hncs-hasselblad sigma-fp2-forest-green

# 5. Explicitly include a limited_not_default historical recipe only after reviewing its limitations
uv run python tools/build/pack_catalog.py --ids hncs-leica --include-limited
```

Once `private/looks.bin` is generated, continue with the [LUT Installation Guide](../docs/install-lut.md). `.zvelook` files are editable final parameters—not commercial reference photos, DCPs, or LUT source assets; brand names describe stylistic targets only and imply no official algorithm or endorsement (see [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md)).

---

## 1. Three Built-in Packs (`looks/builtin/`, In-Camera Mixing Supported)

In the 7th menu tab, `1/3 自定义 LUT → 常用滤镜` deduplicates and regroups the three underlying packs into four brands (Sony 8 / Fujifilm 12 / Ricoh GR 2 / Sigma 4, 26 unique looks total), allowing per-slot replacement, removal, or reset-to-default with single-transaction `MENU` commit (see [3-Page Menu & 4-Brand Library](../docs/screen-color.md)):

| Pack ID | Menu Label | Count | Included Styles | Pack Flag |
| --- | --- | :---: | --- | --- |
| `original18` (default) | `原项目 18 款` | 18 | `ST`, `PT`, `NT`, `FL`, `FL2`, `FL3`, `IN`, `SH`; `ClassicChrome`, `ClassicNeg`, `NostalgicNeg`, `Astia`, `Velvia`, `ProNegHi`, `ProNegStd`, `Provia`; `GR_Positive`, `GR_Negative` | `--pack original18` |
| `sigma4` | `适马 4 款` | 4 | `Sigma PowderBlue`, `Sigma WarmGold`, `Sigma ForestGreen`, `Sigma Teal&Orange` | `--pack sigma4` |
| `fuji12` | `富士 12 款` | 12 | `ClassicChrome`, `ClassicNeg`, `NostalgicNeg`, `Astia`, `Velvia`, `ProNegHi`, `ProNegStd`, `Provia`, `RealaAce`, `Eterna`, `BleachBypass`, `Acros` | `--pack fuji12` |

---

## 2. Historical Installed Mixed 18 (`previous_default_selection`)

The table below preserves the 2026-11-29 on-camera installed bundle record and is no longer the argument-free default. Built-in `original18` and `fuji12` parameters come from lossless `builtin/` upstream packs and are not replaced by same-named historical refits.

| Slot | Recipe ID | Camera Menu Name | Status | Source Batch |
| :---: | --- | --- | --- | --- |
| 01 | `sony-fl2` | `FL2` | `installed_bundle` | `installed-five-look-update-20261129` |
| 02 | `sony-fl3` | `FL3` | `installed_bundle` | `installed-five-look-update-20261129` |
| 03 | `zv1m2-sh` | `SH` | `installed_bundle` | `installed-five-look-update-20261129` |
| 04 | `fuji-cc` | `ClassicChrome` | `installed_bundle` | `installed-five-look-update-20261129` |
| 05 | `fuji-nc` | `ClassicNeg` | `installed_bundle` | `installed-five-look-update-20261129` |
| 06 | `fuji-nn` | `NostalgicNeg` | `installed_bundle` | `installed-five-look-update-20261129` |
| 07 | `fuji-astia` | `Astia` | `installed_bundle` | `installed-five-look-update-20261129` |
| 08 | `fuji-velvia` | `Velvia` | `installed_bundle` | `installed-five-look-update-20261129` |
| 09 | `fuji-pnhi` | `ProNegHi` | `installed_bundle` | `installed-five-look-update-20261129` |
| 10 | `fuji-pnstd` | `ProNegStd` | `installed_bundle` | `installed-five-look-update-20261129` |
| 11 | `fuji-provia` | `Provia` | `installed_bundle` | `installed-five-look-update-20261129` |
| 12 | `ricoh-gr-pos` | `GR_Positive` | `installed_bundle` | `installed-five-look-update-20261129` |
| 13 | `ricoh-gr-neg` | `GR_Negative` | `installed_bundle` | `installed-five-look-update-20261129` |
| 14 | `hncs-hasselblad` | `HNCS` | `installed_bundle` | `installed-five-look-update-20261129` |
| 15 | `sigma-fp2-powder-blue` | `Sigma PowderBlue` | `installed_bundle` | `installed-five-look-update-20261129` |
| 16 | `sigma-fp2-warm-gold` | `Sigma WarmGold` | `installed_bundle` | `installed-five-look-update-20261129` |
| 17 | `sigma-fp2-forest-green` | `Sigma ForestGreen` | `installed_bundle` | `installed-five-look-update-20261129` |
| 18 | `sigma-fp2-teal-orange` | `Sigma Teal&Orange` | `installed_bundle` | `installed-five-look-update-20261129` |

---

## 3. Other Audited / Offline-Passed Optional Recipes (6)

| Recipe ID | Display Name | Status | Source / Notes |
| --- | --- | --- | --- |
| `zv1m2-st` | `ST` | `audited` | `original-18` (original entry restored after highlight regression audit) |
| `zv1m2-pt` | `PT` | `audited` | `original-18` (original entry restored after highlight regression audit) |
| `zv1m2-nt` | `NT` | `audited` | `original-18` (original entry restored after highlight regression audit) |
| `zv1m2-fl` | `FL` | `audited` | `original-18` (original entry restored after highlight regression audit) |
| `zv1m2-in` | `IN` | `audited` | `original-18` (original entry restored after highlight regression audit) |
| `sigma-bf-rich` | `Sigma Rich` | `offline_passed` | `redo-v2/rich` (passed neutral-RAW refit) |

---

## 4. Historically Limited Recipes (18, `limited_not_default`)

> The following recipes are archived for historical reference only. Their targets used local spatial operations that a fixed LUT cannot reproduce, so they are **excluded by default** and require `--include-limited` after acknowledging their limitations:

| Recipe ID | Display Name | Recipe ID | Display Name |
| --- | --- | --- | --- |
| `hncs-canon` | `Hncs Canon` | `hncs-leica` | `Hncs Leica` |
| `hncs-fuji-astia` | `Hncs Fuji Astia` | `hncs-nikon` | `Hncs Nikon` |
| `hncs-fuji-classic-chrome` | `Hncs Fuji Classic Chrome` | `hncs-olympus` | `Hncs Olympus` |
| `hncs-fuji-classic-negative` | `Hncs Fuji Classic Negative` | `hncs-panasonic` | `Hncs Panasonic` |
| `hncs-fuji-eterna-bleach-bypass` | `Hncs Fuji Eterna Bleach Bypass` | `hncs-pentax` | `Hncs Pentax` |
| `hncs-fuji-eterna-cinema` | `Hncs Fuji Eterna Cinema` | `hncs-phaseone` | `Hncs Phaseone` |
| `hncs-fuji-pro-neg-hi` | `Hncs Fuji Pro Neg Hi` | `hncs-ricoh-gr` | `Hncs Ricoh Gr` |
| `hncs-fuji-pro-neg-std` | `Hncs Fuji Pro Neg Std` | `hncs-sigma` | `Hncs Sigma` |
| `hncs-fuji-reala-ace` | `Hncs Fuji Reala Ace` | `hncs-sony` | `Hncs Sony` |

---

## 5. Compatibility Aliases (`aliases`, 4 Total)

| Alias ID | Target Recipe ID |
| --- | --- |
| `sigma-bf-powder-blue` | `sigma-fp2-powder-blue` |
| `sigma-bf-warm-gold` | `sigma-fp2-warm-gold` |
| `sigma-bf-teal-orange` | `sigma-fp2-teal-orange` |
| `hncs-fuji-nostalgic-neg` | `hncs-fuji-classic-chrome` |
