#!/usr/bin/env bash
set -euo pipefail

arch=$1 target=$2 prefix=$3 work=$4 jobs=$5
project=$(cd -- "$(dirname -- "$0")" && pwd)
source "$project/host.sh"
revision=e11e1260cf2766524e435d93f997cbe9c1aea25b
source="$work/$arch/pt-libc-$revision"
build="$work/$arch/pt-libc-hosted-build-$revision-${6:-default}"
sysroot="$prefix/$target/sysroot"
cc="$prefix/bin/$target-gcc"

# An sdk-only update also needs a driver built for the new archive name.
if [[ ${7:-} != headers ]]; then
    lib_spec=$("$cc" -dumpspecs | sed -n '/^\*lib:$/ { n; p; }')
    if [[ $lib_spec == *-lcmini* ]]; then
        echo "Rebuild the gcc stage in a fresh PTOS_WORKDIR before installing pt/libc." >&2
        exit 1
    fi
fi

if [[ ! -f $source/Makefile ]]; then
    staging=$(mktemp -d "$work/$arch/pt-libc.XXXXXX")
    trap 'rm -rf -- "$staging"' EXIT
    git -C "$staging" init -q
    git -C "$staging" fetch --depth=1 https://github.com/kelihlodversson/pt-libc.git "$revision"
    git -C "$staging" checkout -q --detach "$revision"
    mv -- "$staging" "$source"
fi

# Work on a copy so a preseeded or shared source remains pristine.
prepared="$build-source"
if [[ ! -d $prepared ]]; then
    staging=$(mktemp -d "$work/$arch/pt-libc-sdk.XXXXXX")
    trap 'rm -rf -- "$staging"' EXIT
    cp -R "$source/." "$staging"
    # The pinned atexit implementation is the only patched source with CRLF.
    tr -d '\r' < "$staging/sources/atexit.c" > "$staging/sources/atexit.c.lf"
    mv "$staging/sources/atexit.c.lf" "$staging/sources/atexit.c"
    patch --directory="$staging" -p1 --batch --forward --silent < "$project/patches/pt-libc-hosted-cxx.patch"
    install -m 644 "$project/sysroot/locale.h" "$project/sysroot/fcntl.h" "$staging/include/"
    mv -- "$staging" "$prepared"
fi
source="$prepared"

case $arch in
    m68k) config=mintelf_defconfig ;;
    arm) config=ptos_arm_defconfig ;;
    x86_64) config=ptos_x86_64_defconfig ;;
esac

make_pt_libc=("$MAKE" -C "$source" BUILDDIR="$build" CROSSPREFIX="$prefix/bin/$target-"
    'ARCH_CFLAGS=-fno-pie -fno-stack-protector -fno-asynchronous-unwind-tables -fno-unwind-tables')
"${make_pt_libc[@]}" "$config"
"${make_pt_libc[@]}" PREFIX_FOR_INCLUDE="$sysroot/include" install-include
if [[ ${7:-} == headers ]]; then
    exit 0
fi

# pt/libc only builds the user ABI on ARM and x86-64. The m68k startup
# and archives have to follow GCC's CPU/calling-convention multilib layout.
multilibs=$("$cc" -print-multi-lib)
archives=()
while IFS=';' read -r variant flags; do
    if [[ $arch != m68k && -n $flags ]]; then
        continue
    fi
    archives+=("$build/$variant/libc.a" "$build/$variant/libiiomini.a")
done <<< "$multilibs"
# The SDK ships static archives. Upstream's `libs` also builds shared DSOs.
"${make_pt_libc[@]}" -j "$jobs" "${archives[@]}" startups

while IFS=';' read -r variant flags; do
    if [[ $arch != m68k && -n $flags ]]; then
        continue
    fi
    library_dir="$sysroot/lib/$variant"
    install -d "$library_dir"
    install -m 644 "$build/$variant/libc.a" "$build/$variant/libiiomini.a" "$library_dir/"
    install -m 644 "$build/$variant/objs/crt0.o" "$library_dir/ptos-crt0.o"
    install -m 644 "$build/$variant/objs/minicrt0.o" "$library_dir/ptos-minicrt0.o"
    install -m 644 "$build/$variant/objs/elfcrt0.o" "$library_dir/ptos-elfcrt0.o"
done <<< "$multilibs"
