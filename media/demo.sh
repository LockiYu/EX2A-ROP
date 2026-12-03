#!/usr/bin/env bash
# 长版演示：自我介绍 → 环境 → 保护 → ELF 装入 → 虚拟内存 → 偏移实测 →
#           6 道基础题 → ret2dlresolve(3 变体) → BROP → SROP → fuckup → 收尾
# 字幕时间点由 media/make_subs.py 从 "== 第 N 步 ==" 解析，文案在 media/captions.tsv。
set -u
cd "$(dirname "$0")/.."

C='\033[1;36m'; G='\033[1;32m'; Y='\033[1;33m'; N='\033[0m'
step() { printf "\n${C}== %s ==${N}\n" "$1"; sleep 0.4; }
say()  { printf "${N}%s\n" "$1"; sleep "${2:-2.4}"; }
hold() { sleep "${1:-2.5}"; }
type_cmd() {
    local s="$1" i
    printf "${Y}\$ "
    for ((i = 0; i < ${#s}; i++)); do printf "%s" "${s:$i:1}"; sleep 0.01; done
    printf "${N}\n"
}
run_local() {
    type_cmd "python3 exp/$1.py"
    docker run --rm --platform linux/amd64 -v "$PWD":/work -w /work \
        -e TERM=dumb ex2a-lab:latest python3 "exp/$1.py" 2>&1 \
        | grep -vE "Starting local process|Stopped process|Loading gadgets" \
        | grep -vE "^\s*$" | sed -e 's/^/  /'
}

clear
printf "${G}《软件与系统安全》实验 2A   演示视频${N}\n"
printf "于豪杰　中国科学院大学　学号 202628015059027\n\n"
say "大家好，我是于豪杰，学号 202628015059027。" 2.2
say "这段视频演示实验 2A 的全部内容：6 道基础 ROP 题、两道高级题（SROP 与 ret2dlresolve），" 2.0
say "以及 ELF 装入、虚拟内存、ASLR 这些原理部分的实测过程。" 2.0
say "所有操作都在本机 Docker 里完成，题目来自 ctf-wiki 的 ctf-challenges 仓库。" 2.2
say "视频按“原理 → 基础题 → 高级题 → 结论”的顺序，每一步都有字幕说明。" 2.0
say "我先把报告的目录和仓库结构过一遍：报告 39 页，代码在 exp/ 下一题一个文件。" 2.2
say "所有结果都能用一条命令重跑，日志在 docs/evidence/ 里。" 2.0

step "第 0 步｜实验环境"
say "先确认环境：amd64 容器 + i386 多库，32 位题目由 qemu-i386 透明执行。"
docker run --rm --platform linux/amd64 -v "$PWD":/work -w /work -e TERM=dumb \
    ex2a-lab:latest bash -c 'uname -m; /lib/ld-linux.so.2 --version | head -1; python3 -c "import pwn; print(\"pwntools\", pwn.version)"' 2>&1 | sed -e 's/^/  /'
sleep 1.6

hold 2.5
step "第 1 步｜保护机制总表"
say "checksec 一屏看完：全部无 Canary，除 ret2shellcode 外都开了 NX，全部无 PIE。"
docker run --rm --platform linux/amd64 -v "$PWD":/work -w /work -e TERM=dumb \
    ex2a-lab:latest python3 env/checksec.py --table --brief 2>&1 | sed -e 's/^/  /'
sleep 2.0

hold 2.5
step "第 2 步｜ELF 段与权限"
say "装上与检查看 readelf：GNU_STACK 是 RW 就是 NX，是 RWE 就是可执行栈——ret2shellcode 全靠它。"
docker run --rm --platform linux/amd64 -v "$PWD":/work -w /work -e TERM=dumb \
    ex2a-lab:latest python3 env/show_segments.py 2>&1 | sed -e 's/^/  /'
sleep 2.0

hold 2.5
step "第 3 步｜装入过程"
say "动态链接器先整库预留地址，再按段 MAP_FIXED，每段权限彼此独立。"
docker run --rm --platform linux/amd64 -v "$PWD":/work -w /work -e TERM=dumb ex2a-lab:latest bash -c '
echo hi | LD_DEBUG=libs ./challenges/ret2text/ret2text 2>&1 | grep -E "trying file|calling init" | head -3
printf "hi\n" | qemu-i386 -strace ./challenges/ret2text/ret2text 2>&1 | grep -E "mmap2" | head -4' 2>&1 | sed -e 's/^/  /'
sleep 2.0

hold 2.5
step "第 4 步｜虚拟内存与 ASLR"
say "同一个程序跑两次：代码段固定在 0x400000（无 PIE），栈和 vdso 每次都变。"
docker run --rm --platform linux/amd64 -v "$PWD":/work -w /work -e TERM=dumb \
    ex2a-lab:latest python3 env/show_layout.py 2>&1 | grep -vE "Starting|Stopped" | sed -e 's/^/  /'
sleep 2.0

hold 2.5
step "第 5 步｜buf 到 ebp 的偏移"
say "gdb 在 call gets 处停下，实测 ebp-buf = 0x6c，所以填充 112 字节后就是返回地址。"
./env/gdb_offset.sh 2>&1 | grep -E "ebp =|ebp - buf|覆盖返回地址" | sed -e 's/^/  /'
sleep 2.0

hold 2.5
step "第 6 步｜ret2text"
say "这是最简单的一种：程序自己带着 system 调用，只需要覆盖返回地址。" 1.6
say "程序自带 system(\"/bin/sh\")，把返回地址改成压参指令 0x804863a。"
run_local ret2text
sleep 1.2

hold 2.5
step "第 7 步｜ret2shellcode"
say "这一题的关键不是漏洞，而是程序自带的 strncpy 恰好提供了写原语。" 1.6
say "strncpy 把 shellcode 搬进可执行的 buf2，返回地址改成 buf2。"
run_local ret2shellcode
sleep 1.2

hold 2.5
step "第 8 步｜ret2syscall"
say "程序是静态链接的，没有 system，只能自己拼系统调用。" 1.6
say "没有 system，用 pop 系列 gadget 拼出 execve 系统调用。"
run_local ret2syscall
sleep 1.2

hold 2.5
step "第 9 步｜ret2libc1"
say "从这一题开始要自己搭调用帧：函数地址、返回地址、参数三格。" 1.6
say "system 与 /bin/sh 都在程序里，自己搭 [system][返回地址][参数] 的栈帧。"
run_local ret2libc1
sleep 1.2

hold 2.5
step "第 10 步｜ret2libc2"
say "缺口变成字符串了，那就先用 gets 写一个进去。" 1.6
say "system 在、字符串不在，先用 gets 把 /bin/sh 写进 .bss，再 system(buf2)。"
run_local ret2libc2
sleep 1.2

hold 2.5
step "第 11 步｜ret2libc3"
say "system 和字符串都没有了，只能先泄漏 libc 地址。" 1.6
say "泄漏 puts 地址算 libc base，再打第二阶段；main 的 16 字节对齐让偏移从 0x70 变成 0x68。"
run_local ret2libc3
sleep 1.2

hold 2.5
step "第 12 步｜ret2dlresolve（No / Partial / Full RELRO 对照）"
say "高级题之一：不泄漏 libc，而是骗动态链接器自己去解析一个符号。" 1.8
say "不泄漏 libc，直接伪造符号表让链接器解析 system；Full RELRO 下这招失效。"
for v in no-relro partial full; do
    printf "  ${Y}--- %s${N}\n" "$v"
    docker run --rm --platform linux/amd64 -v "$PWD":/work -w /work -e TERM=dumb \
        ex2a-lab:latest python3 exp/ret2dlresolve.py "$v" 2>&1 \
        | grep -E "保护：|PWNED|取证成功|不可用" | sed -e 's/^/  /'
done
sleep 2.0

hold 2.5
step "第 13 步｜BROP（盲打）"
say "没有二进制也能打：靠“打崩—重连”探测偏移、stop gadget、BROP gadget，再泄漏内存。"
say "探测方法、记录与本机限制都放在 docs/evidence/brop_probe.txt。"
sed -e 's/^/  /' docs/evidence/brop_probe.txt 2>/dev/null || true
sleep 2.0

hold 2.5
step "第 14 步｜SROP"
say "高级题之二：SROP，用内核的 sigreturn 一次性装载所有寄存器。" 1.8
say "SROP 需要内核真正执行 rt_sigreturn；本机模拟层做不到，这里展示在原生 x86_64 上采集的运行日志。"
sed -e 's/^/  /' docs/evidence/srop_smallest.log
sleep 3.0

hold 2.5
step "第 15 步｜fuckup（32 位 SROP 题目）"
say "最后是 ctf-wiki SROP 页“题目”一栏给的 32 位题。" 1.6
say "ctf-wiki SROP 页“题目”一栏给的题；本机只做静态分析：有 RW 段、有 int 0x80 与 pop 链。"
sed -e 's/^/  /' docs/evidence/srop_fuckup/01_static.txt 2>/dev/null | head -16
sleep 2.0

hold 2.5
step "收尾"
printf "${G}6 道基础题 + SROP + ret2dlresolve${N}；完整报告与代码见 https://github.com/LockiYu/EX2A-ROP\n"
say "以上就是实验 2A 的全部演示，谢谢观看。" 2.0
hold 2.0
