# PR #76 Phase 4 — 固定视觉特征与动态区域分离诊断

## 目标和限制
针对 PP-0003 免费旋转/奖金与普通转轴状态、PG-0082 两种转轴画面，判断哪些画面区域对**正确固定游戏 ID 的全厂商排名**有价值。不得以游戏名称、厂商或特定 ID 加分。此阶段只诊断，**不更改正式 `app.py`**。

## 诊断方式
`tools/diagnose_multiframe_stability.py` 从本地稳定版 `app.py` 提取原来的特征提取与相似度函数，在全部 1,118 张图库图片上，**同位置**独立比较五段画面：0–20%、20–40%、40–60%、60–80%、80–100%。它不重新混合成候选版，也没有为某个游戏加权。输出：
- `01_区域诊断汇总.csv`：每张查询图各区域的真实 ID 排名、分数、领先最强错误候选的分差、Top1，以及稳定版原排名。
- `02_全厂商区域排名.csv`：每张查询图、每个区域下 1,118 张图库的完整排名。
- `03_同款跨画面区域相似度.csv`：同一游戏两张查询截图各区域的直接相似分数。

## 本机操作
用户已保存双画面 PNG；从仓库 Draft 分支下载工具到 `/tmp`，在当前本地稳定仓库执行。自动寻找解压后可能具有 URL 百分号编码目录名的 PP 样本文件夹，避免硬编码。

```bash
BASE="$HOME/Downloads/Neil"
REPO="$BASE/PG_182图片测试仓库"
PP_IMAGE=$(find "$BASE" -type f -name "PP-0003-bonus.png" -print -quit)
PP_DIR=$(dirname "$PP_IMAGE")
PG_DIR="$BASE/PG多畫面測試樣本"

test -f "$PP_DIR/PP-0003-normal.png" || { echo "缺 PP-0003-normal.png"; exit 1; }
test -f "$PG_DIR/PG-0082-A.png" || { echo "缺 PG-0082-A.png"; exit 1; }
test -f "$PG_DIR/PG-0082-B.png" || { echo "缺 PG-0082-B.png"; exit 1; }

curl -fL "https://raw.githubusercontent.com/neil800518-bot/video-game-encyclopedia/test-multiframe-recognition-baseline-20261129/tools/diagnose_multiframe_stability.py" -o /tmp/diagnose_multiframe_stability.py

"$REPO/.venv/bin/python" /tmp/diagnose_multiframe_stability.py --root "$REPO" --pp-dir "$PP_DIR" --pg-dir "$PG_DIR" --out "$BASE/PR76_Phase4診斷結果"
```

## 如何读结果
- **区域名次越前**，说明该区域对真正游戏的检索更有用。
- **目标与最强错误候选分差**大于零，代表该区域排名 Top1 是正确游戏；小于零表示该区域可能受到噪声/相似游戏影响。
- 同一游戏两张图的区域相似度只能衡量**跨状态稳定性**，**不能单独保证该区域对不同游戏具有辨别力**。
- 由于每家游戏不同布局，五个相对高度不是固定的语义位置；需要根据这些诊断结果决定是否开展更精确的主题/标志/控件定位研究。
- 在使用未见过的 PP、CG、PG、DB、PA 截图做保留测试之前，不能宣布新算法更好。

## 保护约束
PR #76 为 Draft，不能合并 main；稳定版基准为 PR #75 commit `cf104ff16e9615b380e96a482d0edf59d84c3b9e`。后续新增厂商时继续只增数据库与索引；除非通用算法通过独立跨厂商验证，否则不引入厂商专项权重。
