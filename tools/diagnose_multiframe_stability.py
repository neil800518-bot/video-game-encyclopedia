#!/usr/bin/env python3
"""PR #76 Phase 4 read-only diagnostic: which visual regions survive reel/bonus changes?

Runs the EXACT stable app's feature/similarity/ranking functions for comparison,
plus a pure diagnostic where each SAME-position visual band is scored against
every indexed game's corresponding band. No production candidate is installed.

Example (run from local Git clone with numpy and Pillow installed):
  .venv/bin/python /tmp/diagnose_multiframe_stability.py \
    --root "$PWD" \
    --pp-dir "$HOME/Downloads/Neil/PR76_PP0003_.../PP多畫面測試樣本" \
    --pg-dir "$HOME/Downloads/Neil/PG多畫面測試樣本" \
    --out "$HOME/Downloads/Neil/PR76_Phase4診斷結果"
"""
import argparse
import ast
import csv
import hashlib
import json
from pathlib import Path
import numpy as np
from PIL import Image, ImageOps

# All bands are relative to the visible image height. On games with different
# UI layouts these fractions may not align: this is a diagnosis, NOT a final model.
BANDS = [
    ("顶部0-20", 0.00, 0.20),
    ("上部20-40", 0.20, 0.40),
    ("转轴中段40-60", 0.40, 0.60),
    ("下部60-80", 0.60, 0.80),
    ("底部80-100", 0.80, 1.00),
]
PP_HASHES = {
    "PP-0003-bonus.png": "f947383d2530aab3c6dbf3be0d560a3ed8a1023f97985c16a58b8aa9fd437ce6",
    "PP-0003-normal.png": "c51cde7cbd207bfa0470fd32b3fcf7140642ad852f34fef8aef5d011fef31858",
}
NEEDED = {
    "prepare_image", "image_features", "similarity",
    "oriented_game_image", "remove_thumbnail_padding",
    "query_regions", "rank_image_matches",
}

def load_stable_functions(repo):
    source = (repo / "app.py").read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(repo / "app.py"))
    nodes = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in NEEDED:
            node.decorator_list = []
            nodes.append(node)
        elif isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == "DB_IMAGE_ROTATIONS"
            for t in node.targets
        ):
            nodes.append(node)
    ns = {"np": np, "Image": Image, "ImageOps": ImageOps}
    module = ast.fix_missing_locations(ast.Module(body=nodes, type_ignores=[]))
    exec(compile(module, str(repo / "app.py"), "exec"), ns)
    missing = sorted(NEEDED.difference(ns))
    if missing:
        raise RuntimeError("Cannot read stable functions: " + ", ".join(missing))
    return ns

def crops(image):
    h = image.height
    w = image.width
    for label, top, bottom in BANDS:
        y1, y2 = round(h * top), round(h * bottom)
        if y2 - y1 < 2:
            raise ValueError("Image too short for region: " + str(image.size))
        yield label, image.crop((0, y1, w, y2))

def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def cases_in(pp_dir, pg_dir):
    cases = []
    if pp_dir:
        for fname, state in (
            ("PP-0003-bonus.png", "奖励状态"),
            ("PP-0003-normal.png", "一般状态"),
        ):
            cases.append({"id": "PP-0003", "name": "极速糖果 1000",
                          "state": state, "path": pp_dir / fname,
                          "watch": "PP-0013"})
    if pg_dir:
        for fname, state in (
            ("PG-0082-A.png", "矿工特殊符号"),
            ("PG-0082-B.png", "无矿工特殊符号"),
        ):
            cases.append({"id": "PG-0082", "name": "宝石矿工",
                          "state": state, "path": pg_dir / fname,
                          "watch": None})
    return cases

def save_csv(path, header, rows):
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)

def run(root, pp_dir, pg_dir, out):
    if not pp_dir and not pg_dir:
        raise ValueError("At least one sample folder is required")
    ns = load_stable_functions(root)
    games = json.loads((root / "data/games.json").read_text(encoding="utf-8"))
    cases = cases_in(pp_dir, pg_dir)
    by_id, index, region_refs = {}, [], {}
    for game in games:
        name = game.get("image")
        if not name:
            continue
        path = root / "data/images" / name
        if not path.is_file():
            raise RuntimeError("Missing indexed image: " + str(path))
        with Image.open(path) as im:
            ref = ns["prepare_image"](ns["oriented_game_image"](im, game))
        gid = game["id"]
        if gid in by_id:
            raise RuntimeError("Duplicate game ID: " + gid)
        by_id[gid] = game
        index.append((game, ns["image_features"](ref)))
        region_refs[gid] = {
            label: ns["image_features"](part) for label, part in crops(ref)
        }
    print("全站游戏:", len(games), "图片索引:", len(index))
    if len(games) != 1650 or len(index) != 1118:
        raise RuntimeError("Unexpected data count; stop before diagnostics")
    for case in cases:
        path = case["path"]
        if not path.is_file():
            raise FileNotFoundError("Missing sample: " + str(path))
        checksum = sha256(path)
        expected = PP_HASHES.get(path.name)
        if expected and checksum.lower() != expected.lower():
            raise RuntimeError("Checksum mismatch: " + path.name
                               + "\nExpected " + expected + "\nActual   " + checksum)
        case["sha256"] = checksum
        with Image.open(path) as src:
            case["image"] = ns["prepare_image"](src)
        case["features"] = {
            label: ns["image_features"](part)
            for label, part in crops(case["image"])
        }
    out.mkdir(parents=True, exist_ok=True)
    print("实际查询样本:", len(cases))

    all_rows, summary = [], []
    for case in cases:
        target = case["id"]
        watch = case["watch"]
        print("\n===", case["path"].name, "目标", target, "===")
        print("图像尺寸:", case["image"].size, "SHA256:", case["sha256"])
        # Baseline is the original stable algorithm over all 1118 images.
        baseline = ns["rank_image_matches"](
            case["image"], index, limit=len(index)
        )
        brank = next(i for i, (_, g, _) in enumerate(baseline, 1)
                     if g["id"] == target)
        baseline_score = baseline[brank - 1][0] * 100
        print("正式稳定版:", "目标排名", brank, "分数", f"{baseline_score:.2f}")
        if watch:
            wrank = next(i for i, (_, g, _) in enumerate(baseline, 1)
                         if g["id"] == watch)
            print("同系列", watch, "排名", wrank)
        for label, _, _ in BANDS:
            scores = [
                (ns["similarity"](case["features"][label], region_refs[g["id"]][label]),
                 g)
                for g, _ in index
            ]
            scores.sort(key=lambda x: x[0], reverse=True)
            ranks = {g["id"]: i for i, (_, g) in enumerate(scores, 1)}
            target_score = next(score for score, g in scores if g["id"] == target)
            other_score, other_game = next(
                (score, g) for score, g in scores if g["id"] != target
            )
            margin = (target_score - other_score) * 100
            top5 = " / ".join(g["id"] for _, g in scores[:5])
            print(f"{label:>14} | 目标第{ranks[target]:4d}名 "
                  f"| 分数{target_score*100:6.2f} | 差距{margin:+7.2f} "
                  f"| Top5 {top5}")
            summary.append([
                case["path"].name, target, case["state"], label, brank,
                round(baseline_score, 3), ranks[target],
                round(target_score * 100, 3), round(margin, 3),
                scores[0][1]["id"], round(scores[0][0] * 100, 3),
                ranks.get(watch, "") if watch else "",
                case["sha256"],
            ])
            for i, (score, game) in enumerate(scores, 1):
                all_rows.append([
                    case["path"].name, label, i, game["id"],
                    game.get("provider", ""), game.get("name", ""),
                    round(score * 100, 4),
                ])

    similarities = []
    for target in sorted({case["id"] for case in cases}):
        pair = [case for case in cases if case["id"] == target]
        if len(pair) != 2:
            continue
        for label, _, _ in BANDS:
            cross = ns["similarity"](
                pair[0]["features"][label], pair[1]["features"][label]
            )
            similarities.append([
                target, pair[0]["path"].name, pair[1]["path"].name,
                label, round(cross * 100, 3)
            ])
    save_csv(out / "01_区域诊断汇总.csv", [
        "查询图片", "真实ID", "画面状态", "相对位置", "稳定版排名",
        "稳定版得分", "该区域真实ID排名", "该区域真实ID得分",
        "该区域领先最强错误候选的分差", "该区域第1名ID",
        "该区域第1名分数", "同系列参考ID排名", "查询图片SHA256"
    ], summary)
    save_csv(out / "02_全厂商区域排名.csv",
             ["查询图片", "区域", "区域排名", "游戏ID", "廠商", "游戏名称", "相似分数"],
             all_rows)
    save_csv(out / "03_同款跨画面区域相似度.csv",
             ["真实游戏ID", "样本1", "样本2", "区域",
              "两张查询图片在该区域的相似分数"], similarities)
    print("\n已输出:", out)
    print("注意：单一区域分数只是诊断，不是合并后的新排序算法。")
    print("重要：区域高分不代表该区域可以区分同系列的不同游戏。")
    print("未修改游戏资料、图片、app.py 或 main。")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--pp-dir", default=None)
    ap.add_argument("--pg-dir", default=None)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    run(
        Path(args.root).expanduser().resolve(),
        Path(args.pp_dir).expanduser().resolve() if args.pp_dir else None,
        Path(args.pg_dir).expanduser().resolve() if args.pg_dir else None,
        Path(args.out).expanduser().resolve(),
    )
