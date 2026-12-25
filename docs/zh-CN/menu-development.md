[English](../menu-development.md) | **简体中文**

[← 文档中心](README.md) · [功能与校色说明](screen-color.md) · [记录归档](../records/README.zh-CN.md) · [更新日志](../../CHANGELOG.zh-CN.md)

# ZV-1 LUT 菜单 UI/UX 权威设计与开发状态

> [!NOTE]
> **范围与验证边界声明**  
> 本页记录 Sony ZV-1（`2.01`）第 7 标签 **四页原生菜单**、**双风格自定义 Sony 对齐图标（顶栏 `Mutsumi`/`Normal` + View 32 左侧腰带徽标）**、**实体 `MENU` 键层级返回**、**四大品牌 26 款去重滤镜直选槽位库**、**双步进 LCD 校色器**，以及 `src/enhancements/` 的接入状态。  
> 所有 UI 交互、ELF 约束与 12 屏全尺寸（`640×480`）QEMU GPE 光栅/纹理实机模拟均已验证通过；2026-12-25 版本（四页第 7 标签、默认 `Mutsumi` / 实时切换 `Normal` 顶栏图标、Issue #7 模式冲突保护）已在本机 `ORIGINAL`（`1864 / 4 / 4 MiB`）ZV-1 2.01 上完成受控升级并获机主确认“完全正常！”（见 [2026-12-25 受控升级实机验收记录](../records/2026-12-25-hardware-upgrade.md)、[2026-12-05 正式修复记录](../records/2026-12-05-network-suspend-fix.md) 与 [历史调查归档](../records/README.zh-CN.md)）。仪器级 LCD 色彩准确度、外接输出和长期稳定性不据此视为通过。

---

## 1. 界面概览（四页原生顶栏 · 零 `< 返回` 行 · 双风格自定义图标）

插件通过原厂 `ViewSettingMenu` 在 6 个原厂标签后安全追加第 7 个原生多页标签（`1/4 自定义 LUT`、`2/4 屏幕色彩`、`3/4 屏幕精调`、`4/4 插件设置`），支持 **左右键直接翻页**、动态居中页标题（`menu + 0x5470`）、底部四点页码指示，全页无冗杂 `< 返回` 行，**完整保留原厂 1–6 标签与 Wi-Fi 路径**。

### 1.1 第 1 页：`1/4 自定义 LUT`（直达 View 32 与槽位管理）

```text
┌──────────────────────────────────────────────────────────┐
│ [📷1] [📷2] [🌐] [▶] [🧰] [★] [ Mutsumi / Normal 顶栏  ]│
├──────────────────────────────────────────────────────────┤
│                      自定义 LUT                     1/4 ▶│
├──────────────────────────────────────────────────────────┤
│  自定义 LUT                              ClassicChrome   │ ◀ 行1：View 32 选款（已启用显示当前风格；关闭态显示“关闭”）
│  滤镜强度                                         80%    │ ◀ 行2：View 32「强度」（关闭态提示“先选滤镜”）
│  对比度                                            +2    │ ◀ 行3：View 32「对比度」（关闭态提示“--”）
│  饱和度                                            -1    │ ◀ 行4：View 32「饱和度」（关闭态提示“--”）
│  高光/阴影                                     -3/+1     │ ◀ 行5：View 32「高光/阴影」（关闭态提示“--”）
│  常用滤镜                                原项目 18 款 >  │ ◀ 行6：直入 18 槽位管理（遇限提示“需冷启动再切”）
├──────────────────────────────────────────────────────────┤
│  🗑 ?                   ■ □ □ □              [MENU] 返回 │
└──────────────────────────────────────────────────────────┘
```

- **模式冲突前置保护（`system_menu.c` 与 `view + 0x865EE0`）**：从第 1 页行 1–5 进入 View 32 前，先调用索尼原厂创意风格禁用判定（`view + 0x5BDD48` `CmnViewInhUtil::isFactorOn(0, 0x16, 3, 1)` 与 `view + 0x5D1A72` `WrapperSettingUtil::isInhOn(0, 0, 0xF9)`）。在 `SCN`、`iAuto` 或“照片效果 开”等原生不支持创意风格的模式下，第 1 页原地提示 `当前模式不可用`，不调用 `openView(0x20, 0)` 且零副作用不改动 `g_lv` / `0xCF8418` / `zvc.cfg`；第 6 行（`常用滤镜`）与第 2–4 页不受影响。同时对 `ViewCreativeStyle::UserIsBootEnable`（`view + 0x865EE0`）加装兜底钩子，若原厂 `onLoad` 异常中止则自动清零 `g_lv.active` 并恢复 `0xCF8418` 与 `0x8636B0`。

### 1.2 第 2–4 页：`2/4 屏幕色彩`、`3/4 屏幕精调`、`4/4 插件设置` + 双步进调参页

| 页面 | 居中标题 | 菜单项（全实心功能行） | 交互说明 |
| --- | --- | --- | --- |
| **第 2 页 (`□ ■ □ □`)** | `屏幕色彩` | `屏幕校色` / `校色预设` / `对比原色` / `色温` / `色调` / `恢复原屏色彩` | 前三项开关/切换/对比后原位刷新；`色温`/`色调` 进入 `SYS_EDIT` |
| **第 3 页 (`□ □ ■ □`)** | `屏幕精调` | `饱和度` / `对比度` / `伽马` / `红色增益` / `绿色增益` / `蓝色增益` | 6 项均进入 5 行 `SYS_EDIT` 调节页（`-30..+30`） |
| **第 4 页 (`□ □ □ ■`)** | `插件设置` | `顶栏图标`（`Mutsumi` 默认 / `Normal`） | 无需退出菜单即可实时切换顶栏第 7 标签图标；经 CRC32 校验原子持久化至 `/setting/zvc/icon.cfg`（写入失败提示 `保存失败` 并保持原风格） |
| **数值调节 (`SYS_EDIT`)** | `调节 · <参数名>` | `保存并返回` / `增加 +1/+5` / `减少 -1/-5` / `调节步进 (±1 精细 / ±5 快速)` / `恢复归零` | 按 **`MENU`** 直接取消未保存草稿并返回来源页原光标行 |

### 1.3 直入式 18 槽位管理（`常用滤镜 → 品牌 → 滤镜`）

从 `1/4 自定义 LUT` 第 6 行直接进入 `SYS_SLOTS`（无“草稿模式 / 应用 / 放弃”确认墙）：

1. **`常用滤镜`（`SYS_SLOTS`，每页 5 槽位 + `下一页`，最多 4 页）**：显示 `槽位 01..18` 当前简码（空槽显示 `添加滤镜 >`）。
2. **`选择滤镜品牌`（`SYS_GROUP`，固定 6 行）**：
   - `索尼风格`（`8 款 >`：`ST`、`PT`、`NT`、`FL`、`FL2`、`FL3`、`IN`、`SH`）
   - `富士胶片`（`12 款 >`：8 款经典富士 + `RealaAce`、`Eterna`、`BleachBypass`、`Acros`）
   - `理光 GR`（`2 款 >`：`GR Positive`、`GR Negative`）
   - `适马色彩`（`4 款 >`：`PowderBlue`、`WarmGold`、`ForestGreen`、`Teal&Orange`）
   - `移除此槽位`（`移除并前移`，至少保留 1 款）
   - `恢复默认 18 款`（`原项目出厂排列`）
3. **实体 `MENU` 键层级返回与单事务自动提交**：`滤镜列表` → `选择品牌` → `常用滤镜` → `1/4 自定义 LUT`。从 `常用滤镜` 按 `MENU` 自动将当前所有更改合并为一次热更新写入与内核同步（未修改则 `0` 消耗 8 次冷启动网格缓存额度；失败时停留在槽位页提示，再次按 `MENU` 安全放弃并退出）。

### 1.4 View 32 实时取景编辑器（定制线框徽标 + 7 项调参栏）

```text
┌─────────┬──────────────────────────────────────────────────┐
│   ▲     │  自定义                                          │
│ [ Ntrl+]│  FL2                                             │
│ [ FL+ ] │                                                  │
│ [▓FL2▓] │              （实时取景预览画面）                 │
│ [ FL3+] │                                                  │
│ [ IN+ ] │                                                  │
│   ▼     │   [对比度] [高光] [阴影] [轻淡] [饱和度] [锐度] [强度] │
│         │     ±0      ±0     ±0     ±0     ±0     +5   100% │
├─────────┴──────────────────────────────────────────────────┤
│                             ◀▶选择  ●确定  [MENU]取消    │
└─────────┴──────────────────────────────────────────────────┘
```

- **View 32 自定义 Sony 风格徽标**：`关闭` 为无右上角星标的 `[OFF]`；`ST` / `PT` / `NT` 沿用索尼原生图标；其余 LUT 均渲染 `60×25`（于 `64×40` RGBA4444 画布内）高对比线框+星标简码（非聚焦白框、聚焦橙框），与原生图标对齐混排。
- **7 项底部实时参数**：`对比度(-9..+9)`、`高光(-9..+9)`、`阴影(-9..+9)`、`褪色(0..+9)`、`饱和度(-9..+9)`、`锐度(-5..+5)`、`滤镜强度(10%..100%)`。

---

## 2. 关键架构与二进制实现细节

| 模块 / 地址 | 实现说明 | 硬约束 / 门禁 |
| --- | --- | --- |
| **自定义图标生成** (`custom_icons.c`) | 挂载 `libObj.so + 0x806548`，动态输出 `type=4` RGBA4444 记录（`0x0205FF00..02` 与备用银行 `0x0205FF04..06` `96×64` 对齐原厂 `y=6..63`/`x=2..88` 顶栏文件夹标签，双缓冲支持在默认 `Mutsumi` `45×46` 全彩 RGBA4444 角色徽标与 `Normal` 4×4 超采样单色简约几何徽标间实时切换；`0x0205FF10..35` `64×40` 徽标），满足 `libObj.so` `w%16==0, h%8==0` 硬件纹理对齐边界 | `orig_img_lookup` 门禁 + 零外部动态库依赖 + 仅 `R_ARM_RELATIVE` |
| **模式冲突与中止兜底** (`0x5BDD48`/`0x5D1A72`/`0x865EE0`) | 进入 View 32 前先校验原厂 `isFactorOn(0, 0x16, 3, 1)` 与 `isInhOn(0, 0, 0xF9)`；通过 `zvc_boot_enable_guard` 挂钩 `ViewCreativeStyle::UserIsBootEnable`（`0x865EE0`），若 `onLoad` 返回 `0` 则恢复 `0xCF8418` 与 `0x8636B0` | `0x5BDD48`/`0x5D1A72` 8 字节只读门禁、`0x865EE0` 10 字节 `gates[]` 与失败全回退 |
| **View 32 腰带解析** (`0x843DBC`/`0x8447AC`) | `PAS_MenuDataSelectBeltBase` 原通过 `row[6]` 索引 `.rodata` 表；在 `libzvc_preload.so` 内注入 `.hidden %function` 无 PLT 跳板 `zvc_belt_icon_lo/hi`（共用 `belt_override` 19 行指针比对，零 `__aeabi_uidivmod` 依赖），仅在 `g_lv.active==1` 时替换非原生项为 `0x0205FF10..35` | `zvc_belt_binding` 走 `journal_write`，双站点均含 10 字节 `gates[]` 校验与失败全回退 |
| **硬件 `MENU` 键返回** (`0x2DBBD4`) | 拦截 `ViewSettingMenu` 返回键，子菜单消费并退回上级/恢复原光标，顶级页面直通原厂关闭逻辑 | `orig_menu_back` 8 字节门禁 |
| **原生标签冻结修复** (`zv1_menu_ui.h`) | 规避原 `0x0204E003` (`AppWidgetBase::InvisibleTextResid` 会调用 `TextSprite::freezeDrawText()`)，改用 `ZV1_STOCK_VISIBLE_RESID (0x0204E0DE)` 并由汇编传递 `r8` (`menu`) 提前缓存 `ctx->last_menu` | 第 2–4 页与全部子菜单动态居中标题与右侧数值 100% 稳定显示 |
| **12 KiB 菜单区与六文件体积** | `libzvc_preload.so PT_LOAD[0] = 32576 B (≤32768)`，`style_menu.bin = 3760 B (≤4096)`，`lut_view.bin = 7061 B (≤7168)` | 12288 字节空白区全扫描校验 |

---

## 3. 离线门禁与 QEMU 实机 UI 模拟验证入口

```powershell
# 1. 验证三组基础包与构建全量 LUT + ARM/UI 单测
uv run python tools/build/pack_builtin.py
uv run python tools/build/pack_catalog.py --pack original18
uv run python tools/build/build_all_lut.py

# 2. 原厂加载器 QEMU 与 LCD 驻留服务 QEMU 验证（Windows 需配 .exe 与 --qemu-bin-dir）
uv run python tools/qemu/test_zv1_lut_loader_qemu.py --qemu <qemu-system-arm> --kernel <vmlinux.bin>
uv run python tools/qemu/test_lcd_service_qemu.py --qemu <qemu-system-arm> --kernel <vmlinux.bin>
uv run python tools/qemu/test_lcd_process_lifecycle.py --qemu <qemu-system-arm> --kernel <vmlinux.bin>
uv run python tools/qemu/test_lcd_network_suspend.py --qemu <qemu-system-arm> --kernel <vmlinux.bin>
uv run python tools/build/test_enhancements.py
uv run python tools/build/review_lut.py
```

| 门禁项目 | 覆盖内容与通过状态 |
| --- | --- |
| **`build_all_lut.py`** | 50 项 ARM 启动/回滚/版本门禁 + 24 项菜单逻辑用例（含四页第 7 标签、实时 `Mutsumi`/`Normal` 双图标切换与 `icon.cfg` CRC 回退、模式冲突预检与 boot-enable 中止恢复）；`libzvc_preload.so` 无 `DT_NEEDED`/`DT_JMPREL`，`nm -u` 为空 |
| **`test_zv1_lut_loader_qemu.py`** | `native_loader_qemu_passed`（9 项原厂加载与守护标记全 `true`） |
| **`test_lcd_service_qemu.py`** | `lcd_service_arm_qemu_passed`（开机服务、模板复制、对比原色、银行隔离与回滚全通过） |
| **`test_lcd_network_suspend.py`** | 正式服务与菜单客户端在原厂卸载函数下通过校色开/关各 20 轮卸载及恢复，含客户端互斥冲突与挂载不被占用检查 |
| **`test_enhancements.py` & `review_lut.py`** | 488 项 LCD 参数 + 144 项 Fn 路由全通过；`Matching offline evidence verified.` |
| **UI 回放与 GPE 截图** | 2026-12-05 原厂 UI 回放 199 键全投递、20 个 RAM 检查点通过（详录见 [verification.json](../verification.json) 与 [2026-12-05 修复记录](../records/2026-12-05-network-suspend-fix.md)）；历史 QEMU GPE 12 屏 `640×480` 截图视觉核对通过 |

---

## 4. `src/enhancements/` 增强模块接入状态（GPL-3.0）

| 模块 | 当前状态 | 离线已验证 | 真机尚待确认 |
| --- | --- | --- | --- |
| **LCD 屏幕校色**<br>(`zv1_lcd_service.c` / `zv1_lcd_runtime.c` / `zvp_color_cal.c`) | **已接入六文件安装包**（开机后台服务 + RAM Slot0 写入 + 第 2/3 页 UI） | `lcd_service_arm_qemu_passed`、5 面板分支 65 对模板验证、UI 按键保存/对比/回退模拟通过 | 真实物理 LCD 通道观感、白点、外接 HDMI 输出隔离与视频拍摄表现（详见 [screen-color.md](screen-color.md)） |
| **原厂菜单/Fn/回放触控 (MTF2)**<br>(`zvp_menu_touch.c`) | **尚未接入**（仅主机手势与 Fn 状态机可测） | 144 项 Fn 路径主机测试通过 | ZV-1 触摸坐标 ABI、控件布局与 7 标签分派尚未完成真机验证 |

> [!NOTE]
> 2026-12-04 菜单性能候选版的离线 ARM 工作负载指令计数对比，已归档至 [2026-12-04 菜单性能基准记录](../records/2026-12-04-menu-performance.md)。

> [!CAUTION]
> **严禁跨机型混用与直接覆盖数据文件**  
> 禁止把 ZV-E10 的 `libzve10plugin.so`、内核模块或 LCD 物理地址刷入 ZV-1；已有早期安装的机身换配方必须走 `tools/flash/update_zv1_lut_bundle.py` 受控审核链，**严禁**直接用电脑覆盖已装机身的 `/setting/zvc/zve10_looks.bin`。
