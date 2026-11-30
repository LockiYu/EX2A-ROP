#!/usr/bin/env python3
"""打印几个目标的段信息，供演示视频和报告引用。

    python3 env/show_segments.py
"""
from pathlib import Path

from pwn import ELF

TARGETS = [
    "challenges/ret2text/ret2text",
    "challenges/ret2shellcode/ret2shellcode",
    "challenges/srop/smallest/smallest",
]


def main() -> None:
    print(f"{'目标':<30} {'LOAD 段（权限 @ 虚址, 对齐）':<48} GNU_STACK")
    print("-" * 100)
    for t in TARGETS:
        elf = ELF(t, checksec=False)
        loads = []
        stack = "?"
        for seg in elf.segments:
            name = seg.header.p_type
            if name == "PT_LOAD":
                flags = seg.header.p_flags
                perm = ("R" if flags & 4 else "-") + ("W" if flags & 2 else "-") + ("E" if flags & 1 else "-")
                loads.append(f"{perm} @ {seg.header.p_vaddr:#x} (align {seg.header.p_align:#x})")
            elif name == "PT_GNU_STACK":
                flags = seg.header.p_flags
                perm = ("R" if flags & 4 else "-") + ("W" if flags & 2 else "-") + ("E" if flags & 1 else "-")
                stack = perm
        name = Path(t).name
        print(f"{name:<30} {'; '.join(loads):<48} {stack}")
    print()
    print("GNU_STACK=RW  → 栈不可执行（NX）；GNU_STACK=RWE → 可执行栈（exec-stack）")


if __name__ == "__main__":
    main()
