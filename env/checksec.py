#!/usr/bin/env python3
"""EX2A 目标程序侦察脚本：打印每题的结构、保护机制与关键符号。

用法（在实验镜像内，仓库根目录）：
    python3 env/checksec.py            # 全部题目
    python3 env/checksec.py ret2text   # 单题
"""
import sys
from pwn import ELF, context

context.log_level = "error"

TARGETS = {
    "ret2text": "challenges/ret2text/ret2text",
    "ret2shellcode": "challenges/ret2shellcode/ret2shellcode",
    "ret2syscall": "challenges/ret2syscall/rop",
    "ret2libc1": "challenges/ret2libc1/ret2libc1",
    "ret2libc2": "challenges/ret2libc2/ret2libc2",
    "ret2libc3": "challenges/ret2libc3/ret2libc3",
    "srop-smallest": "challenges/srop/smallest/smallest",
    "srop-fakeup": "challenges/srop/fakeup/fuckup",
}

WANT_SYM = ("main", "secure", "system", "gets", "puts", "printf", "read",
            "buf2", "shell", "buf1", "__libc_start_main")
WANT_PLT = ("system", "gets", "puts", "printf", "read", "__libc_start_main")


def dump(name: str, path: str) -> None:
    elf = ELF(path, checksec=False)
    print("=" * 72)
    print(f"{name:14s} {path}")
    static = elf.get_section_by_name(".dynamic") is None
    print(f"  type={elf.elftype} arch={elf.arch} bits={elf.bits} "
          f"PIE={elf.pie} static={static}")
    print(f"  entry=0x{elf.entry:x} base=0x{elf.address:x}")
    for line in elf.checksec().splitlines():
        print("  " + line)
    syms = {k: hex(v) for k, v in elf.symbols.items() if k in WANT_SYM}
    print("  symbols:", syms)
    plt = {k: hex(v) for k, v in elf.plt.items() if k in WANT_PLT}
    print("  plt:", plt)
    got = {k: (hex(v) if v else None) for k, v in elf.got.items() if k in WANT_PLT}
    print("  got:", got)
    interp = elf.get_section_by_name(".interp")
    if interp:
        print("  interp:", interp.data().rstrip(b"\x00").decode(errors="replace"))
    ex = [s for s in elf.segments if s.header.p_flags & 1]
    print("  exec-segments:", [(hex(s.header.p_vaddr), hex(s.header.p_memsz)) for s in ex])


def table(brief: bool = False) -> None:
    """紧凑表格：题目 / 架构 / 关键保护 / 可利用的现成符号。"""
    rows = []
    for name, path in TARGETS.items():
        elf = ELF(path, checksec=False)
        cs = elf.checksec()
        if "Executable" in cs:
            nx = "exec-stack"
        elif "NX enabled" in cs:
            nx = "NX"
        else:
            nx = "NX off"
        canary = "canary" if "Canary found" in cs else "no-canary"
        pie = "PIE" if elf.pie else "no-PIE"
        relro = "Full" if "Full RELRO" in cs else ("Partial" if "Partial RELRO" in cs else "None")
        syms = []
        if not brief:
            for s in ("system", "gets", "puts", "buf2", "shell"):
                if s in elf.symbols:
                    syms.append(f"{s}={elf.symbols[s]:#x}")
        print(f"{name:14s} {elf.arch:6s} {nx:11s} {canary:9s} {pie:6s} RELRO={relro:7s} "
              f"{' '.join(syms)}")


def main() -> int:
    if "--table" in sys.argv:
        table(brief="--brief" in sys.argv)
        return 0
    only = sys.argv[1] if len(sys.argv) > 1 else None
    for name, path in TARGETS.items():
        if only and only not in name:
            continue
        dump(name, path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
