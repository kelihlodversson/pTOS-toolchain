#!/usr/bin/env bash
set -euo pipefail

arch=$1 target=$2 prefix=$3 work=$4 jobs=$5 gcc_version=$6 math_archive=$7
project=$(cd -- "$(dirname -- "$0")" && pwd)
source "$project/host.sh"
gcc_source="$work/$arch/gcc-$gcc_version-src"
build="$work/$arch/cxx-$gcc_version-posix"
target_flags='-O2 -g0 -fno-pie -ffunction-sections -fdata-sections'
if [[ $arch == m68k ]]; then
    # The native runtime requires CAS. Keep the stack and soft-float ABI.
    build+=-m68020
    target_flags+=' -m68020 -msoft-float'
fi
math_source="$build/newlib"
math_build="$build/math"
cxx_build="$build/libstdcxx"
sysroot="$prefix/$target/sysroot"
tools="$prefix/bin/$target"

if [[ $("$tools-g++" -dumpfullversion) != "$gcc_version" || ! -f $sysroot/include/stdio.h ]]; then
    echo "Install the matching GCC and C SDK before building the hosted C++ component" >&2
    exit 1
fi
if ! "$tools-g++" -v 2>&1 | grep -Fxq 'Thread model: posix'; then
    echo "Rebuild the GCC stage to install the POSIX threading SDK" >&2
    exit 1
fi

# Only build Newlib's math archive. pt/libc supplies libc, errno and startup.
# Upstream's x86-64 long double layout uses 64-bit bitfields even on x32.
if [[ ! -d $math_source ]]; then
    mkdir -p "$build"
    staging=$(mktemp -d "$build/newlib.XXXXXX")
    trap 'rm -rf -- "$staging"' EXIT
    tar -xf "$math_archive" -C "$staging" --strip-components=1
    python3 - "$staging" "$arch" <<'PY'
from pathlib import Path
import re
import sys

newlib = Path(sys.argv[1]) / "newlib"
header = newlib / "libc/machine/x86_64/machine/_fpmath.h"
source = header.read_text()
header.write_text(source.replace("unsigned long\t", "unsigned long long\t"))

# pt/libc has no Newlib reentrancy object. lgamma keeps signgam per thread.
header = newlib / "libc/include/sys/reent.h"
source = header.read_text()
header.write_text(source + """
#ifdef __ptos__
extern __thread int __ptos_signgam;
#undef _REENT_SIGNGAM
#define _REENT_SIGNGAM(ptr) __ptos_signgam
#endif
""")
signgam = newlib / "libm/math/signgam.c"
with signgam.open("a") as source:
    source.write("\n__thread int __ptos_signgam;\n")

if sys.argv[2] == "m68k":
    # Newlib has no m68k extended-precision transcendental backend.
    # The long double complex objects depend on those missing functions.
    makefile = newlib / "Makefile.in"
    source = makefile.read_text()
    extended = re.search(r"(?m)^(am__objects_\d+) = libm/complex/libm_a-cabsl\.", source)
    if extended is None:
        raise ValueError("Newlib's extended-precision complex objects were not found")
    makefile.write_text(source.replace(
        "libm_a_OBJECTS = $(am_libm_a_OBJECTS)",
        f"libm_a_OBJECTS = $(filter-out $({extended[1]}),$(am_libm_a_OBJECTS))"))
PY
    mv "$staging" "$math_source"
fi

case $arch in
    x86_64) math_host=x86_64-unknown-elf ;;
    arm) math_host=arm-unknown-eabi ;;
    m68k) math_host=m68k-unknown-elf ;;
esac
mkdir -p "$math_build/ptos-headers" "$cxx_build"
install -m 644 "$sysroot/include/errno.h" "$math_build/ptos-headers/errno.h"
(
    cd "$math_build"
    if [[ ! -f Makefile ]]; then
        CC="$tools-gcc" AR="$tools-ar" RANLIB="$tools-ranlib" \
            "$math_source/newlib/configure" --host="$math_host" --target="$math_host" \
            --disable-multilib --disable-newlib-multithread --disable-newlib-supplied-syscalls
    fi
    "$MAKE" -j "$jobs" CPPFLAGS="-I$math_build/ptos-headers -isystem $math_build/targ-include -isystem $math_source/newlib/libc/include" \
        CFLAGS="$target_flags" libm.a
)
# Adapt Newlib's public math declarations to pt/libc's C headers.
python3 - "$math_source/newlib/libc/include/math.h" "$sysroot/include/math.h" <<'PY'
from pathlib import Path
import sys

source = Path(sys.argv[1]).read_text()
source = source.replace("""#include <sys/reent.h>
#include <sys/cdefs.h>
#include <machine/ieeefp.h>
#include "_ansi.h"
""", "#include <features.h>\n")
source = source.replace("_BEGIN_STD_C", "__BEGIN_DECLS").replace("_END_STD_C", "__END_DECLS")
source = source.replace("__ISO_C_VISIBLE", "1999").replace("__MISC_VISIBLE", "1")
source = source.replace("__XSI_VISIBLE", "0").replace("__GNU_VISIBLE", "0").replace("__BSD_VISIBLE", "0")
source = source.replace("defined (_LDBL_EQ_DBL)",
                        "(__LDBL_MANT_DIG__ == __DBL_MANT_DIG__)")
source = source.replace("#include <machine/fastmath.h>\n", "")
Path(sys.argv[2]).write_text(source)
PY
# Put target archives where the SDK's default ABI can find them.
install -m 644 "$math_build/libm.a" "$sysroot/lib/libm.a"

# Configure libstdc++ after the C headers and archives exist. Use only the
# default multilib, leaving kernel and alternate C ABI builds independent.
(
    cd "$cxx_build"
    if [[ ! -f Makefile ]]; then
        build_host=$("$gcc_source/config.guess")
        # Standalone configure probes gthr.h from the GCC source tree, with
        # the selected gthread header normally supplied by a sibling build.
        install -d "$build/libgcc"
        install -m 644 "$gcc_source/libgcc/gthr-posix.h" "$build/libgcc/gthr-default.h"
        CC="$tools-gcc" CXX="$tools-g++ -nostdinc++ -nostdlib++" AR="$tools-ar" AS="$tools-as" \
            LD="$tools-ld" NM="$tools-nm" RANLIB="$tools-ranlib" \
            CFLAGS="$target_flags" CXXFLAGS="$target_flags" LIBS=-lm \
            "$gcc_source/libstdc++-v3/configure" \
            --build="$build_host" --host="$target" --target="$target" \
            --with-cross-host="$build_host" --prefix="$prefix" \
            --with-toolexeclibdir="$sysroot/lib" --disable-multilib \
            --disable-shared --disable-nls --enable-libstdcxx-threads --disable-wchar_t \
            --disable-libstdcxx-pch --disable-libstdcxx-backtrace \
            --disable-libstdcxx-filesystem-ts --enable-libstdcxx-time --enable-clocale=generic
    fi
    "$MAKE" -j "$jobs" MAKEINFO=true
    # Install only target headers and the static archives from the library.
    "$MAKE" -C include install
    "$MAKE" -C libsupc++ install-stdHEADERS install-bitsHEADERS
    install -m 644 src/.libs/libstdc++.a libsupc++/.libs/libsupc++.a "$sysroot/lib/"
)
install -d "$prefix/share/licenses/$target-cxx"
install -m 644 "$gcc_source/COPYING3" "$gcc_source/COPYING.RUNTIME" \
    "$math_source/COPYING.NEWLIB" "$prefix/share/licenses/$target-cxx/"
