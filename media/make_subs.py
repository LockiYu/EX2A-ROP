#!/usr/bin/env python3
"""从 asciinema cast 里找出每个"第 N 步"的时间点，生成字幕表。

为什么要从 cast 取时间：demo.sh 里的挂钟时间和录屏时间轴之间隔着
asciinema 启动、agg 的空闲压缩等偏差，按挂钟打点会错位；直接读录屏事件
的时间戳，画面和字幕天然对齐。

用法：python3 media/make_subs.py media/ex2a.cast media/subs.tsv
"""
import json
import re
import sys
from pathlib import Path

STEP_RE = re.compile(r"== (第 \d+ 步)｜([^=]+?)\s*==")


def load_captions(path: Path) -> dict[str, str]:
    caps = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        key, text = line.split("\t", 1)
        caps[key.strip()] = text.strip()
    return caps


def main() -> int:
    cast, out = Path(sys.argv[1]), Path(sys.argv[2])
    caps = load_captions(Path(__file__).with_name("captions.tsv"))

    # asciinema 3.x 的 cast 里时间戳是"增量"而不是绝对值，必须按文件顺序累加；
    # 与 agg 的换算一致，否则字幕会和画面对不上。
    events = []
    acc = 0.0
    for line in cast.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("{"):
            continue
        try:
            dt, kind, data = json.loads(line)
        except ValueError:
            continue
        acc += float(dt)
        if kind == "o":
            events.append((acc, data))

    rows: list[tuple[float, str]] = []
    if "start" in caps:
        rows.append((0.0, caps["start"]))

    seen = set()
    for t, data in events:
        for m in STEP_RE.finditer(data):
            label = m.group(1)
            if label in seen:
                continue
            seen.add(label)
            num = label.split()[1]
            caption = caps.get(num, f"{label}｜{m.group(2).strip()}")
            rows.append((t, caption))

    if "end" in caps:
        rows.append((events[-1][0] if events else 0.0, caps["end"]))

    rows.sort(key=lambda r: r[0])
    with open(out, "w", encoding="utf-8") as f:
        for t, text in rows:
            f.write(f"{t:.2f}\t{text}\n")
    print(f"[ok] {len(rows)} 条字幕 → {out}")
    for t, text in rows:
        print(f"  {t:6.2f}s  {text[:50]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
