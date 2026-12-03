# EX2A lab image
#   userland : amd64 (runs through Rosetta on Apple Silicon)
#   targets  : i386 32-bit ELF, executed through qemu-i386 (binfmt_misc)
#   toolchain: gcc-multilib, gdb / gdb-multiarch, pwntools, ROPgadget, patchelf
FROM --platform=linux/amd64 ubuntu:22.04

ENV DEBIAN_FRONTEND=noninteractive \
    LANG=C.UTF-8 \
    TZ=Asia/Shanghai

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        build-essential \
        gcc-multilib \
        gdb \
        gdb-multiarch \
        binutils \
        file \
        patchelf \
        python3 \
        python3-pip \
        python3-dev \
        qemu-user \
        netcat-openbsd \
        socat \
        strace \
        xxd \
        vim \
        less \
        git \
        curl \
        ca-certificates \
    && rm -rf /var/lib/apt/lists/*

RUN python3 -m pip install --no-cache-dir --upgrade pip \
    && python3 -m pip install --no-cache-dir pwntools ROPgadget

WORKDIR /work
