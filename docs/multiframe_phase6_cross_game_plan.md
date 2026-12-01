# PR #76 Phase 6 — 跨遊戲、多畫面辨識基準擴充（2026-12-01）

## 目的和安全邊界
本階段只建立 **可複查、可重跑的測試基準**，不更改正式圖片辨識演算法、圖片或遊戲資料。GitHub `main` 維持 PR #77 Stable（1475 款遊戲、943 張有圖候選）。PR #76 維持 Draft，**不得合併**。排除已移除的 DB、PA。

## 樣本設計
`tests/multiframe_phase6_manifest.csv` 預先列出 **12 張預定截圖**（並非 12 張都已取得）：
- **開發集**：PP-0003 A/B（已取得）、PG-0082 A/B（已取得）、CG-0001 A/B（待取得）— 共 **6 張**。
- **保留驗證集**：PP-0056 A/B、CG-0020 A/B、PG-0162 A/B — 共 **6 張，全部待取得**。
- 開發集與保留集的 **遊戲 ID 完全不重疊**，避免用同一遊戲的其他狀態偷看測試集。
- 每筆有 `sample_id`、真實 `game_id`、廠商、畫面狀態、唯一檔名、可選 SHA-256；PP-0003 兩張原始圖 SHA 已固定。未提供的圖不能用資料庫縮圖冒充實際不同狀態。
- 有更多實際原圖後可以擴充 manifest，但要保持不同遊戲 ID 的開發/保留集分離。

## 離線評估工具
`tools/evaluate_multiframe_phase6.py`：
1. 從 **`main` 同一份 `app.py`** 提取正式相似度與排名函式，以 **943 張**有效圖片執行全廠商搜尋；不引入新模型或特例。
2. 預設 `--split development`，不偷跑保留集。確定停止調整模型後，才明確使用 `--split holdout`。
3. 自動核對 1475/943 基準、目標真實遊戲 ID 與廠商、圖片檔案、雜湊、重複查詢圖片、是否與資料庫原圖位元組完全相同；沒有的樣本列入缺檔清單，不會當成 0 分。
4. 輸出 `01_样本验收排名.csv`、`02_Top10完整详情.csv`、`03_尚缺测试图片.csv`、`04_厂商摘要.csv`。
5. 用真實 ID 排名、Top 1/3/5、相似度分數與錯誤候選來建立基線；**此工具沒有提議或取代候選排序演算法**。

## 使用者 Mac 最簡單的執行方式
先建立一個專用資料夾，將既有四張原圖收在同一處：
```bash
BASE="$HOME/Downloads/Neil"
SAMPLES="$BASE/PR76_Phase6_樣本"
mkdir -p "$SAMPLES"
for NAME in PP-0003-bonus.png PP-0003-normal.png PG-0082-A.png PG-0082-B.png; do
  SRC=$(find "$BASE" -type f -name "$NAME" ! -path "$SAMPLES/*" -print -quit)
  if [ -n "$SRC" ]; then
    cp -n "$SRC" "$SAMPLES/$NAME"
    echo "已收集 $NAME"
  else
    echo "找不到 $NAME，請將原始圖放入 $SAMPLES"
  fi
done
```

下載 **PR #76 Draft** 的清單及測試工具，不用切換正式網站：
```bash
BASE="$HOME/Downloads/Neil"
RAW="https://raw.githubusercontent.com/neil800518-bot/video-game-encyclopedia/test-multiframe-recognition-baseline-20261129"
curl -fL "$RAW/tests/multiframe_phase6_manifest.csv" -o "$BASE/PR76_Phase6_manifest.csv"
curl -fL "$RAW/tools/evaluate_multiframe_phase6.py" -o /tmp/evaluate_multiframe_phase6.py
"$BASE/PG_182图片测试仓库/.venv/bin/python" /tmp/evaluate_multiframe_phase6.py \
 --root "$BASE/PR76_新基準工作樹" \
 --manifest "$BASE/PR76_Phase6_manifest.csv" \
 --samples-dir "$BASE/PR76_Phase6_樣本" \
 --out "$BASE/PR76_Phase6_開發集結果"
```
預期現有開發集：**4 張可執行、2 張 CG-0001 暫時缺檔**。這是預期缺少新素材，不代表工具失敗。獨立保留集 6 張此時不會計分。

## 下一步實際圖片擴充
請先提供 **CG-0001 的兩張真正遊戲畫面**：一張普通轉軸、一張不同轉軸/獎勵場景，分別儲存 `CG-0001-A.png`、`CG-0001-B.png` 放到 `PR76_Phase6_樣本`。
之後開發集再測 PP／PG 已有四張，保留集則待算法候選凍結後才評分。

## 判讀準則
- 目前已知 PP-0003 bonus 在正式原版 943 張候選中仍是 **第 7 名**，不達 Top5，應如實記錄為失敗案例。
- 最終改善方案必須同時改善失敗案例，又不能讓一般畫面（例如 PP-0003 normal）退步，且需在**之前沒有參與調參的保留集**比較 Top1/3/5。
- 任何未經新測試的數字都是「預期」，不能宣稱通過。
