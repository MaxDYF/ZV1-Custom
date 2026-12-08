[← 项目首页](README.md) · [文档中心](docs/README.md) · [更新日志](CHANGELOG.md)

# 来源、致谢与许可

---

## 1. 主项目协议与本地适配

本仓库整体采用 **[GNU General Public License v3.0 (GPL-3.0)](LICENSE)** 开源（与链接入最终插件二进制 `libzvc_preload.so` 与 `zvc_boot.elf` 的 GPL-3.0 组件保持一致）。

仓库早期部分架构与文档从本地 `ZVE10-Astra-Public`（`ZVE10-ASTRA-Port Contributors`）的 ZV-1 专属源文件及 Wi-Fi 工作记录中的原创源码整理，其原始 MIT 许可声明已完整保留于 [licenses/zve10-astra-MIT.txt](licenses/zve10-astra-MIT.txt)。新增文档、整合脚本及组合二进制遵循根 `LICENSE`（GPL-3.0）；原有 MIT 与 GPL-2.0 上游文件均保留其原始版权与许可声明，不代表对 Sony 固件或第三方素材取得授权。

`zvcolor/devprobe.py`、`ramhello.py`（仅保留有界交换部分）、`acquisition.py` 和 USB 驱动脚本来自机主本地 `ZV1-hack` 研究代码，仅迁入此次链路需要的源文件。

---

## 2. 参考与上游仓库清单

| 范围 / 用途 | 来源仓库及固定版本 | 原项目许可 |
| --- | --- | --- |
| `vendor/custom-lut`（LUT 核心协议、内核模块与加载链） | [`dino2048/ZV-E10-Custom-LUT`](https://github.com/dino2048/ZV-E10-Custom-LUT)，`660c5dcb35c15c13299cb2c5d87329a7c3354427` | MIT（[custom-lut-MIT.txt](licenses/custom-lut-MIT.txt)） |
| `vendor/toolkit`（Backup 与公共接口） | [`dino2048/zv-e10-toolkit`](https://github.com/dino2048/zv-e10-toolkit)，本地快照的 Backup 与公共接口 | MIT（[toolkit-MIT.txt](licenses/toolkit-MIT.txt)） |
| `tools/wifi/patch.s`、`restore.s`（5GHz Wi-Fi 解锁） | [`dino2048/ZV-E10-5GHz-WiFi-Unlock`](https://github.com/dino2048/ZV-E10-5GHz-WiFi-Unlock)，ZV-1 字节/偏移适配 | MIT（[wifi-MIT.txt](licenses/wifi-MIT.txt)） |
| `src/enhancements/`（屏幕色彩校色核心与 MTF2 手势辅助） | [`nolan2628/ZVE10-Plugin`](https://github.com/nolan2628/ZVE10-Plugin)，`44d74f5b82184b7c4cb60d2d9e1e9399e49f7114` | GPL-3.0（[src/enhancements/LICENSE](src/enhancements/LICENSE)） |
| `tools/Sony-PMCA-RE`（初始化取得，不入 Git） | [`ma1co/Sony-PMCA-RE`](https://github.com/ma1co/Sony-PMCA-RE)，`a82f5baaa8e9c3d9f28f94699e860fb2e48cc8e0` | 原仓库 MIT |
| `tools/fwtool`（初始化取得，不入 Git） | [`ma1co/fwtool.py`](https://github.com/ma1co/fwtool.py)，`cdba742b73eed5981480c326aeb30033aabf0223` | 原仓库 MIT |
| `vendor/qemu` 与其派生修改（CXD90045 平台仿真） | [`ma1co/qemu`](https://github.com/ma1co/qemu)，`1909382c0d3533051cead7fde70ca8e84807ee14` | GPL-2.0（[qemu-GPL-2.0.txt](licenses/qemu-GPL-2.0.txt)；各原文件保留各自声明） |
| `tools/wdi/x64/wdi-simple.exe`（Windows 用户自备，不随仓库分发） | [`pbatard/libwdi`](https://github.com/pbatard/libwdi)（`libusb0` 驱动切换主机工具） | LGPL-3.0 |

- QEMU 补丁及板级派生代码按其 GPL-2.0 原许可处理（`vendor/qemu/` 另包含从本地 `ZV1-hack` 迁入的 GPL-2.0 CXD90045 诊断设备模型：`bionz_wdt_observe.c`、`a5_private_wdt.c`、`a5mp_private_wdt.c`、`sony_xdmac_diagnostic.c`、`zv1_gles_clock_config.c`）。本仓库未分发 QEMU 可执行文件或 `wdi-simple.exe`。
- `manifests/custom-lut-source.json` 固定每份源文件哈希并标注本地测试修改（允许 1–18 个自备配方）。上游实现中的 ZV-E10 名称保留在协议/源代码内，不能据此运行上游默认硬件 CLI。

---

## 3. 菜单、校色增强与 LUT 配方

- **菜单派生**：`src/menu/` 是上述固定 MIT 上游的 ZV-1 菜单派生实现，保留 [src/menu/LICENSE](src/menu/LICENSE)。`looks/builtin/` 的原 18 与富士 12 从同一固定提交的配方包无损解码，逐字节重建核对；详见 [菜单 UI 设计与开发状态](docs/menu-development.md)。
- **GPL-3.0 校色增强**：`src/enhancements/` 的校色计算及手势辅助函数派生自 [`nolan2628/ZVE10-Plugin`](https://github.com/nolan2628/ZVE10-Plugin/tree/44d74f5b82184b7c4cb60d2d9e1e9399e49f7114)，按 GPL-3.0 保留独立 `LICENSE` 和源文件哈希记录。校色计算现已与 GPL-3.0 的 `src/menu/system_menu.c`、ZV-1 LCD 客户端链接到 `libzvc_preload.so`；校色计算与常驻 LCD 服务也链接到 `zvc_boot.elf`，这两个组合程序以及整仓整体发行均按 GPL-3.0 处理；原有 MIT 文件保留原许可。MTF2 辅助代码仍未接入运行链。
- **LUT 配方边界**：`looks/` 按机主明确要求收录已适配的最终参数，同一风格选证据最充分版本，详细来源和局限逐条写在 `catalog.json` 中。它们不是品牌官方滤镜，不附原始 DCP、XMP、cube、照片、RAW、TIFF 或训练素材。本仓库没有为衍生风格参数作出“所有权利问题均已解决”的保证。

---

## 4. Git 排除内容与发布方式

Sony 官方更新包、`av-cam`、系统/菜单库、内核、专有 ELF、固件镜像、机身快照、Backup 数据库、无线 NVRAM/校准资料、私人日志和照片均不入版本控制。默认仅跟踪源码、最终 `.zvelook`、元数据、文档和许可证；编译结果与下载的工具放忽略目录。发布时使用 `git archive`，不复制整个工作文件夹。
