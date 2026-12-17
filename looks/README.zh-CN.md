[English](README.md) | **简体中文**

# 已适配 LUT 目录与内置滤镜包

本目录保留 **42 份历史适配 `.zvelook` 配方**及 **4 个名称/旧版本别名**，并在 `builtin/` 单独保存原项目 18 款及富士 12 款的固定上游版本。相同 ID 的不同参数版本不相互覆盖；[catalog.json](catalog.json) 保存历史适配理由，[内置包目录](builtin/catalog.json) 固定新菜单三组内置包的内容与哈希。

> [!IMPORTANT]
> **18 槽位限制与机内四大品牌直选**  
> 相机原生自定义创意风格菜单一次**最多仅支持 18 个槽位**，不能把整个目录同时刷入。  
> 默认安装包为 **`original18`（原项目 18 款）**，并在启动库内置四大品牌共 26 款完全去重独立配方（索尼风格 8 / 富士胶片 12 / 理光 GR 2 / 适马色彩 4），从 `1/3 自定义 LUT → 常用滤镜` 直入槽位挑选、按实体 `MENU` 键单事务自动提交；首次安装前也可用 `--ids` 任选 1–18 款自定义组合。

---

## 选款与质量分级政策

- **内置三组包（`looks/builtin/`，默认 `original18`）**：新菜单开发版默认打包 `original18`，不包含适马或 HNCS。新内置包未经真机颜色实测，不继承历史配方的颜色验收结论。
- **历史安装 18 款（`installed_bundle`）**：保留 2026-11-29 实机最后成功安装包记录（`previous_default_selection`），供对照参考。
- **可选已审计/离线通过款（`audited` / `offline_passed`）**：包含原始 5 款与中性 RAW 重拟合通过的 `sigma-bf-rich`。
- **历史局限款（`limited_not_default`）**：旧 HNCS 的其余品牌/富士风格仅有一份历史适配，因原目标含局部空间操作（如 CLAHE），固定点色 LUT 无法完整复现。遵照保留全部已适配 LUT 的要求收录，**不放入默认安装包，也不得宣称为质量通过**；必须了解其局限并显式传递 `--include-limited` 才会打包。
- **跨数据集提示**：旧 BF PowderBlue/WarmGold/TealOrange 作为别名指向后续 FP2 版本；二者参考目标不同，表示项目实际采用的替代版本，**不是跨不同数据集比较 ΔE 后得到的严格全局最优**。HNCS Classic Chrome 与 Nostalgic Neg 参数相同，只保存一份。详细指标摘要见 [selection-evidence.json](selection-evidence.json)。

---

## 打包命令示例

```powershell
# 1. 默认内置包 original18（原项目 18 款，输出到 private/looks.bin）
uv run python tools/build/pack_catalog.py

# 2. 改用另外两组内置固定包作为初始安装包
uv run python tools/build/pack_catalog.py --pack sigma4
uv run python tools/build/pack_catalog.py --pack fuji12

# 3. 验证三组内置包完整性与哈希
uv run python tools/build/pack_builtin.py

# 4. 自定义选择（严格 1..18 款，按需替换 ID）
uv run python tools/build/pack_catalog.py --ids fuji-cc hncs-hasselblad sigma-fp2-forest-green

# 5. 仅在阅读并知悉局限后，才显式选入 limited_not_default 历史配方
uv run python tools/build/pack_catalog.py --ids hncs-leica --include-limited
```

输出 `private/looks.bin` 后，继续按 [LUT 安装指南](../docs/zh-CN/install-lut.md) 构建与验证。`.zvelook` 是可编辑最终参数，不是商业参考照片/DCP/LUT 源素材；品牌名称仅用于描述风格来源，不代表官方算法或授权，来源边界见 [第三方说明](../THIRD_PARTY_NOTICES.md)。

---

## 1. 内置三组滤镜包（`looks/builtin/`，支持机内挑选与混搭）

相机菜单第 7 标签 `1/3 自定义 LUT → 常用滤镜` 将底层三组数据去重重组为四大品牌（索尼风格 8 款 / 富士胶片 12 款 / 理光 GR 2 款 / 适马色彩 4 款，共 26 款独立配方），支持逐槽位直接替换/移除/恢复默认，按实体 `MENU` 键自动单事务提交（详见 [三页菜单与四大品牌滤镜库](../docs/zh-CN/screen-color.md)）：

| 包 ID | 菜单显示 | 数量 | 内含风格 | 打包参数 |
| --- | --- | :---: | --- | --- |
| `original18`（默认） | `原项目 18 款` | 18 | `ST`、`PT`、`NT`、`FL`、`FL2`、`FL3`、`IN`、`SH`；`ClassicChrome`、`ClassicNeg`、`NostalgicNeg`、`Astia`、`Velvia`、`ProNegHi`、`ProNegStd`、`Provia`；`GR_Positive`、`GR_Negative` | `--pack original18` |
| `sigma4` | `适马 4 款` | 4 | `Sigma PowderBlue`、`Sigma WarmGold`、`Sigma ForestGreen`、`Sigma Teal&Orange` | `--pack sigma4` |
| `fuji12` | `富士 12 款` | 12 | `ClassicChrome`、`ClassicNeg`、`NostalgicNeg`、`Astia`、`Velvia`、`ProNegHi`、`ProNegStd`、`Provia`、`RealaAce`、`Eterna`、`BleachBypass`、`Acros` | `--pack fuji12` |

---

## 2. 历史安装的混合 18 款（`previous_default_selection`）

下表保留 2026-11-29 实机安装包记录，不再是不带参数打包时的默认包。内置 `original18` 与 `fuji12` 参数来自 `builtin/` 无损上游包，不会用同名历史重拟合配方替代。

| 槽位 | 配方 ID | 相机菜单显示名 | 状态 | 来源批次 |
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

## 3. 其他已审计 / 离线通过的可选配方（6 款）

| 配方 ID | 显示名 | 状态 | 来源 / 说明 |
| --- | --- | --- | --- |
| `zv1m2-st` | `ST` | `audited` | `original-18`（高光回归审计恢复原始条目） |
| `zv1m2-pt` | `PT` | `audited` | `original-18`（高光回归审计恢复原始条目） |
| `zv1m2-nt` | `NT` | `audited` | `original-18`（高光回归审计恢复原始条目） |
| `zv1m2-fl` | `FL` | `audited` | `original-18`（高光回归审计恢复原始条目） |
| `zv1m2-in` | `IN` | `audited` | `original-18`（高光回归审计恢复原始条目） |
| `sigma-bf-rich` | `Sigma Rich` | `offline_passed` | `redo-v2/rich`（中性 RAW 重拟合通过版本） |

---

## 4. 已知局限的历史配方（18 款，`limited_not_default`）

> 以下配方仅作历史适配存档，原目标含局部空间操作，固定 LUT 无法完整复现，**默认不打包**。仅当机主已知悉局限时才可通过 `--include-limited` 选用：

| 配方 ID | 显示名 | 配方 ID | 显示名 |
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

## 5. 兼容别名（`aliases`，共 4 项）

| 别名 ID | 实际指向配方 ID |
| --- | --- |
| `sigma-bf-powder-blue` | `sigma-fp2-powder-blue` |
| `sigma-bf-warm-gold` | `sigma-fp2-warm-gold` |
| `sigma-bf-teal-orange` | `sigma-fp2-teal-orange` |
| `hncs-fuji-nostalgic-neg` | `hncs-fuji-classic-chrome` |
