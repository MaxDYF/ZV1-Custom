# 已适配 LUT 目录

收录 **42 份去重后的原生配方**，另有 4 个名称/旧版本别名。每款只留一份选定数据；`catalog.json` 保存选择理由、SHA-256、状态与默认顺序。相机一次最多 18 个槽位，不能把整个目录同时刷入。

默认 18 款保持最后成功安装包顺序：FL2、FL3、SH、ClassicChrome、ClassicNeg、NostalgicNeg、Astia、Velvia、ProNegHi、ProNegStd、Provia、GR_Positive、GR_Negative、HNCS、Sigma PowderBlue、Sigma WarmGold、Sigma ForestGreen、Sigma Teal&Orange。

选择依据：最终安装且通过对应离线评估的五款优先；原 18 款使用高光审计结果，出现回归的恢复原始配方；Sigma Rich 保留中性 RAW 重拟合的通过版本。旧 BF PowderBlue/WarmGold/TealOrange 作为别名指向后续 FP2 版本，二者参考目标不同，这表示项目实际采用的替代版本，**不是跨不同数据集比较 ΔE 后得到的严格全局最优**。HNCS Classic Chrome 与 Nostalgic Neg 参数相同，只保存一份。

旧 HNCS 的其余品牌/富士风格仅有一份历史适配，审计将其列为 `limited_not_default`：原目标含局部空间操作，固定 LUT 不能完整复现。遵照保留所有已适配 LUT 的要求收录，但不放入默认安装包；不能把它们写成质量通过。`selection-evidence.json` 保留精简指标和审计理由。不同样本/模型的指标不直接排名。

```powershell
# 默认最终 18 款
uv run python tools/build/pack_catalog.py
# 自选（最多 18 款）
uv run python tools/build/pack_catalog.py --ids fuji-cc hncs-hasselblad sigma-fp2-forest-green
# 阅读局限后才显式选择历史配方
uv run python tools/build/pack_catalog.py --ids hncs-leica --include-limited
```

输出 `private/looks.bin`，接 [LUT 安装](../docs/install-lut.md) 构建、测试。`.zvelook` 是可编辑最终参数，不是商业参考照片/DCP/LUT 源素材。品牌名称用于描述风格来源，不代表官方算法或授权。配方按机主要求整理；其来源边界见 [第三方说明](../THIRD_PARTY_NOTICES.md)。
