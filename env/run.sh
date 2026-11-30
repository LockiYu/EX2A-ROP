#!/usr/bin/env bash
# 在实验镜像中执行命令；不带参数则进入交互 shell。
#   ./env/run.sh                       # 交互
#   ./env/run.sh python3 exp/ret2text.py
# 说明：32 位目标依赖 binfmt_misc 中的 qemu-i386，容器无需 --privileged。
set -euo pipefail
SRC="$(cd "$(dirname "$0")/.." && pwd)"
exec docker run --rm -i ${TTY:+-t} \
    --platform linux/amd64 \
    -v "$SRC":/work \
    -w /work \
    --security-opt seccomp=unconfined \
    ex2a-lab:latest "$@"
