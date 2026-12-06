#!/usr/bin/env python3
"""把 GeoReference 里的媒体种子（92 家）抽成一份共享只读 JSON。

源：/srv/geo/data/reference/seed_data.py
出：/srv/geo/data/media/seed.json（页面、排期共用，不随项目复制）

    python3 scripts/seed_media.py                 # 默认从 GeoReference 抽，写共享库
    python3 scripts/seed_media.py --src a.py --out b.json

抽一次就够；源包更新后重跑这条命令，页面和 geo_plan 都读新文件。
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

DEFAULT_SRC = Path(
    "/srv/geo/data/reference/"
    "seed_data.py"
)
DEFAULT_OUT = Path("/srv/geo/data/media/seed.json")
KEEP = (
    "name", "category", "tier", "grade", "url", "price_min", "price_max",
    "draft_fee", "inclusion", "scenarios", "geo_value", "authority_score", "ai_credibility",
)


def load_rows(src: Path) -> list[dict]:
    ns: dict = {}
    code = compile(src.read_text(encoding="utf-8"), str(src), "exec")
    exec(code, ns)  # noqa: S102 - 本地只读的数据文件
    rows = ns.get("SEED_MEDIA") or []
    out: list[dict] = []
    seen: set[str] = set()
    for row in rows:
        if not isinstance(row, dict):
            continue
        name = str(row.get("name") or "").strip()
        if not name or name in seen:
            continue
        seen.add(name)
        out.append({key: row.get(key) for key in KEEP if key in row})
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="抽 GEO 媒体种子库")
    parser.add_argument("--src", type=Path, default=DEFAULT_SRC)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if not args.src.is_file():
        raise SystemExit(f"找不到种子源：{args.src}")
    rows = load_rows(args.src)
    if not rows:
        raise SystemExit("种子源里没有 SEED_MEDIA")
    payload = {
        "version": "2026-12",
        "generated": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "source": str(args.src),
        "count": len(rows),
        "items": rows,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    tiers: dict[str, int] = {}
    cats: dict[str, int] = {}
    for row in rows:
        tiers[str(row.get("tier") or "-")] = tiers.get(str(row.get("tier") or "-"), 0) + 1
        cats[str(row.get("category") or "-")] = cats.get(str(row.get("category") or "-"), 0) + 1
    print(f"写入 {args.out}：{len(rows)} 家")
    print("档位：" + "，".join(f"{k}={v}" for k, v in sorted(tiers.items())))
    print("类型：" + "，".join(f"{k}={v}" for k, v in sorted(cats.items())))


if __name__ == "__main__":
    main()
