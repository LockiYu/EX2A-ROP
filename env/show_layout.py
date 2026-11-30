#!/usr/bin/env python3
"""打印两次运行的关键映射，用来演示"代码段固定、栈/vdso 随机"。

    python3 env/show_layout.py
"""
import time

from pwn import process


def show(run: int) -> None:
    p = process("./challenges/srop/smallest/smallest")
    time.sleep(0.3)
    print(f"--- 第 {run} 次运行")
    for line in open(f"/proc/{p.pid}/maps").read().splitlines():
        if "smallest" in line:
            print("   代码段  ", line.split()[0], line.split()[-1].split("/")[-1])
        elif "[stack]" in line:
            print("   栈      ", line.split()[0])
        elif "[vdso]" in line:
            print("   vdso    ", line.split()[0])
    p.close()


if __name__ == "__main__":
    show(1)
    show(2)
    print("=> 代码段固定在 0x400000（无 PIE），栈与 vdso 每次都不同（ASLR）")
