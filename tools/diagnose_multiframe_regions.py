#!/usr/bin/env python3
"""Offline PR #76 Phase 2 diagnostic; DOES NOT modify app.py, data, or images.

Example:
  .venv/bin/python tools/diagnose_multiframe_regions.py \
    --samples "$HOME/Downloads/Neil/PG多畫面測試樣本" \
    --out "$HOME/Downloads/Neil/PG多畫面Phase2結果"
"""
import argparse
import ast
import csv
import json
from pathlib import Path
import numpy as np
from PIL import Image, ImageOps

def app_functions(root):
    """Extract exact stable app functions without running Streamlit UI."""
    tree = ast.parse((root / "app.py").read_text(encoding="utf-8"))
    required = {"prepare_image", "oriented_game_image", "image_features",
                "similarity", "remove_thumbnail_padding", "query_regions",
                "rank_image_matches"}
    nodes = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in required:
            node.decorator_list = []
            nodes.append(node)
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == "DB_IMAGE_ROTATIONS" for t in node.targets
        ):
            nodes.append(node)
    namespace = {"np": np, "Image": Image, "ImageOps": ImageOps}
    exec(compile(ast.fix_missing_locations(ast.Module(body=nodes, type_ignores=[])),
                 str(root / "app.py"), "exec"), namespace)
    missing = required - namespace.keys()
    if missing:
        raise RuntimeError("Missing stable app functions: " + ", ".join(sorted(missing)))
    return namespace

def bands(image):
    """Fixed relative screen positions. This is a research hypothesis, not a proven model."""
    img = image.convert("RGB")
    w, h = img.size
    # Keep margins away from slot-symbol matrix when possible, but not entirely:
    # Different games have different layouts. Poor results invalidate this hypothesis.
    return (
        img.crop((0, 0, w, max(2, round(h * 0.24)))),
        img.crop((0, min(h-2, round(h * 0.74)), w, h)),
    )

def load_reference(root, ns, games):
    index, fixed = [], {}
    for game in games:
        name = game.get("image")
        if not name:
            continue
        path = root / "data/images" / name
        if not path.is_file():
            raise RuntimeError("Missing indexed image: " + str(path))
        with Image.open(path) as src:
            image = ns["oriented_game_image"](src, game)
            index.append((game, ns["image_features"](image)))
            fixed[game["id"]] = tuple(ns["image_features"](p) for p in bands(image))
    return index, fixed

def run(root, samples, output):
    ns = app_functions(root)
    games = json.loads((root / "data/games.json").read_text(encoding="utf-8"))
    index, fixed = load_reference(root, ns, games)
    print("游戏记录:", len(games), "图片索引:", len(index))
    if len(games) != 1650 or len(index) != 1118:
        raise RuntimeError("Unexpected index total; recheck baseline before evaluating")
    output.mkdir(parents=True, exist_ok=True)
    records = []
    for name in ("PG-0082-A.png", "PG-0082-B.png"):
        with Image.open(samples / name) as src:
            query = src.copy()
        baseline = ns["rank_image_matches"](query, index, limit=len(index))
        baseline_scores = {game["id"]: score for score, game, _ in baseline}
        qfeatures = tuple(ns["image_features"](p) for p in bands(ns["prepare_image"](query)))
        scored = []
        for game, _ in index:
            g_id = game["id"]
            region_scores = [
                ns["similarity"](q, ref) for q, ref in zip(qfeatures, fixed[g_id])
            ]
            # Candidate ONLY: 60% exact existing full/multicrop rank + 40% fixed regions.
            # Do not use the game name or provider; scores independent of exact ID.
            static_score = 0.3 * region_scores[0] + 0.7 * region_scores[1]
            candidate = 0.6 * baseline_scores[g_id] + 0.4 * static_score
            scored.append((game, baseline_scores[g_id], static_score, candidate))
        old_sorted = sorted(scored, key=lambda r: r[1], reverse=True)
        new_sorted = sorted(scored, key=lambda r: r[3], reverse=True)
        old_ranks = {r[0]["id"]: n for n, r in enumerate(old_sorted, 1)}
        new_ranks = {r[0]["id"]: n for n, r in enumerate(new_sorted, 1)}
        report = output / (Path(name).stem + "_phase2_全厂商比较.csv")
        with report.open("w", encoding="utf-8-sig", newline="") as fp:
            writer = csv.writer(fp)
            writer.writerow(["游戏ID", "厂商", "游戏名称", "原版排名", "原版分数",
                             "固定区域分数", "候选排名", "候选分数"])
            for game, old, static, new in new_sorted:
                game_id = game["id"]
                writer.writerow([game_id, game["provider"], game["name"],
                                 old_ranks[game_id], round(old * 100, 2),
                                 round(static * 100, 2), new_ranks[game_id],
                                 round(new * 100, 2)])
        print("\n", name, "| PG-0082 原版排名", old_ranks["PG-0082"],
              "| 候选排名", new_ranks["PG-0082"])
        print("候选前5:")
        for game, old, static, new in new_sorted[:5]:
            print(" ", game["id"], game["name"], round(new * 100, 2))
        print("CSV:", report)
        records.append((name, old_ranks["PG-0082"], new_ranks["PG-0082"]))
    print("\n重要：候选模型只用两张PG样本，不足以证明通用改善。")
    print("没有修改 app.py、游戏资料、图片或 main。")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".", help="local repository root")
    parser.add_argument("--samples", required=True, help="folder containing PG-0082-A.png and B.png")
    parser.add_argument("--out", required=True, help="output folder")
    args = parser.parse_args()
    run(Path(args.root).resolve(), Path(args.samples).expanduser(), Path(args.out).expanduser())
