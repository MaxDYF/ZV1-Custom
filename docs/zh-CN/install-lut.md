[English](../install-lut.md) | **简体中文**

[← 文档中心](README.md) · [环境准备](setup.md) · [四页菜单与屏幕色彩](screen-color.md) · [5GHz Wi-Fi](install-wifi.md) · [故障恢复](recovery.md)

# 安装 ZV-1 自定义滤镜（LUT）

> [!NOTE]
> **与 5GHz Wi-Fi 共存安装顺序**  
> 如果计划同时安装 **LUT** 与 **5GHz Wi-Fi**，请先完成两者的离线构建，在原厂 Wi-Fi 状态下完成共用双备份（`build_out/wifi/preflight-second`），**先完成本页 LUT 安装与冷启动验收，再执行 [5GHz Wi-Fi 安装](install-wifi.md)**。

## 流程总览

| 阶段 | 核心命令 | 需要接相机？ | 必须通过的门禁 |
| --- | --- | :---: | --- |
| **1. 选款与构建** | `pack_builtin.py` + `pack_catalog.py` + `build_all_lut.py` | 否 | 内置三包核验、1–18 款配方、50 个加载器场景、四页菜单/双风格图标/模式冲突保护/热切换/校色与只读采样器测试退出 `0` |
| **2. 原厂 QEMU** | `test_lcd_service_qemu.py` + `test_lcd_process_lifecycle.py` + `test_lcd_network_suspend.py`（均保留原厂加载器门禁）+ `review_lut.py` | 否 | `native_loader_qemu_passed`、9 项标记全 `true`、`lcd_service_arm_qemu_passed`、`lcd_process_lifecycle_passed`、`lcd_native_network_suspend_passed`、`install-review.json` 哈希一致 |
| **3. 共用双备份** | `build_wifi.py` + `preflight.py preflight-second` | **是** | `review_backups.py` 无未解释差异（详见 [Wi-Fi 第 2 节](install-wifi.md#2-双备份会话)） |
| **4. 探针与 RAM 预检** | `probe_zv1_lut.py` + `install_zv1_lut_upstream.py --preflight-only` | **是** | `preflight_passed`、`native_preload_check_passed=true`、`terminal_disabled=true` |
| **5. 持久安装** | `install_zv1_lut_upstream.py --backup-evidence ...` | **是** | `installed_waiting_for_activation`、`persistent_install_completed=true` |
| **6. 恢复与冷启动** | `restore_camera_drivers.ps1` + 拔电池 30 秒开机 | **是/机主** | 第 7 个“自定义”四页菜单与 `Mutsumi`/`Normal` 实时图标切换、View 32 定制线框徽标与七项调节、四大品牌 18 槽位直选与 `MENU` 提交及 JPEG 解码正常 |

---

## 1. 构建和离线门禁

先完成 [环境与固件准备](setup.md)。默认初始安装包为 **`original18`（原项目 18 款）**，并在启动库内置四大品牌 **26 款去重滤镜**（`索尼风格 8 款` / `富士胶片 12 款` / `理光 GR 2 款` / `适马色彩 4 款`）供机内从 `常用滤镜` 直入 18 槽位挑选混搭；你也可以在首次安装前通过 `--pack` 或 `--ids` 指定 1–18 款配方（见 [已适配 LUT 目录](../../looks/README.zh-CN.md) 与 [菜单 UI 设计](menu-development.md)）：

```powershell
uv run python tools/build/pack_builtin.py
uv run python tools/build/pack_catalog.py --pack original18
uv run python tools/build/build_all_lut.py
```

链路依次校验内置三包与固件指纹、生成成像模块与只读入口探针、执行 ARM 成像测试、校色与只读 LCD 采样器测试、构建 ZV-1 第 7 标签四页菜单 / 双风格自定义图标与 View 32、构建 freestanding 六文件包、执行 **50 个加载器场景**、24 项菜单 UI、双图标实时切换、模式冲突保护与热切换事务测试。所有命令退出 `0` 才继续；不代表 MTF2 或真实 LCD 物理观感已验收。

输出位于 `build_out/zv1-lut-upstream/prebuilt/`：
- `zvc_fl4.ko`、`style_menu.bin`、`lut_view.bin`、`zve10_looks.bin`、`zvc_boot.elf`、`libzvc_preload.so`  
  （`zve10_looks.bin` 是保留的上游文件协议名，内容和安装地址已适配 ZV-1，不应为了更名破坏协议。）
- **编译可复现性说明**：参考工具链为 Ubuntu 24.04 的 `arm-none-eabi-gcc (15:13.2.rel1-2) 13.2.1 20231009`。现已固定预汇编 `zv1_menu_arena.o`，同一工具链下 `libzvc_preload.so` 与 `zvc_boot.elf` 均为确定性 SHA-256；若本机使用的 `arm-none-eabi-gcc` 版本不同（例如其他发行版/Windows 官方版），产物哈希可能合法存在差异，只要本机完整通过下方的原厂加载器 QEMU 与 `review_lut.py` 门禁即可。

用自行构建或自备的匹配 QEMU 执行原厂加载器测试（示例为 Linux/WSL；Windows 请传入 Windows 版 `.exe` 与 `--qemu-bin-dir`）：

```sh
uv run python tools/qemu/test_lcd_service_qemu.py \
  --qemu work/qemu/build/arm-softmmu/qemu-system-arm \
  --kernel firmware/zv1-2.01/firmware.tar_unpacked/0700_part_image/dev/nflasha3_unpacked/vmlinux.bin
uv run python tools/qemu/test_lcd_process_lifecycle.py \
  --qemu work/qemu/build/arm-softmmu/qemu-system-arm \
  --kernel firmware/zv1-2.01/firmware.tar_unpacked/0700_part_image/dev/nflasha3_unpacked/vmlinux.bin
uv run python tools/qemu/test_lcd_network_suspend.py \
  --qemu work/qemu/build/arm-softmmu/qemu-system-arm \
  --kernel firmware/zv1-2.01/firmware.tar_unpacked/0700_part_image/dev/nflasha3_unpacked/vmlinux.bin
uv run python tools/build/review_lut.py
```

**门禁要求**：`qemu_arm_mixed_catalog_passed`、`native_loader_qemu_passed`、九个标记（`ENV_OK`、`CHILD_OK`、`GLOBAL_OK`、`GLOBAL_CHILD_OK`、`DISABLE_OK`、`IM_FORK_OK`、`GUARD_OK`、`ROLLBACK_OK`、`CHECK_COMPLETE`）全部为 `true`、退出码 `0`，且生成匹配包哈希的 `install-review.json`。

校色服务包还必须通过 `lcd_process_lifecycle_passed` 和 `lcd_native_network_suspend_passed`（校色开/关各 20 轮），并匹配 boot/preload 与测试源码哈希；原厂网络卸载测试不等于完整实机电源循环。

> [!CAUTION]
> 该记录仅是离线技术检查，不是替机主授权。修改包或更换配方后必须重新构建与测试，**禁止手改 JSON 为 passed**。

---

## 2. 备份与真机预检

先检查[存储规格](install-wifi.md#storage)。`1864 / 4 / 4 MiB`（`ORIGINAL`）与 `1888 / 2 / 2 MiB`（`ALT_1888`）在通过全部 16 个官方 2.01 分区起点/长度、机身标识与共用双备份核验后，均可按完整流程执行只读探针、RAM 预检（传入 `--live-snapshots`）及持久安装（传入 `--backup-evidence`）。遇到 `ALT_1888` 时工具会输出非阻塞的 `storage_warning`，提示该 eMMC 规格已完成离线与索尼 ZV-1 2.01 原厂内核 + `emmc.ko` QEMU 虚拟机验证但尚未经维护者真机实测——请确保供电稳定、妥善留存完整双备份，遇任何门禁不符立即停止。

1. 先执行 `uv run python tools/build/build_wifi.py` 准备共用备份预检所需的候选元数据（这一步不安装 Wi-Fi）。
2. 获得机主对 USB 服务操作、备份和 RAM 入口测试的授权后，按 [Wi-Fi 指南第 2 节](install-wifi.md#2-双备份会话) 做完整双备份（目录为 `build_out/wifi/preflight-second`）并关闭会话；这一步并不安装 Wi-Fi。该备份预检面向原厂 Wi-Fi 属性，已修改机身需先检查状态而非重置属性。所有备份只存本地。
3. 运行只读探针（显式加载只读内核入口检查模块，并在完成后卸载）：

```powershell
uv run python tools/flash/probe_zv1_lut.py --pmca-root tools/Sony-PMCA-RE --research-root . --gate-module build_out/zv1-lut/zv1_lut_probe.ko --output private/lut-probe-01
```

原指令、LIRO（`adr=1666998272` 即 `0x635c6000`）和内核不匹配就停止。`/tmp_network` 必须是 `tmpfs`，**不能替换为 `/tmp`**。

4. 验证真实 BusyBox 对精确入口库的加载，并保存工作/设置/WBI 双备份（`--preflight-only` 会上传和运行 RAM 入口测试，但不安装启动项）：

```powershell
uv run python tools/flash/install_zv1_lut_upstream.py --root . --research-root . --pmca-root tools/Sony-PMCA-RE --review build_out/zv1-lut-upstream/install-review.json --live-snapshots build_out/wifi/preflight-second --output private/lut-preflight-01 --preflight-only
```

**门禁要求**：`preflight_passed`、`native_preload_check_passed=true`、`terminal_disabled=true`。传入完整双快照的差异说明会重新校验文件大小和哈希；其他分区双备份在本阶段生成。

---

## 3. 持久安装

机主授权写入范围：`/setting/zvc` 六文件、保留已有条目的 `/etc/ld.so.preload`；如有效 WBI 存在，还包括官方工具失效 WBI 前 512 字节并完整回读。使用之前成功的预检备份，不再重复获取大快照：

```powershell
uv run python tools/flash/install_zv1_lut_upstream.py --root . --research-root . --pmca-root tools/Sony-PMCA-RE --review build_out/zv1-lut-upstream/install-review.json --backup-evidence private/lut-preflight-01 --output private/lut-install-01
```

**门禁要求**：`installed_waiting_for_activation`、`persistent_install_completed=true`、全局 BusyBox 启动检查成功、WBI 原已失效或前 512 字节变化完整核对、终端关闭成功。每次输出目录必须全新。超时或掉线后保留现场与报告，**先读回现状，不自动重发安装**。

---

## 4. 冷启动与机主实机验收

> [!IMPORTANT]
> `installed_waiting_for_activation` **不等于安装完成**。必须关闭服务、恢复驱动（`pwsh -File scripts/restore_camera_drivers.ps1` 并核对 `USBSTOR`），再由机主完成真实冷启动与功能确认。

### 4.1 物理冷启动操作

1. 断开 USB 线缆、相机电源开关拨至 OFF、等待存取灯彻底熄灭。
2. **取下电池等待约 30 秒**，再装回电池并开机。

### 4.2 实机功能核对清单

- **第 7 标签四页原生菜单**：
  - 确认原厂 `MENU` 顶栏出现第 7 个 **与原厂对齐的自定义图标**（默认 `Mutsumi` 角色），支持左右切换四页且无 `< 返回` 行：`1/4 自定义 LUT`（`自定义 LUT` / `滤镜强度` / `对比度` / `饱和度` / `高光/阴影` / `常用滤镜`）、`2/4 屏幕色彩`（`屏幕校色` / `校色预设` / `对比原色` / `色温` / `色调` / `恢复原屏色彩`）、`3/4 屏幕精调`（`饱和度` / `对比度` / `伽马` / `红/绿/蓝增益`）、`4/4 插件设置`（`顶栏图标`：`Mutsumi` / `Normal`）。
  - 确认在 `4/4 插件设置` 点击 `顶栏图标` 可在不退出菜单的前提下实时切换顶栏图标（`Mutsumi` / `Normal`），并在重启后保持所选样式。
  - 确认在原厂禁用创意风格的模式（如 `SCN`、`iAuto` 或“照片效果 开”）下点击第 1 页行 1–5 时仅原地提示 `当前模式不可用` 且不死机，切回 `P/A/S/M` 并关闭照片效果后可正常进入 View 32。
  - 确认默认关闭时取景与拍摄颜色正常，顶部标题、底部四点（`■ □ □ □`）及关闭态引导（`先选滤镜` / `--`）正常。
- **View 32 与屏幕校色**：
  - 进入 View 32 确认左侧腰带 `[OFF]`、原生 `[Std.+]/[Port.+]/[Ntrl]` 与自定义 `[FL]/[FL2]` 等线框+星标徽标显示锐利；选定风格、调整底部 7 项参数并保存，退出后再次进入确认参数回显、第 1 页行 1–5 快捷跳转及切回关闭正常。
  - 左右翻页进入 `2/4 屏幕色彩` / `3/4 屏幕精调`，检查 5 行双步进调参器（`±1 精细 / ±5 快速`）保存及按实体 `MENU` 取消并恢复光标正常（校色硬件范围另见 [四页菜单与屏幕色彩](screen-color.md)）。
- **四大品牌 18 槽位管理与热更新**：
  - 进入 `1/4 自定义 LUT → 常用滤镜` 直达 18 槽位分页列表，选任一槽位从 `索尼风格 / 富士胶片 / 理光 GR / 适马色彩` 替换或对调配方（或测试移除/恢复默认 18 款）。
  - 按实体 **`MENU`** 逐级退回（`滤镜列表 → 选择品牌 → 常用滤镜 → 第 1 页`）并自动完成单事务热更新，核对未替换配方的调色保留且新包正常加载（单次开机热更新上限为 8 次，无改动退出不消耗额度）。
- **拍照验证与记录归档**：
  - 固定曝光与白平衡拍摄 JPEG 并检查文件解码正常（不要把 QEMU 截图当真机确认）。
  - 把机主确认原文、实际测试范围和包 SHA-256 写入 `private/activation.json`；未收到确认前状态保持等待验收。

> 视频及长期稳定性需另行测试；SD 导入弹窗与 MTF2 触控尚未适配，不宣称支持。

---

## 5. 换配方、升级与停用

### 5.1 机内配置与安装前选款

- **机内配置常用槽位**：`1/4 自定义 LUT → 常用滤镜` 从四大品牌（26 款去重配方）挑选或移除/恢复默认；按实体 **`MENU`** 键自动单事务提交，不变项保留调色；无实质改动直接 `MENU` 退出不消耗热更新额度。提交完成后滤镜重置为关闭；单次冷启动最多 8 次 3D 网格缓存分配（见 [8 次上限原理](screen-color.md#四大品牌-26-款去重滤镜库与直入式-18-槽位管理)），关机重启即清零恢复。
- **安装前自定义组合**：安装前可通过 `pack_catalog.py --ids ...` 任选目录中 1–18 款重新构建打包。

### 5.2 已装旧版 LUT 与本项目 5GHz 的整包升级

此入口只接受 `tools/flash/zv1_upgrade.py` 固定的已知旧代际可执行文件哈希集合（含早期 2.01、菜单/校色版及 2026-12-05 网络休眠修复版），以及已知 5GHz 库和 `54 / 01 / 02 / 16` 属性组合；不把未知或混合状态视作可升级。Wi-Fi 只读核对，升级不修改 Wi-Fi 或有效 WBI。

1. 完成只读安装清单采集，保存实际六文件、配置及 `preload`；用 `prepare_zv1_upgrade.py --inspection <result.json> --output <new-review.json>` 绑定旧版本与经过原厂加载器 QEMU 验证的新包。先运行 `tools/build/test_upgrade.py`，升级入口会校验测试报告与脚本哈希。
2. 共用备份会话明确增加 `--installed-wifi-read-only`，例如 `preflight.py preflight-second --installed-wifi-read-only`。它仍只有 `inspect / snapshots / backup / close` 四种只读动作，默认首次安装门禁仍要求原厂 Wi-Fi。旧的失败目录先完整保留，再使用全新目录。
3. 完成并关闭双备份会话，运行 `review_backups.py`。该检查逐份核对用户区、B0/B1/WBI 的长度与哈希；B0/B1/WBI 必须完全相同，用户区只允许既定 `.etools` 差异。重新核对旧执行文件、用户配置及已失效 WBI 后，才可执行 `disable_lut.py --write` 并保存回读收据。
4. 恢复 USB 驱动，机主拔线、关机、取电池约 30 秒再开机。必须确认旧成像模块已退出；不能通过删除“已加载模块”检查在线覆盖旧运行态。
5. 运行原只读 LUT 探针，再运行 `install_zv1_lut_upstream.py --preflight-only`，同时传入 `--upgrade-from <new-review.json> --disable-receipt <disable-output/result.json>`，其余固件、包审核、双备份参数与首次安装一致。预检拒绝仍在运行的成像模块、变化的旧文件、无归属停用标记或有效 WBI。
6. 使用上述同一升级清单和停用收据，传入成功的 `--backup-evidence` 执行持久安装。事务保留已有 `zve10_looks.bin`、`zvc.cfg`、`lcd.cfg` 与 `preload`；旧执行文件在相机上有逐文件备份。失败回退时保持停用；结果未知时保留停用、维护锁和证据，不自动重试。仅在全部文件回读、用户文件保留及原厂 BusyBox 加载检查通过后，移除本次停用标记。
7. 恢复驱动并再次取电池冷启动，按第 4 节完成机主验收。初始仍保留机主原有配方；新内置原项目 18 款可从机内“恢复默认 18 款”选择，升级事务本身不重置调色数据。

### 5.3 受控更换数据配方与停用

- **已安装机身受控更换数据配方**：保留 `tools/flash/update_zv1_lut_bundle.py` 用于带 `bundle-update-review.json`、颜色验收、ARM 数组验证和已安装五执行文件哈希的受控数据更新，契约见该脚本的 `validate_selection_review` / `validate_colour_acceptance`。**禁止直接覆盖相机数据文件**，也**不能把该数据更新工具当作菜单执行文件升级器**。
- **停用**：日常关闭使用相机菜单“关闭”；需要禁止下一次启动加载时，见 [恢复指南](recovery.md#2-lut-停用)。
