#!/bin/sh
set -eu
cd "$(dirname "$0")/../.."
ROOT=$(pwd)
mkdir -p work
if [ ! -d work/qemu/.git ]; then
    git clone https://github.com/ma1co/qemu.git work/qemu
fi
cd work/qemu
STAMP_VAL=$(cat \
    "$ROOT/vendor/qemu/platform.patch" \
    "$ROOT/vendor/qemu/bionz.c" \
    "$ROOT/vendor/qemu/zve10-gpe-init.h" \
    "$ROOT/vendor/qemu/bionz_wdt_observe.c" \
    "$ROOT/vendor/qemu/a5_private_wdt.c" \
    "$ROOT/vendor/qemu/a5mp_private_wdt.c" \
    "$ROOT/vendor/qemu/sony_xdmac_diagnostic.c" \
    "$ROOT/vendor/qemu/zv1_gles_clock_config.c" \
    | sha256sum | cut -d' ' -f1)
if [ -f .git/zv1-patched ] && [ "$(cat .git/zv1-patched)" = "$STAMP_VAL" ]; then
    echo "QEMU source already patched for current vendor/qemu"
else
    git checkout --detach 1909382c0d3533051cead7fde70ca8e84807ee14
    # Run only on a clean checkout. Never reset an existing user's modifications.
    test -z "$(git status --porcelain)"
    git apply "$ROOT/vendor/qemu/platform.patch"
    cp "$ROOT/vendor/qemu/bionz.c" hw/arm/bionz.c
    cp "$ROOT/vendor/qemu/zve10-gpe-init.h" hw/arm/zve10-gpe-init.h
    cp "$ROOT/vendor/qemu/bionz_wdt_observe.c" hw/misc/bionz_wdt_observe.c
    cp "$ROOT/vendor/qemu/a5_private_wdt.c" hw/misc/a5_private_wdt.c
    cp "$ROOT/vendor/qemu/a5mp_private_wdt.c" hw/misc/a5mp_private_wdt.c
    cp "$ROOT/vendor/qemu/sony_xdmac_diagnostic.c" hw/misc/sony_xdmac_diagnostic.c
    cp "$ROOT/vendor/qemu/zv1_gles_clock_config.c" hw/misc/zv1_gles_clock_config.c
    printf '%s\n' 'obj-$(CONFIG_BIONZ) += bionz_wdt_observe.o a5_private_wdt.o a5mp_private_wdt.o sony_xdmac_diagnostic.o zv1_gles_clock_config.o' >> hw/misc/Makefile.objs
    printf '%s\n' "$STAMP_VAL" > .git/zv1-patched
fi
git submodule update --init dtc
./scripts/git-submodule.sh update ui/keycodemapdb tests/fp/berkeley-testfloat-3 tests/fp/berkeley-softfloat-3
PYTHON_BIN=$(command -v python3 || command -v python)
JOBS=$(nproc 2>/dev/null || echo 2)
mkdir -p build
cd build
../configure \
    --target-list=arm-softmmu \
    --python="$PYTHON_BIN" \
    --disable-containers \
    --disable-docs \
    --disable-gtk \
    --disable-sdl \
    --disable-vnc \
    --disable-tools \
    --disable-user \
    --disable-werror \
    --disable-git-update \
    --disable-capstone \
    --disable-slirp \
    --enable-fdt \
    --extra-ldflags=-lmad
make -j"$JOBS"
if [ -f arm-softmmu/qemu-system-arm.exe ]; then
    echo "Built: $ROOT/work/qemu/build/arm-softmmu/qemu-system-arm.exe"
else
    echo "Built: $ROOT/work/qemu/build/arm-softmmu/qemu-system-arm"
fi
