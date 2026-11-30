#!/usr/bin/env bash
# 构建 / 更新实验镜像（amd64 userland + i386 multilib + qemu-user）
set -euo pipefail
cd "$(dirname "$0")"
docker build --platform linux/amd64 -t ex2a-lab:latest .
echo "[ok] image ex2a-lab:latest"
