[English](README.md) | **简体中文**

# 内置滤镜包

`catalog.json` 固定三包顺序、源文件及完整二进制 SHA-256。原项目 18 款和富士 12 款无损解码自 dino2048/ZV-E10-Custom-LUT 的 MIT 固定提交 `660c5dcb35c15c13299cb2c5d87329a7c3354427`；许可见 [custom-lut-MIT.txt](../../licenses/custom-lut-MIT.txt)。适马 4 款引用原有配方文件，不复制或更改参数。

这些是社区配方，“原项目”不表示 Sony 出厂滤镜或品牌官方色彩算法。重建一致仅证明格式与来源，不证明在 ZV-1 的色彩精度。相同 ID 可在历史适配目录中有不同版本；打包内置包时必须使用这里固定的文件清单。

运行 `uv run python tools/build/pack_builtin.py` 验证并生成忽略目录下的二进制包。热切换实现和验收边界见 [菜单开发记录](../../docs/zh-CN/menu-development.md)。
