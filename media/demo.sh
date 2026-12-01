#!/usr/bin/env bash
# 演示脚本：按"环境 → 保护 → ELF 装入 → 虚拟内存 → 偏移实测 → 6 道题 → SROP"顺序跑完。
# 字幕时间点由 media/make_subs.py 从录屏事件里解析 "== 第 N 步 ==" 得到，
# 文案在 media/captions.tsv，最终由 media/make_video.sh 烧进画面。
#
#   asciinema record --overwrite --command "bash media/demo.sh" media/ex2a.cast
set -u
cd "$(dirname "$0")/.."

C='\033[1;36m'; G='\033[1;32m'; Y='\033[1;33m'; N='\033[0m'


step() { printf "\n${C}== %s ==${N}\n" "$1"; sleep 0.3; }
type_cmd() {
    local s="$1" i
    printf "${Y}\$ "
    for ((i = 0; i < ${#s}; i++)); do printf "%s" "${s:$i:1}"; sleep 0.006; done
    printf "${N}\n"
}
run_local() {
    type_cmd "python3 exp/$1.py"
    docker run --rm --platform linux/amd64 -v "$PWD":/work -w /work \
        -e TERM=dumb ex2a-lab:latest python3 "exp/$1.py" 2>&1 \
        | grep -vE "Starting local process|Stopped process|Loading gadgets" \
        | grep -vE "^\s*$" | sed -e 's/^/  /'
}
run_sh() {
    type_cmd "$1"
    shift
    bash -c "$*" 2>&1 | sed -e 's/^/  /'
}

clear
printf "${G}实验 2A：基于栈溢出的 ROP 利用${N}\n"
printf "6 道基础题（ret2text / ret2shellcode / ret2syscall / ret2libc1-3）\n"
printf "1 道高级题（SROP：2016 360 春秋杯 smallest）\n"
sleep 1.2

step "第 0 步｜实验环境"
docker run --rm --platform linux/amd64 -v "$PWD":/work -w /work -e TERM=dumb \
    ex2a-lab:latest bash -c 'uname -m; /lib/ld-linux.so.2 --version | head -1; python3 -c "import pwn; print(\"pwntools\", pwn.version)"' 2>&1 | sed -e 's/^/  /'
sleep 1.8

step "第 1 步｜保护机制总表"
docker run --rm --platform linux/amd64 -v "$PWD":/work -w /work -e TERM=dumb \
    ex2a-lab:latest python3 env/checksec.py --table --brief 2>&1 | sed -e 's/^/  /'
sleep 2.2

step "第 2 步｜ELF 段与权限对照"
docker run --rm --platform linux/amd64 -v "$PWD":/work -w /work -e TERM=dumb \
    ex2a-lab:latest python3 env/show_segments.py 2>&1 | sed -e 's/^/  /'
sleep 2.0

step "第 3 步｜装入过程（guest 视角的系统调用）"
docker run --rm --platform linux/amd64 -v "$PWD":/work -w /work -e TERM=dumb ex2a-lab:latest bash -c '
echo hi | LD_DEBUG=libs ./challenges/ret2text/ret2text 2>&1 | grep -E "trying file|calling init" | head -3
printf "hi\n" | qemu-i386 -strace ./challenges/ret2text/ret2text 2>&1 | grep -E "mmap2" | head -5' 2>&1 | sed -e 's/^/  /'
sleep 0.8

step "第 4 步｜地址空间布局与 ASLR"
docker run --rm --platform linux/amd64 -v "$PWD":/work -w /work -e TERM=dumb \
    ex2a-lab:latest python3 env/show_layout.py 2>&1 | grep -vE "Starting|Stopped" | sed -e 's/^/  /'
sleep 2.2

step "第 5 步｜buf 到 ebp 的偏移"
./env/gdb_offset.sh 2>&1 | grep -E "ebp =|ebp - buf|覆盖返回地址" | sed -e 's/^/  /'
sleep 2.2

step "第 6 步｜ret2text"
run_local ret2text
sleep 0.6

step "第 7 步｜ret2shellcode"
run_local ret2shellcode
sleep 0.6

step "第 8 步｜ret2syscall"
run_local ret2syscall
sleep 0.6

step "第 9 步｜ret2libc1"
run_local ret2libc1
sleep 0.6

step "第 10 步｜ret2libc2"
run_local ret2libc2
sleep 0.6

step "第 11 步｜ret2libc3"
run_local ret2libc3
sleep 0.6

step "第 12 步｜ret2dlresolve（No / Partial / Full RELRO 对照）"
for v in no-relro partial full; do
    printf "  ${Y}--- %s${N}\n" "$v"
    docker run --rm --platform linux/amd64 -v "$PWD":/work -w /work -e TERM=dumb \
        ex2a-lab:latest python3 "exp/ret2dlresolve.py" "$v" 2>&1 \
        | grep -E "保护：|PWNED|取证成功|不可用" | sed -e 's/^/  /'
done
sleep 2.2

step "第 13 步｜SROP（smallest，运行日志）"
type_cmd "cat docs/evidence/srop_smallest.log"
sed -e 's/^/  /' docs/evidence/srop_smallest.log
sleep 4

printf "\n${G}演示结束${N}：6 道基础题现场执行；SROP 展示原生 x86_64 运行日志\n"
printf "仓库：https://github.com/LockiYu/EX2A-ROP\n"
sleep 2
