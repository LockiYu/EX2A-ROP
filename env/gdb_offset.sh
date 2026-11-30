#!/usr/bin/env bash
# 用 qemu-i386 的 gdbstub + gdb-multiarch，实测 main 里 gets(buf) 的 buf 与 ebp 的距离。
# 32 位目标在 aarch64 上无法被 ptrace 直接调试，所以走 qemu 的 gdbstub。
#
#   ./env/gdb_offset.sh                       # 默认 ret2text
#   ./env/gdb_offset.sh ret2libc1/ret2libc1   # 换一道题
set -euo pipefail
BIN="challenges/${1:-ret2text/ret2text}"
BREAK="${2:-0x80486ae}"          # 默认：ret2text 里 call gets@plt 那条指令

docker run --rm --platform linux/amd64 \
    -v "$(cd "$(dirname "$0")/.." && pwd)":/work -w /work \
    -e TERM=dumb ex2a-lab:latest bash -c "
printf 'AAAAAAAAAAAAAAAAAAAAAAAA\n' > /tmp/in.bin
qemu-i386 -g 1234 '$BIN' < /tmp/in.bin > /dev/null 2>&1 &
QEMU=\$!
sleep 1
gdb-multiarch -q -batch \
  -ex 'set architecture i386' -ex 'target remote :1234' \
  -ex 'b *$BREAK' -ex 'c' \
  -ex 'printf \"ebp = %#x  buf(eax) = %#x\n\", \$ebp, \$eax' \
  -ex 'printf \"ebp - buf = %#x\n\", \$ebp - \$eax' \
  -ex 'printf \"覆盖返回地址需要的填充 = %d 字节\n\", \$ebp - \$eax + 4' \
  -ex 'x/4wx \$ebp-4' \
  '$BIN' 2>&1 | grep -v 'No such file'
kill \$QEMU 2>/dev/null || true
"
