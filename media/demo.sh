#!/usr/bin/env bash
# 演示脚本：按顺序跑完 6 道基础题 + 1 道 SROP 题。
# 用 asciinema 录制、agg 转帧、ffmpeg 转 mp4：
#   asciinema rec --overwrite --command "bash media/demo.sh" media/ex2a.cast
#   agg media/ex2a.cast media/ex2a.gif
#   ffmpeg -y -i media/ex2a.gif -movflags faststart -pix_fmt yuv420p media/ex2a_play.mp4
set -u
cd "$(dirname "$0")/.."

C='\033[1;36m'; G='\033[1;32m'; Y='\033[1;33m'; N='\033[0m'
step() { printf "\n${C}== %s ==${N}\n" "$1"; sleep 0.4; }
# 逐字符打印命令行，让录屏看起来像真的在敲键盘
type() {
    local str="$1" i
    printf "${Y}"
    for ((i = 0; i < ${#str}; i++)); do
        printf "%s" "${str:$i:1}"
        sleep 0.008
    done
    printf "${N}\n"
}
run_local() {
    type "\$ python3 exp/$1.py"
    docker run --rm --platform linux/amd64 -v "$PWD":/work -w /work \
        -e TERM=dumb ex2a-lab:latest python3 "exp/$1.py" 2>&1 \
        | grep -vE "^\[x\] Starting|^\[\+\] Starting|^\[\*\] Stopped|^\[x\] Stopped" \
        | grep -vE "^\s*$" | sed -e 's/^/  /'
}
run_srop() {
    type "\$ ssh baoli-server   # 原生 x86_64，SROP 需要真实内核 rt_sigreturn"
    type "\$ python3 exp/srop_smallest.py"
    ssh -o BatchMode=yes baoli-server 'cd /root/ex2a && TERM=dumb python3 exp/srop_smallest.py' 2>&1 \
        | grep -vE "^\[x\] Starting|^\[\+\] Starting|^\[\*\] Stopped" \
        | grep -vE "Terminal features|setupterm" | sed -e 's/^/  /'
}

clear
printf "${G}实验 2A 演示：栈溢出与 ROP 利用${N}\n"
printf "题目：ctf-challenges 6 道基础题 + SROP（2016 360 春秋杯 smallest）\n"

step "环境：amd64 用户态 + i386 multilib，32 位目标经 qemu-i386 透明执行"
docker run --rm --platform linux/amd64 -v "$PWD":/work -w /work -e TERM=dumb \
    ex2a-lab:latest bash -c 'uname -m; /lib/ld-linux.so.2 --version | head -1; python3 -c "import pwn;print(\"pwntools\", pwn.version)"' 2>&1 | sed -e 's/^/  /'

step "0. 保护机制一览"
docker run --rm --platform linux/amd64 -v "$PWD":/work -w /work -e TERM=dumb \
    ex2a-lab:latest python3 env/checksec.py --table --brief 2>&1 | sed -e 's/^/  /' 

step "1. ret2text —— 直接跳到 secure() 里的 system(\"/bin/sh\")"
run_local ret2text

step "2. ret2shellcode —— strncpy 把 shellcode 搬进可执行的 buf2"
run_local ret2shellcode

step "3. ret2syscall —— 拼 gadget 完成 execve 系统调用"
run_local ret2syscall

step "4. ret2libc1 —— 用 PLT 里的 system + 程序里的 /bin/sh"
run_local ret2libc1

step "5. ret2libc2 —— 先用 gets 把 /bin/sh 写进 .bss，再调 system"
run_local ret2libc2

step "6. ret2libc3 —— 泄漏 puts 地址算 libc base，再打第二阶段"
run_local ret2libc3

step "7. SROP —— 用 rt_sigreturn 一次性装载所有寄存器"
run_srop

printf "\n${G}全部 7 道题复现完成${N}\n"
