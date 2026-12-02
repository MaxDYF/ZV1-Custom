# 来源与许可

## 主项目与本地适配

本仓库从本地 ZVE10-Astra-Public 的 ZV-1 专属源文件与 Wi-Fi 工作记录中的原创源码整理。根 LICENSE 保留原项目 MIT 声明。新增文档和整合脚本沿用该项目声明；不代表对 Sony 固件或第三方素材取得授权。

`zvcolor/devprobe.py`、`ramhello.py`（只保留有界交换部分）、`acquisition.py` 和 USB 驱动脚本来自机主本地 ZV1-hack 研究代码，仅迁入此次链路需要的源文件。

## 上游代码

| 范围 | 来源及版本 | 许可 |
| --- | --- | --- |
| vendor/custom-lut | dino2048/ZV-E10-Custom-LUT，660c5dcb35c15c13299cb2c5d87329a7c3354427 | MIT，licenses/custom-lut-MIT.txt |
| vendor/toolkit | dino2048/zv-e10-toolkit，本地快照的 Backup 与公共接口 | MIT，licenses/toolkit-MIT.txt |
| tools/wifi/patch.s、restore.s | dino2048/ZV-E10-5GHz-WiFi-Unlock，ZV-1 字节/偏移适配 | MIT，licenses/wifi-MIT.txt |
| tools/Sony-PMCA-RE（初始化取得，不入 Git） | ma1co/Sony-PMCA-RE，a82f5baaa8e9c3d9f28f94699e860fb2e48cc8e0 | 原仓库 MIT |
| tools/fwtool（初始化取得，不入 Git） | ma1co/fwtool.py，cdba742b73eed5981480c326aeb30033aabf0223 | 原仓库 MIT |
| vendor/qemu 与其派生修改 | ma1co/qemu，1909382c0d3533051cead7fde70ca8e84807ee14 | GPL-2.0，licenses/qemu-GPL-2.0.txt；各原文件保留各自声明 |

QEMU 补丁及板级派生代码不是 MIT；构建或再发布时按其原许可处理。未分发 QEMU 可执行文件。`manifests/custom-lut-source.json` 固定每份源文件哈希并标注本地测试修改（允许 1..18 个自备配方）。上游实现中的 ZV-E10 名称保留在协议/源代码内，不能据此运行上游默认硬件 CLI。

## 最终 LUT 配方

looks/ 按机主明确要求收录已适配的最终参数，同一风格选证据最充分版本，详细来源和局限逐条写在 catalog 中。它们不是品牌官方滤镜，不附原始 DCP、XMP、cube、照片、RAW、TIFF 或训练素材。本仓库没有为衍生风格参数作出“所有权利问题均已解决”的保证；目前仅创建机主要求的本地仓库，未上传公共平台。

## 排除内容

Sony 官方更新包、av-cam、系统/菜单库、内核、专有 ELF、固件镜像、机身快照、Backup 数据库、无线 NVRAM/校准资料、私人日志和照片均不入版本控制。默认仅跟踪源码、最终 .zvelook、元数据、文档和许可证。编译结果与下载的工具放忽略目录。发布时使用 git archive，不复制整个工作文件夹。
