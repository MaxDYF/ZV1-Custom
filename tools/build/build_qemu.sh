#!/bin/sh
set -eu
cd "$(dirname "$0")/../.."
ROOT=$(pwd)
mkdir -p work
if [ ! -d work/qemu/.git ]; then git clone https://github.com/ma1co/qemu.git work/qemu; fi
cd work/qemu
git checkout --detach 1909382c0d3533051cead7fde70ca8e84807ee14
# Run only on a clean checkout. Never reset an existing user's modifications.
test -z "$(git status --porcelain)"
git apply "$ROOT/vendor/qemu/platform.patch"
cp "$ROOT/vendor/qemu/bionz.c" hw/arm/bionz.c
cp "$ROOT/vendor/qemu/zve10-gpe-init.h" hw/arm/zve10-gpe-init.h
git submodule update --init dtc
mkdir -p build
cd build
../configure --target-list=arm-softmmu --disable-werror --disable-docs --disable-gtk --disable-sdl --disable-vnc
make -j2
