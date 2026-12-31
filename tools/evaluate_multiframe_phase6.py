#!/usr/bin/env python3
"""Phase 6: read-only, full-library image-search evaluation for labeled screenshots.

Default evaluates ONLY development cases. Holdout evaluation requires
--split holdout, and must not be used while adjusting algorithm parameters.
This script invokes the unchanged app.py production ranker.
"""
import argparse
import ast
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

NEEDED = {
    "prepare_image", "image_features", "similarity", "oriented_game_image",
    "remove_thumbnail_padding", "query_regions", "rank_image_matches",
}
FIELDS = (
    "sample_id", "split", "game_id", "provider", "state",
    "file_name", "expected_sha256", "notes",
)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_stable_functions(root):
    source = (root / "app.py").read_text(encoding="utf-8")
    parsed = ast.parse(source)
    nodes = []
    for node in parsed.body:
        if isinstance(node, ast.FunctionDef) and node.name in NEEDED:
            node.decorator_list = []
            nodes.append(node)
        elif isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "DB_IMAGE_ROTATIONS"
            for target in node.targets
        ):
            nodes.append(node)
    missing = NEEDED - {n.name for n in nodes if isinstance(n, ast.FunctionDef)}
    if missing:
        raise RuntimeError("Missing functions in app.py: " + ", ".join(sorted(missing)))
    mod = ast.fix_missing_locations(ast.Module(body=nodes, type_ignores=[]))
    ns = {"np": np, "Image": Image, "ImageOps": ImageOps}
    exec(compile(mod, str(root / "app.py"), "exec"), ns)
    return ns


def csv_write(path, fields, data):
    with path.open("w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        writer.writerows(data)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", required=True, help="local PR #77 Stable game repository")
    ap.add_argument("--manifest", required=True, help="Phase 6 tests CSV")
    ap.add_argument("--samples-dir", required=True, help="directory containing PNG query samples")
    ap.add_argument("--out", required=True)
    ap.add_argument("--split", choices=("development", "holdout"), default="development")
    args = ap.parse_args()

    root = Path(args.root).expanduser().resolve()
    manifest = Path(args.manifest).expanduser().resolve()
    sample_dir = Path(args.samples_dir).expanduser().resolve()
    out = Path(args.out).expanduser().resolve()
    if not sample_dir.is_dir():
        raise ValueError("Sample directory missing: " + str(sample_dir))
    if not manifest.is_file():
        raise ValueError("Manifest missing: " + str(manifest))
    with manifest.open(newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        if not reader.fieldnames or not set(FIELDS).issubset(reader.fieldnames):
            raise ValueError("Manifest headers mismatch")
        rows = list(reader)
    if len(rows) != len(set(r["sample_id"] for r in rows)):
        raise ValueError("Repeated sample_id in manifest")
    if len(rows) != len(set(r["file_name"] for r in rows)):
        raise ValueError("Repeated file_name in manifest")
    if any(r["split"] not in ("development", "holdout") for r in rows):
        raise ValueError("Unexpected split")
    dev_ids = {r["game_id"] for r in rows if r["split"] == "development"}
    holdout_ids = {r["game_id"] for r in rows if r["split"] == "holdout"}
    if dev_ids & holdout_ids:
        raise ValueError("Data leakage: game IDs exist in both development and holdout")

    games = json.loads((root / "data/games.json").read_text(encoding="utf-8"))
    if len(games) != 1475:
        raise RuntimeError("Game count differs from PR #77 Stable (1475)")
    by_id = {g["id"]: g for g in games}
    if len(by_id) != len(games):
        raise RuntimeError("Duplicate game IDs in repository")
    for row in rows:
        game = by_id.get(row["game_id"])
        if game is None:
            raise ValueError("Unknown game ID: " + row["game_id"])
        if game.get("provider") != row["provider"]:
            raise ValueError("Wrong provider for " + row["game_id"])
        if not game.get("image"):
            raise ValueError("No reference image for " + row["game_id"])

    chosen = [r for r in rows if r["split"] == args.split]
    if not chosen:
        raise RuntimeError("No cases in selected split")
    # Verify all currently available selected-split query screenshots before ranking.
    missing, present, seen_hashes = [], [], {}
    for row in chosen:
        path = sample_dir / row["file_name"]
        if not path.is_file():
            missing.append({**row, "reason": "file missing"})
            continue
        actual_hash = sha(path)
        required_hash = row["expected_sha256"].strip().lower()
        if required_hash and required_hash != actual_hash:
            raise ValueError("Query image SHA-256 mismatch: " + row["file_name"])
        if actual_hash in seen_hashes:
            raise ValueError(
                "Duplicate query image bytes: " + row["file_name"] + " / "
                + seen_hashes[actual_hash]
            )
        seen_hashes[actual_hash] = row["file_name"]
        try:
            with Image.open(path) as im:
                im.verify()
        except Exception as exc:
            raise ValueError("Invalid image " + str(path)) from exc
        present.append((row, path, actual_hash))
    if not present:
        raise RuntimeError("No selected-split screenshots present; nothing was ranked")

    ns = load_stable_functions(root)
    img_index = []
    gallery_hashes = {}
    for game in games:
        fname = game.get("image")
        if not fname:
            continue
        path = root / "data/images" / fname
        if not path.is_file():
            raise RuntimeError("Referenced gallery image missing: " + str(path))
        with Image.open(path) as im:
            image = ns["prepare_image"](ns["oriented_game_image"](im, game))
        img_index.append((game, ns["image_features"](image)))
        # SHA used only to flag identical data leakage (not for ranking).
        gallery_hashes[sha(path)] = game["id"]
    if len(img_index) != 943:
        raise RuntimeError("Gallery index differs from PR #77 Stable (943)")

    out.mkdir(parents=True, exist_ok=True)
    summary, top10 = [], []
    for row, path, checksum in present:
        with Image.open(path) as im:
            query = ns["prepare_image"](im)
        scored = ns["rank_image_matches"](query, img_index, limit=len(img_index))
        if len(scored) != len(img_index):
            raise RuntimeError("Ranker did not return all candidates")
        target = row["game_id"]
        target_rank = next(
            (i for i, (_, game, _) in enumerate(scored, 1) if game["id"] == target), None
        )
        if target_rank is None:
            raise RuntimeError("Expected target absent: " + target)
        target_score = scored[target_rank - 1][0] * 100
        top_score, first, region = scored[0]
        other = next(score for score, g, _ in scored if g["id"] != target)
        leakage = gallery_hashes.get(checksum, "")
        result = {
            "sample_id": row["sample_id"], "split": row["split"],
            "game_id": target, "provider": row["provider"], "state": row["state"],
            "file_name": row["file_name"], "sha256": checksum,
            "target_rank": target_rank, "target_score": round(target_score, 3),
            "top1_id": first["id"], "top1_score": round(top_score * 100, 3),
            "target_vs_best_other_margin": round(target_score - other * 100, 3),
            "top1_region": region, "hit_top1": int(target_rank == 1),
            "hit_top3": int(target_rank <= 3), "hit_top5": int(target_rank <= 5),
            "identical_to_gallery_game_id": leakage,
        }
        summary.append(result)
        print(f'{row["file_name"]}: {target} rank {target_rank}/943, '
              f'{target_score:.2f}, top1 {first["id"]}; '
              f'identical-gallery={leakage or "no"}')
        for i, (score, g, best_region) in enumerate(scored[:10], 1):
            top10.append({
                "sample_id": row["sample_id"], "rank": i,
                "game_id": g["id"], "provider": g["provider"],
                "game_name": g["name"], "score": round(score * 100, 3),
                "region": best_region,
            })

    csv_write(out / "01_样本验收排名.csv", list(summary[0]), summary)
    csv_write(out / "02_Top10完整详情.csv", list(top10[0]), top10)
    csv_write(out / "03_尚缺测试图片.csv", list(FIELDS) + ["reason"], missing)
    group_rows = []
    for provider in sorted({s["provider"] for s in summary}):
        group = [s for s in summary if s["provider"] == provider]
        group_rows.append({
            "provider": provider, "split": args.split, "samples": len(group),
            "top1_hits": sum(s["hit_top1"] for s in group),
            "top3_hits": sum(s["hit_top3"] for s in group),
            "top5_hits": sum(s["hit_top5"] for s in group),
        })
    csv_write(out / "04_厂商摘要.csv", list(group_rows[0]), group_rows)
    print("Finished:", len(present), "tested /", len(missing), "missing of",
          len(chosen), args.split, "cases")
    print("Output:", out)
    print("Read-only: app.py, game data, GitHub main, image files unchanged.")
    if args.split == "holdout":
        print("HOLDOUT SCORED: do not use these results for parameter tuning.")


if __name__ == "__main__":
    main()
