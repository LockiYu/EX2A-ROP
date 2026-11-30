#!/usr/bin/env bash
# 录制 + 烧字幕 + 转 MP4，一条命令产出 media/ex2a_play.mp4。
#   ./media/make_video.sh
#
# 依赖：asciinema（录制）、agg（cast→gif）、ffmpeg（gif→mp4）、Pillow（字幕贴图）。
# 字幕时间戳由 media/demo.sh 里的 sub() 写入 media/subs.tsv，
# 再由 media/burn_subs.py 叠到画面上（本机 ffmpeg 没有 libass/freetype）。
set -euo pipefail
cd "$(dirname "$0")/.."

COLS=${COLS:-120}
ROWS=${ROWS:-36}
FONT=${FONT:-"Menlo, PingFang SC"}
PY=${PYTHON:-python3}

for bin in asciinema agg ffmpeg; do
    command -v "$bin" >/dev/null || { echo "[!] 缺少 $bin"; exit 1; }
done
"$PY" -c "import PIL" 2>/dev/null || { echo "[!] $PY 缺少 Pillow，可用 PYTHON=/path/to/python3 指定"; exit 1; }

echo "[1/4] 录制终端（${COLS}x${ROWS}）"
rm -f media/ex2a.cast media/subs.tsv
script -q /dev/null bash -c "stty rows $ROWS cols $COLS 2>/dev/null; asciinema record --overwrite --command 'bash media/demo.sh' media/ex2a.cast" >/dev/null 2>&1

echo "[2/4] cast → gif"
agg --font-family "$FONT" --font-size 15 --line-height 1.35 --fps-cap 15 \
    --idle-time-limit 60 media/ex2a.cast media/ex2a.gif 2>&1 | grep -iE "warn|error" || true

echo "[3/4] 从录屏事件生成字幕时间点"
"$PY" media/make_subs.py media/ex2a.cast media/subs.tsv

echo "[4/4] 叠加字幕 → mp4"
"$PY" media/burn_subs.py media/ex2a.gif media/subs.tsv media/ex2a_play.mp4

rm -f media/ex2a.gif
ffprobe -v error -show_entries format=duration,size -show_entries stream=width,height,nb_frames \
    -of default=nw=1 media/ex2a_play.mp4
