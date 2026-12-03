#!/usr/bin/env python3
"""极简 fork 服务器，代替 socat：每个连接 fork 一个子进程跑目标程序。

为什么要它：BROP 的每一步都要"打崩一个子进程、再来一次"，父进程必须活着。
镜像里没有 socat 时用这个脚本就够了：

    python3 env/brop_server.py ./brop 9999
"""
import os
import signal
import socket
import sys


def main() -> int:
    target = sys.argv[1] if len(sys.argv) > 1 else "./brop"
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 9999

    signal.signal(signal.SIGCHLD, signal.SIG_IGN)   # 自动回收子进程，避免僵尸进程堆积
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", port))
    srv.listen(64)
    print(f"[server] listening on {port}, exec {target}", flush=True)

    while True:
        conn, _ = srv.accept()
        pid = os.fork()
        if pid == 0:                      # 子进程：把 socket 接到 stdin/stdout/stderr
            srv.close()
            os.dup2(conn.fileno(), 0)
            os.dup2(conn.fileno(), 1)
            os.dup2(conn.fileno(), 2)
            conn.close()
            os.execv(target, [target])
            os._exit(127)
        conn.close()                      # 父进程继续 accept


if __name__ == "__main__":
    raise SystemExit(main())
