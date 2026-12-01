#!/usr/bin/env python3
"""把 media/subs.tsv + 录屏 GIF 合成为带字幕的 MP4。

为什么不用 ffmpeg 的 subtitles/drawtext 滤镜：本机的 ffmpeg 没有编进 libass/freetype。
这里改成"每条字幕渲染成一张带透明通道的 PNG，再用 overlay 滤镜按时间窗叠上去"。

用法：python3 media/burn_subs.py media/ex2a.gif media/subs.tsv media/ex2a_play.mp4
"""
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FONT = "/System/Library/Fonts/Supplemental/Songti.ttc"
FONT_SIZE = 22
MAX_CHARS = 48          # 单行最多字数，超出自动折行
PAD = 12
BAND = 126          # 画面底部额外加的黑边高度，字幕只占这条，不遮终端内容


def load_subs(tsv: Path, total: float):
    rows = []
    for line in tsv.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        t, msg = line.split("\t", 1)
        rows.append((float(t), msg))
    out = []
    for i, (start, msg) in enumerate(rows):
        end = rows[i + 1][0] if i + 1 < len(rows) else total
        out.append((start, min(end, total), msg))
    return out


def wrap(text: str, width: int) -> list[str]:
    lines, cur = [], ""
    for ch in text:
        cur += ch
        if len(cur) >= width:
            lines.append(cur)
            cur = ""
    if cur:
        lines.append(cur)
    return lines[:3]


def make_caption(text: str, width: int, idx: int) -> Image.Image:
    font = ImageFont.truetype(FONT, FONT_SIZE)
    lines = wrap(text, MAX_CHARS)
    line_h = FONT_SIZE + 10
    h = line_h * len(lines) + PAD * 2
    img = Image.new("RGBA", (width, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, width, h], fill=(0, 0, 0, 190))
    y = PAD
    for line in lines:
        bbox = d.textbbox((0, 0), line, font=font)
        x = (width - (bbox[2] - bbox[0])) // 2
        d.text((x, y), line, font=font, fill=(255, 255, 255, 255))
        y += line_h
    path = Path(f"/tmp/cap_{idx:02d}.png")
    img.save(path)
    return path


def main() -> int:
    gif, tsv, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    im = Image.open(gif)
    width, height = im.size
    total = 0.0
    try:
        while True:
            total += (im.info.get("duration") or 100) / 1000.0
            im.seek(im.tell() + 1)
    except EOFError:
        pass

    subs = load_subs(tsv, total)
    pngs = [make_caption(msg, width, i) for i, (_, _, msg) in enumerate(subs)]

    inputs = ["-i", str(gif)]
    for p in pngs:
        inputs += ["-i", str(p)]

    chain = [f"[0:v]pad=iw:ih+{BAND}:0:0:black[bg]"]
    prev = "[bg]"
    for i, (start, end, _) in enumerate(subs):
        label = f"[v{i}]"
        chain.append(
            f"{prev}[{i + 1}:v]overlay=0:H-h-4:enable='gte(t,{start:.2f})*lt(t,{end:.2f})'{label}"
        )
        prev = label
    graph = ";".join(chain) + f";{prev}scale=trunc(iw/2)*2:trunc(ih/2)*2[out]"

    cmd = ["ffmpeg", "-y", "-loglevel", "error", *inputs,
           "-filter_complex", graph, "-map", "[out]",
           "-r", "12", "-movflags", "+faststart", "-pix_fmt", "yuv420p", str(out)]
    print("+ ffmpeg ... (filter_complex 长度 %d)" % len(graph))
    subprocess.run(cmd, check=True)
    print(f"[ok] {out} （{out.stat().st_size // 1024} KB，{total:.1f}s，{len(subs)} 条字幕）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
