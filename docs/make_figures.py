#!/usr/bin/env python3
"""生成报告插图（matplotlib，无需外部素材）。

产物写到 docs/figures/：
  fig1_stack.png      32 位栈帧与返回地址覆盖
  fig2_chain.png      ret2libc 的三条链（1/2/3）
  fig3_srop.png       SROP 三段式时序
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "figures"
OUT.mkdir(parents=True, exist_ok=True)

# macOS 自带中文字体
for f in ("PingFang SC", "Songti SC", "Heiti SC", "Arial Unicode MS"):
    if any(f.lower() in x.name.lower() for x in matplotlib.font_manager.fontManager.ttflist):
        plt.rcParams["font.family"] = f
        break
plt.rcParams["axes.unicode_minus"] = False

C_FILL = "#eef3fb"
C_EDGE = "#4a6fa5"
C_HI = "#ffe3e3"
C_HI_EDGE = "#c0392b"
C_TXT = "#1f2d3d"


def box(ax, x, y, w, h, text, color=C_FILL, edge=C_EDGE, fs=11, bold=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.05",
                                linewidth=1.4, facecolor=color, edgecolor=edge))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs,
            color=C_TXT, fontweight="bold" if bold else "normal")


def arrow(ax, xy1, xy2, text=None, color=C_EDGE):
    ax.add_patch(FancyArrowPatch(xy1, xy2, arrowstyle="-|>", mutation_scale=14,
                                 linewidth=1.4, color=color, shrinkA=2, shrinkB=2))
    if text:
        ax.text((xy1[0] + xy2[0]) / 2, (xy1[1] + xy2[1]) / 2 + 0.12, text,
                ha="center", fontsize=9, color=color)


def fig_stack():
    fig, ax = plt.subplots(figsize=(7.4, 4.3))
    ax.set_xlim(0, 10); ax.set_ylim(0, 6); ax.axis("off")

    # 低地址在下：buf -> saved ebp -> ret
    labels = [
        ("buf（100 字节）\ngets 写入起点", 2.4, C_FILL, C_EDGE),
        ("填充 0x6c 字节", 1.9, C_FILL, C_EDGE),
        ("saved ebp\n（4 字节）", 1.5, "#fdf6e3", "#b58900"),
        ("返回地址\n（4 字节）", 1.5, C_HI, C_HI_EDGE),
        ("上一栈帧", 1.5, "#f5f5f5", "#999999"),
    ]
    x = 0.4
    for text, w, fc, ec in labels:
        box(ax, x, 2.2, w, 1.0, text, fc, ec, fs=10)
        x += w + 0.12

    ax.annotate("", xy=(0.4, 1.72), xytext=(0.4 + 2.4 + 0.12 + 1.9 + 0.12 + 0.75, 1.72),
                arrowprops=dict(arrowstyle="<->", color="#c0392b", lw=1.6))
    ax.text(2.4, 1.38, "ebp - buf = 0x6c（gdb 实测）",
            ha="center", fontsize=10, color="#c0392b")

    ax.annotate("", xy=(0.4, 3.55), xytext=(0.4 + 2.4 + 0.12 + 1.9 + 0.12 + 1.5 + 0.12 + 1.5, 3.55),
                arrowprops=dict(arrowstyle="-|>", color="#27ae60", lw=1.8))
    ax.text(3.4, 3.72, "payload：0x6c 字节垃圾 + 4 字节目标地址", ha="center",
            fontsize=10, color="#27ae60")

    ax.text(0.4, 4.9, "低地址", fontsize=10, color="#666")
    ax.text(8.4, 4.9, "高地址", fontsize=10, color="#666")
    ax.annotate("", xy=(8.9, 4.62), xytext=(1.4, 4.62),
                arrowprops=dict(arrowstyle="-|>", color="#999", lw=1.2))
    fig.tight_layout()
    fig.savefig(OUT / "fig1_stack.png", dpi=200)
    plt.close(fig)


def fig_chain():
    fig, ax = plt.subplots(figsize=(7.6, 4.6))
    ax.set_xlim(0, 10); ax.set_ylim(0, 6.4); ax.axis("off")

    rows = [
        ("ret2libc1", ["填充 0x70", "system@plt\n0x8048460", "返回地址\n0xdeadbeef", "\"/bin/sh\"\n0x8048720"],
         "程序里同时有 system@plt 和 /bin/sh"),
        ("ret2libc2", ["填充 0x70", "gets@plt\n0x8048460", "pop ebx;ret\n0x804843d", "buf2\n0x804a080"],
         "再用 gets 写 \"/bin/sh\" 到 buf2，然后 system(buf2)"),
        ("ret2libc3", ["填充 0x70", "puts@plt\n0x8048460", "main\n0x8048618", "puts@got\n0x804a018"],
         "先泄漏 puts 真实地址 → 算 libc base → 第二阶段 system(\"/bin/sh\")"),
    ]
    y = 5.2
    for name, cells, note in rows:
        ax.text(0.15, y + 0.35, name, fontsize=10.5, fontweight="bold", color=C_TXT)
        x = 1.75
        for i, c in enumerate(cells):
            fc = C_HI if i == 0 else C_FILL
            box(ax, x, y, 1.85, 0.75, c, fc, C_EDGE if i else "#999", fs=8.5)
            if i:
                arrow(ax, (x - 0.12, y + 0.375), (x - 0.01, y + 0.375))
            x += 1.95
        ax.text(1.75, y - 0.35, note, fontsize=9, color="#555")
        y -= 1.85

    fig.tight_layout()
    fig.savefig(OUT / "fig2_chain.png", dpi=200)
    plt.close(fig)


def fig_srop():
    fig, ax = plt.subplots(figsize=(7.6, 4.4))
    ax.set_xlim(0, 10); ax.set_ylim(0, 6); ax.axis("off")

    steps = [
        ("① 泄漏栈地址", "read(0,rsp,0x400)\n改返回地址低字节\n→ write(1,rsp,0x400)", 0.4),
        ("② 第一个 sigcontext", "read(0, stack, 0x400)\nrax=0, rip=syscall\n→ 拿回栈上控制权", 3.4),
        ("③ 第二个 sigcontext", "execve(\"/bin/sh\",0,0)\nrax=59, rdi=stack+0x200", 6.4),
    ]
    for title, body, x in steps:
        ax.add_patch(FancyBboxPatch((x, 2.6), 2.7, 2.0,
                                    boxstyle="round,pad=0.03,rounding_size=0.08",
                                    facecolor=C_FILL, edgecolor=C_EDGE, linewidth=1.5))
        ax.text(x + 1.35, 4.2, title, ha="center", fontsize=10.5, fontweight="bold", color=C_TXT)
        ax.text(x + 1.35, 3.4, body, ha="center", fontsize=8.8, color="#333")
    for x in (3.15, 6.15):
        arrow(ax, (x, 3.6), (x + 0.2, 3.6))

    ax.text(5.0, 1.55, "每个 sigcontext 都是 304 字节；rt_sigreturn 一次装载 rax/rdi/rsi/rdx/rsp/rip",
            ha="center", fontsize=9.5, color="#c0392b")
    ax.text(5.0, 1.05, "rax=15 → 内核走 rt_sigreturn 分支（普通 ROP 拿不到的“万能 gadget”）",
            ha="center", fontsize=9.5, color="#555")
    fig.tight_layout()
    fig.savefig(OUT / "fig3_srop.png", dpi=200)
    plt.close(fig)


def trim(path: Path, pad: int = 12) -> None:
    """裁掉图片四周空白，避免报告里出现大片留白。"""
    from PIL import Image, ImageChops
    im = Image.open(path).convert("RGB")
    bg = Image.new("RGB", im.size, (255, 255, 255))
    bbox = ImageChops.difference(im, bg).getbbox()
    if bbox:
        x0, y0, x1, y1 = bbox
        im.crop((max(0, x0 - pad), max(0, y0 - pad),
                 min(im.width, x1 + pad), min(im.height, y1 + pad))).save(path)


if __name__ == "__main__":
    fig_stack()
    fig_chain()
    fig_srop()
    for p in OUT.glob("*.png"):
        trim(p)
    print("figures ->", OUT)
    for p in sorted(OUT.glob("*.png")):
        print(" ", p.name, p.stat().st_size)
    sys.exit(0)
