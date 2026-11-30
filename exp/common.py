"""EX2A 公共工具。

只做三件事：
  1. 把仓库根目录、题目目录解析成绝对路径（脚本从任意 cwd 运行都能工作）；
  2. 统一 32 位目标的启动方式（i386 ELF 由 binfmt_misc + qemu-i386 透明执行）；
  3. 统一“取证”方式：把 payload 发过去、执行一条证明命令、把真实输出打印出来，
     这样报告和演示视频里的结果都可以由脚本一键复现。
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

from pwn import ELF, context, process, sleep

ROOT = Path(__file__).resolve().parents[1]
CHAL = ROOT / "challenges"

context.update(arch="i386", os="linux")
context.log_level = "info"
context.encoding = "latin-1"

PROVE_CMD = "echo PWNED; id; echo EXIT_OK"


def load(relpath: str) -> ELF:
    """按仓库相对路径装载 ELF。"""
    elf = ELF(str(ROOT / relpath), checksec=False)
    if elf.bits == 32:
        context.arch = "i386"
    else:
        context.arch = elf.arch
    return elf


def launch(relpath: str, argv: list[str] | None = None, **kwargs) -> process:
    """启动目标进程，工作目录固定为仓库根目录。"""
    argv = argv or [str(ROOT / relpath)]
    kwargs.setdefault("cwd", str(ROOT))
    return process(argv, **kwargs)


def launch_with_libc(relpath: str, libc_path: str, ld_path: str, **kwargs) -> process:
    """用指定 ld.so + libc 启动目标（用于复现题目自带 glibc 2.23 的偏移）。"""
    rt = Path(tempfile.mkdtemp(prefix="ex2a-rt-"))
    (rt / "libc.so.6").symlink_to((ROOT / libc_path).resolve())
    return launch(
        relpath,
        argv=[str(ROOT / ld_path), "--library-path", str(rt), "./" + relpath],
        **kwargs,
    )


def prove(sh: process, cmd: str = PROVE_CMD, timeout: float = 3.0,
          delay: float = 0.5) -> str:
    """在拿到的 shell 里执行证明命令，打印真实输出后关闭连接。

    注意：题目里 setvbuf(stdin, …, 1, …) 是行缓冲，脚本若把 payload 和后续命令
    一次塞进管道，命令会被 stdio 提前吞进缓冲区，shell 起来后只能读到 EOF。
    所以这里先等目标把 gets 处理完再发命令。
    """
    sleep(delay)
    sh.sendline(cmd.encode())
    data = sh.recvrepeat(timeout)
    text = data.decode("utf-8", "replace")
    sys.stdout.write(text if text.endswith("\n") else text + "\n")
    sys.stdout.flush()
    sh.close()
    ok = "EXIT_OK" in text
    print(f"[{'✓' if ok else '✗'}] shell 取证{'成功' if ok else '失败'}")
    return text


def offset_to_ebp(elf: ELF, symbol: str = "main") -> int:
    """返回 main 中字符串缓冲区起点到 ebp 的距离（用于覆盖返回地址）。

    这里不做静态推断，直接给出各题实测值，调用处会显式断言。
    """
    raise NotImplementedError


def need(name: str, value, expected):
    """断言关键地址与课件一致，防止题目被换掉而脚本悄悄跑偏。"""
    if value != expected:
        raise SystemExit(f"[!] {name} = {value:#x}，与预期 {expected:#x} 不一致")
    return value


def which_qemu() -> str | None:
    for p in ("/usr/bin/qemu-i386", "/usr/bin/qemu-i386-static"):
        if os.path.exists(p):
            return p
    return None
