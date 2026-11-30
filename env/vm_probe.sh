#!/usr/bin/env bash
# 采集"ELF 装入与虚拟内存"实测数据（全部在本机 Docker 内完成）。
#   ./env/vm_probe.sh
#
# 输出到 docs/evidence/vm/。
# 说明：i386 目标由 qemu-i386 模拟，因此
#   - readelf / LD_DEBUG 反映的是真实的 ELF 与 ld.so 行为；
#   - qemu -strace 展示的是 guest 视角的 mmap 序列；
#   - i386 的 ASLR 在 qemu 下是关闭的，/proc/<pid>/maps 也是宿主视图，
#     所以"地址空间布局 + ASLR"这一项用 amd64 的 smallest 演示。
set -euo pipefail
cd "$(dirname "$0")/.."
OUT=docs/evidence/vm
mkdir -p "$OUT"

run() { docker run --rm -i --platform linux/amd64 -v "$PWD":/work -w /work -e TERM=dumb ex2a-lab:latest "$@"; }

echo "[1/5] readelf：段、权限、对齐"
run bash -c '
for b in challenges/ret2text/ret2text challenges/ret2shellcode/ret2shellcode \
         challenges/ret2libc3/ret2libc3 challenges/srop/smallest/smallest; do
  echo "########## $b"
  readelf -hW "$b" | grep -E "Class:|Machine:|Type:|Entry point"
  readelf -lW "$b" | grep -E "^  (LOAD|INTERP|GNU_STACK|DYNAMIC|GNU_RELRO)"
  echo
done' > "$OUT/01_readelf_segments.txt" 2>&1

echo "[2/5] 动态链接器装入过程（LD_DEBUG=libs）"
run bash -c 'echo hi | LD_DEBUG=libs ./challenges/ret2text/ret2text 2>&1 | grep -E "find library|trying file|calling init"' \
  > "$OUT/02_ld_debug.txt" 2>&1

echo "[3/5] guest 视角的 mmap 序列（qemu -strace）"
run bash -c 'printf "hi\n" | qemu-i386 -strace ./challenges/ret2text/ret2text 2>&1 | grep -E "openat|mmap2"' \
  > "$OUT/03_qemu_mmap.txt" 2>&1

echo "[4/5] 地址空间布局与 ASLR（amd64 smallest，跑两次对比）"
run python3 - <<'PY' > "$OUT/04_maps_aslr.txt" 2>&1
import time

from pwn import process

for i in (1, 2):
    p = process("./challenges/srop/smallest/smallest")
    time.sleep(0.3)
    print(f"--- run{i}")
    for line in open(f"/proc/{p.pid}/maps").read().splitlines():
        if any(k in line for k in ("smallest", "[stack]", "[vdso]", "[vvar]", "[heap]")):
            print("   ", line)
    p.close()
PY

echo "[5/5] smaps：同一进程各段的权限位"
run python3 - <<'PY' > "$OUT/05_smaps_perms.txt" 2>&1
import time

from pwn import process

p = process("./challenges/srop/smallest/smallest")
time.sleep(0.3)
lines = open(f"/proc/{p.pid}/smaps").read().splitlines()
keep = ("smallest", "[stack]", "[vdso]", "[vvar]")
for i, line in enumerate(lines):
    if "-" in line and any(k in line for k in keep):
        print(line)
        for nxt in lines[i + 1:i + 10]:
            if nxt.startswith(("Size:", "Rss:", "VmFlags:")):
                print("   ", nxt.strip())
p.close()
PY

echo "[ok] 输出在 $OUT"
ls -l "$OUT"
