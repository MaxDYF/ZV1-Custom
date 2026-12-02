# 安装 ZV-1 自定义滤镜

## 1. 构建和离线门禁

先完成 [环境与固件准备](setup.md)。选择默认已适配 18 款，或者按 [目录](../looks/README.md) 自选；已有相机滤镜包默认会被上游安装事务保留，首次安装不会默认启用滤镜。

```powershell
uv run python tools/build/pack_catalog.py
uv run python tools/build/build_all_lut.py
```

链路依次检查固件、生成成像模块、生成只读入口探针、执行 ARM 成像测试、构建 ZV-1 菜单、构建 freestanding 六文件包、执行 33 个加载器场景和 10 项菜单逻辑。所有命令退出 0 才继续。输出在 `build_out/zv1-lut-upstream/prebuilt`：

`zvc_fl4.ko`、`style_menu.bin`、`lut_view.bin`、`zve10_looks.bin`、`zvc_boot.elf`、`libzvc_preload.so`。`zve10_looks.bin` 是保留的上游文件协议名，内容和安装地址已经适配 ZV-1，不应为了更名破坏协议。

用自己构建的匹配 QEMU 执行原厂加载器测试，示例为 Linux：

```sh
uv run python tools/qemu/test_zv1_lut_loader_qemu.py   --qemu work/qemu/build/arm-softmmu/qemu-system-arm   --kernel firmware/zv1-2.01/firmware.tar_unpacked/0700_part_image/dev/nflasha3_unpacked/vmlinux.bin
uv run python tools/build/review_lut.py
```

要求 `native_loader_qemu_passed`、九个标记全部 true、退出码 0，且生成匹配包哈希的 `install-review.json`。该记录是离线技术检查，不是替机主授权。修改包或更换配方后重新构建、测试，禁止手改 JSON 为 passed。

## 2. 备份与真机预检

先执行 `uv run python tools/build/build_wifi.py` 准备共用备份预检所需的候选元数据（不安装 Wi-Fi）。在获得机主对 USB 服务操作、备份和 RAM 入口测试的授权后，按 [Wi-Fi 指南第 2 节](install-wifi.md#2-双备份会话) 做完整双备份并关闭会话；这一步并不安装 Wi-Fi。该备份预检面向原厂 Wi-Fi 属性，已修改机身需先检查状态而非重置属性。所有备份只存本地。

先运行只读探针，可选显式加载只读内核入口检查模块：

```powershell
uv run python tools/flash/probe_zv1_lut.py --pmca-root tools/Sony-PMCA-RE --research-root . --gate-module build_out/zv1-lut/zv1_lut_probe.ko --output private/lut-probe-01
```

原指令、LIRO 和内核不匹配就停止。`/tmp_network` 必须是 tmpfs，不能替换为 `/tmp`。接着验证真实 BusyBox 对精确入口库的加载，并保存工作/设置/WBI 双备份：

```powershell
uv run python tools/flash/install_zv1_lut_upstream.py --root . --research-root . --pmca-root tools/Sony-PMCA-RE --review build_out/zv1-lut-upstream/install-review.json --live-snapshots build_out/wifi/preflight-second --output private/lut-preflight-01 --preflight-only
```

要求 `preflight_passed`、`native_preload_check_passed=true`、`terminal_disabled=true`。`--preflight-only` 会上传和运行 RAM 入口测试，但不安装启动项。传入完整双快照的差异说明会重新校验文件大小和哈希；其他分区双备份在本阶段生成。

## 3. 持久安装

机主授权范围：`/setting/zvc` 六文件、保留已有条目的 `/etc/ld.so.preload`；如有效 WBI 存在，还包括官方工具失效 WBI 前 512 字节并完整回读。使用之前成功的预检备份，不再重复获取大快照：

```powershell
uv run python tools/flash/install_zv1_lut_upstream.py --root . --research-root . --pmca-root tools/Sony-PMCA-RE --review build_out/zv1-lut-upstream/install-review.json --backup-evidence private/lut-preflight-01 --output private/lut-install-01
```

要求 `installed_waiting_for_activation`、`persistent_install_completed=true`、全局 BusyBox 启动检查成功、WBI 原已失效或前 512 字节变化完整核对、终端关闭成功。每次输出目录必须全新。超时/掉线后保留现场与报告，先读回现状，不自动重发安装。

## 4. 冷启动验收

恢复 USB 驱动，关闭 USB 服务，机主断开 USB、关机、等待存取灯熄灭、取电池约 30 秒，再装回开机。确认原厂第七个“自定义”标签可见；默认关闭时颜色正常。依次选择一种风格、保存、退出、再次进入、关闭，确认设置及画面符合预期；固定曝光和白平衡拍 JPEG 并检查解码。不要把 QEMU 截图当真机确认。

把机主的确认原文、实际测试范围和包 SHA 写到 `private/activation.json`。未收到确认时状态保持等待验收。视频及长期稳定性另测，SD 导入入口尚未适配，不宣称支持。

## 5. 换配方与停用

目录收录所有已适配风格，运行时最多 18 款。首次安装前可任意选择并重建。已安装机身不能直接覆盖数据文件：保留 `tools/flash/update_zv1_lut_bundle.py` 用于带 `bundle-update-review.json`、颜色验收、ARM 数组验证和已安装五执行文件哈希的受控升级，契约见该脚本 `validate_selection_review` / `validate_colour_acceptance`。本次移植未把这一高级审核链包装成一键更新；不要假装重新安装会替换已存在的包。

日常关闭用相机菜单“关闭”；停止下次启动加载用 [恢复指南](recovery.md)。
