# PR #76 Phase 3 — PP-0003 Sugar Rush 1000 双画面对照（离线方案）

## 两张已核实原始 PNG
两张截图来自用户在项目对话中上传的原始 PNG，**不需要另行截图或转存为新的图像**。测试包提供这些 PNG 的逐字节副本，存放用户本地，而不提交到公开 GitHub 仓库。

| 用途 | 文件名 | 像素 | SHA-256 | 旧版网站观测 |
|---|---|---|---|---|
| 免费旋转/高额奖金 | `PP-0003-bonus.png` | 375 × 667 | `f947383d2530aab3c6dbf3be0d560a3ed8a1023f97985c16a58b8aa9fd437ce6` | PP-0003 未进入前5 |
| 一般转轴 | `PP-0003-normal.png` | 375 × 667 | `c51cde7cbd207bfa0470fd32b3fcf7140642ad852f34fef8aef5d011fef31858` | PP-0003 第1名 92.5；PP-0013 第2名 82.5 |

两张图标题皆为 **Sugar Rush 1000**，正确目标 ID 为 `PP-0003`。不要混同于 `PP-0013`（Sugar Rush）。

## 研究目标
在**相同的1,118个跨厂商候选图片**上运行：
1. PR #75 Stable 现有 `rank_image_matches`，输出旧版完整排名；
2. 研究用上/下固定区域综合分数（原版60% + 固定区域40%，固定区域内部上方30%/下方70%），输出候选完整排名；
3. 逐一检查 PP-0003、PP-0013 的名次及 Top5，避免提升 PP-0003 时使 PP-0013 误判；
4. 验证不同画面状态是否具有泛化性，而非只对固定样本有效。

### 本机执行
用户从本次 ChatGPT 对话取得 `PR76_PP0003_雙畫面診斷包.zip`，解压到 `$HOME/Downloads/Neil` 后：

```bash
cd "$HOME/Downloads/Neil/PG_182图片测试仓库"
.venv/bin/python "$HOME/Downloads/Neil/compare_multiframe_cases.py" \
  --root "$PWD" \
  --samples "$HOME/Downloads/Neil/PP多畫面測試樣本" \
  --target-id PP-0003 --watch-id PP-0013 \
  --file PP-0003-bonus.png --file PP-0003-normal.png \
  --out "$HOME/Downloads/Neil/PP多畫面Phase2結果"
```

诊断脚本只读 GitHub 稳定仓库中的 `app.py`、`data/games.json` 和本机 1,118 张图片，仅在指定输出文件夹写入新旧排名 CSV。测试包内的 `manifest.json` 自动验证原图 SHA-256。不会修改 `main`、正式算法、游戏图或资料。

## 决策边界
此阶段即使对 PP-0003 免费旋转截图的目标排名提升，也**不能直接合并候选算法**：必须再用 PG、CG、DB、PA 及多款 PP 实际截图做保留集评估，并记录 Top1、Top3、Top5、错配情况以及运行性能。PR #76 保持 Draft。
