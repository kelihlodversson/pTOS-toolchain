# pTOS toolchain

Host-side C and C++ cross-compilers and SDKs for building pTOS applications
and kernels.
These packages run on your development computer; they do not install or run the
pTOS operating system.

## Getting started

<a id="install-the-sdk-with-apt-ubuntu-2404-amd64"></a>
<a id="install-the-sdk-with-apt-ubuntu-2404-and-2604-amd64"></a>

### Ubuntu 24.04 and 26.04 (amd64)

Add the signed APT source once:

```sh
curl -fsSL https://apt.ptos.dev/ptos-archive-keyring.gpg |
  sudo tee /usr/share/keyrings/ptos-archive-keyring.gpg >/dev/null
echo 'deb [arch=amd64 signed-by=/usr/share/keyrings/ptos-archive-keyring.gpg] https://apt.ptos.dev stable main' |
  sudo tee /etc/apt/sources.list.d/ptos.list
sudo apt update
```

Install all three target SDKs with the metapackage:

```sh
sudo apt install ptos-toolchain
```

For just one target, use `sudo apt install ptos-sdk-m68k`,
`sudo apt install ptos-sdk-arm`, or `sudo apt install ptos-sdk-x86-64`.
All three SDKs can coexist. Starting with the 1.1.0 split, you can install
`ptos-binutils-m68k` for tools such as `objdump`, or `ptos-gcc-m68k` for
freestanding C and C++ development. APT installs the matching Binutils with GCC.
Use the same component names with the suffix `arm` or `x86-64` for other targets.
Other Ubuntu/Debian hosts are not validated. See the
[host support matrix](packaging/README.md#host-support-and-runtime-compatibility).
The [direct GitHub Release installation](#debianubuntu-release-packages) remains
available if you have not configured APT.

### macOS (Homebrew)

Install Homebrew and Apple's Command Line Tools, then:

```sh
brew tap kelihlodversson/ptos-toolchain https://github.com/kelihlodversson/pTOS-toolchain.git
brew install kelihlodversson/ptos-toolchain/ptos-toolchain
```

The convenience formula installs the three existing SDK formulae through runtime
dependencies, using their published bottles on compatible hosts. Published bottles
currently cover Apple Silicon on macOS 26 (Tahoe), using `/opt/homebrew`; other
macOS/CPU combinations may build from source and are not established by those tests.
For individual targets, install `kelihlodversson/ptos-toolchain/ptos-m68k`,
`kelihlodversson/ptos-toolchain/ptos-arm`, or
`kelihlodversson/ptos-toolchain/ptos-x86_64` instead. See
[Homebrew maintenance](homebrew/README.md) for bottle compatibility and provenance.

### Check the installation

On either host, all-target installations provide:

```sh
m68k-unknown-ptos-prgelf-gcc -dumpmachine
arm-unknown-ptos-elf-gcc -dumpmachine
x86_64-unknown-ptos-elfx32-gcc -dumpmachine
```

Each prints its target prefix without `-gcc`. Continue with the
[hello-world compilation examples](#build-a-c-application),
[build-from-source instructions](#build), or
[pTOS kernel toolchain setup](#build-the-ptos-kernel).

## SDK targets

The default source recipes are GCC 16.2.0 and Binutils 2.45, together with libgcc,
pt/libc headers/libraries and startup objects. Downloaded sources are checked
with SHA256.

| Target | Default output | Additional mode |
| --- | --- | --- |
| `m68k-unknown-ptos-prgelf` | Big-endian ELF32, 68000 cdecl | `-mmintelf` for MiNT PRG+ELF, `-mfastcall` for register arguments |
| `arm-unknown-ptos-elf` | Little-endian ELF32, ARMv6K ARM state, AAPCS hard-float | `-march`, `-mcpu` and `-mfpu` for pTOS's newer ARM boards |
| `x86_64-unknown-ptos-elfx32` | Little-endian ELF32, `EM_X86_64` x32 (ILP32) | `-m64` for freestanding LP64, `ld -m i386pep` for the UEFI kernel image |

The `-mmintelf` option changes the linker emulation. Object files are ELF in
both modes, and `-mfastcall` selects its own compiler runtime and pt/libc
variant. GCC 12 supports the stack ABI only; `-mfastcall`
and its multilibs require GCC 13 or newer. Link together objects that agree on
the m68k calling convention.
The ordinary ELF mode also supports `-fPIC -shared` with a GOT and PLT.

## Debian/Ubuntu release packages

Publishing a GitHub release builds `amd64` host packages for all three targets.
Starting with Debian version 1.1.0, each `ptos-sdk-*` depends on the matching
`ptos-binutils-*`, `ptos-gcc-*` and `ptos-sysroot-*`. The optional `ptos-cxx-*`
package adds hosted C++20 to its matching SDK. Packages are built on Ubuntu
24.04 and installation-tested on Ubuntu 24.04 and 26.04 before being attached
to the release with `SHA256SUMS`. See the
[host support matrix](packaging/README.md#host-support-and-runtime-compatibility).

For direct installation, download the four m68k `.deb` files from the same
published split release and pass them to APT together. For version 1.1.0, use

```sh
sudo apt-get install ./ptos-sdk-m68k_1.1.0_amd64.deb \
  ./ptos-binutils-m68k_1.1.0_amd64.deb ./ptos-gcc-m68k_1.1.0_amd64.deb \
  ./ptos-sysroot-m68k_1.1.0_amd64.deb
```

For all targets, pass the 12 target packages and `ptos-toolchain` together.
Include the matching `ptos-cxx-*` files for hosted C++20. Releases before
1.1.0 ship each base SDK in one `.deb`.

The SDKs install under `/opt/ptos/<target-arch>` and expose their target-prefixed
commands in `/usr/bin`, so no PATH change is needed and all three can coexist.
Use the compiler prefixes shown below when building pTOS. The packages provide
the SDK; Make, Python and kconfiglib are still needed to build pTOS itself.
See [Debian packaging](packaging/README.md) for a pinned-release pTOS CI example,
release version rules and manual package builds.

## Build

The build needs Bash, GNU Make 4.3 or later, a host C/C++ compiler, the GMP,
MPFR and MPC development libraries, bison, flex, m4, Git, curl, patch, tar
with xz support, `sha256sum` or `shasum`, and Python 3 with `kconfiglib`.
Install `kconfiglib` in an active virtual environment if the host keeps its
Python environment managed.

```sh
python3 -m pip install kconfiglib
./build.sh all "$HOME/opt/ptos"
./tests/smoke.sh "$HOME/opt/ptos"
export PATH="$HOME/opt/ptos/bin:$PATH"
```

Pass `m68k`, `arm` or `x86_64` instead of `all` to build a single target.
Select GCC and Binutils independently; omitted versions (or `latest`) select
the newest entry. GCC 12 and newer are supported. List the available versions
without downloading or building anything:

```sh
./build.sh --list-versions
./build.sh m68k "$HOME/opt/ptos-gcc14" --gcc 14.4.0 --binutils 2.45
./build.sh all "$HOME/opt/ptos-gcc15" gcc --gcc 15.3.0
```

The optional third positional argument selects `binutils`, `gcc`, `sdk` or `cxx`.
Omitting it builds all stages supported by the selected GCC recipe. Install matching Binutils before running the
`gcc` stage alone. This stage installs both target-prefixed drivers, `gcc` and
`g++`, and libgcc. The `sdk` stage installs the C sysroot. With GCC 16.2.0
and its C SDK installed, `cxx` builds the target C++ headers and static libraries.
When upgrading an older build checkout, use a fresh work directory and rebuild
GCC and the C SDK before adding the hosted runtime.
Use separate installation prefixes to retain several SDKs.
Source and compiler build directories are separated by version. The download
cache is shared, including between versions.

`JOBS` controls Make parallelism. `PTOS_WORKDIR` selects the build directory,
and `PTOS_CACHE` selects the download cache. Use a fresh work directory when
changing the installation prefix, source recipe or host toolchain. When
upgrading from libcmini, rebuild the GCC and SDK stages together in a fresh
work directory so that the driver selects `libc.a` with `-lc`.
`versions.json` records the supported recipes; `versions.py` selects and lists
them. Run `python3 tests/test_versions.py` for the offline selection checks.
With the source archives already cached, run
`python3 tests/prepare_versions.py /path/to/downloads` to verify archive
checksums, patch application and pTOS source preparation for every supported
release and target. This checks source preparation; it does not compile the toolchains.

### CI coverage

The Build SDK workflow runs lightweight host/download checks and offline version
tests on explicit Ubuntu 24.04 and 26.04 runners. macOS checks run inside the compiler and Homebrew
jobs when those jobs are needed. Full compiler
builds for all three targets run when SDK inputs change, including build scripts,
version recipes, patches, sysroot files and SDK smoke tests. Homebrew-only,
Debian-packaging-only and documentation changes skip these compiler builds.
Changes to the build workflow or its path classifier, and unknown paths, default
to full builds. Manual dispatch always builds the requested GCC/Binutils pair.
Ubuntu builds use explicit 24.04 and 26.04 matrices, with one parallel job per target on each host. macOS uses one job that builds
and tests all three targets sequentially, freeing each target's build tree
after its tests to limit disk usage.

Homebrew changes build and test all three formulae and bottles sequentially in
one macOS job, including simultaneous installation checks. They use
the formulae's pinned SDK sources, so they do not replace compiler tests of the
current checkout. Releases build Debian packages and Homebrew bottles through
the release workflow without an additional plain SDK build matrix.

### Build directly on macOS

Install Apple's Command Line Tools (`xcode-select --install`) and the build
dependencies with Homebrew:

```sh
brew install make gmp mpfr libmpc python xz
python3 -m venv .work/venv
source .work/venv/bin/activate
python3 -m pip install kconfiglib
./build.sh all "$HOME/opt/ptos"
./tests/smoke.sh "$HOME/opt/ptos"
```

The build selects Homebrew's `gmake` (Apple's bundled Make is too old),
finds Homebrew's GMP/MPFR/MPC prefixes on both Apple Silicon and Intel,
uses the macOS system zlib, and supports Apple's tar and checksum tools.
Set `MAKE` to override the
GNU Make executable. The selected Make also builds pt/libc.

## Build a C application

```c
#include <stdio.h>

int main(void)
{
    puts("Hello from pTOS");
    return 0;
}
```

```sh
m68k-unknown-ptos-prgelf-gcc hello.c -o hello-m68k.elf
m68k-unknown-ptos-prgelf-gcc -mmintelf hello.c -o hello.tos
arm-unknown-ptos-elf-gcc hello.c -o hello-arm.elf
x86_64-unknown-ptos-elfx32-gcc hello.c -o hello-x32.elf
```

The driver supplies the target's pt/libc and startup object for regular
links. Native m68k and ARM executables keep relocations for pTOS's static
ELF loader. The ARM driver uses word relocations so absolute addresses stay
rebasable. x32 uses 4 KiB pages at the standard user image base. Keep the
relocation records on binaries that need rebasing. For your own startup and
linker script, use `-ffreestanding -nostdlib` and specify the layout directly.

On m68k, enable `CONF_WITH_ELF_LOADER` in the pTOS kernel to run plain ELF
programs. The `virt-m68k-cli-elf` configuration enables it.

## Compile freestanding C++

Source builds include `g++` for all three targets. Compile freestanding C++
and link with the matching `gcc` driver to use the SDK's startup and pt/libc.
Declare `main` with C linkage so the startup code can call it.

```cpp
template <typename T>
constexpr T square(T value) { return value * value; }

extern "C" int main()
{
    return square(3) == 9 ? 0 : 1;
}
```

```sh
m68k-unknown-ptos-prgelf-g++ -std=c++17 -ffreestanding -fno-exceptions -fno-rtti -c hello.cc -o hello.o
m68k-unknown-ptos-prgelf-gcc hello.o -o hello.elf
```

Shared libraries and dynamic executables use the corresponding pTOS
runtime linker and entry ABI. The interpreter paths and loader flags are
documented in [ELF shared libraries](https://github.com/kelihlodversson/pTOS/blob/master/doc/elf-shared.txt).

## Compile hosted C++20

The GCC 16.2.0 SDK builds static libstdc++, libsupc++ and libm for the default
native application ABI on each target. On Debian, install the matching optional
package. A hosted C++ package depends on the exact release version of its SDK.

| Target | Hosted application ABI | Native runtime test | Debian package |
| --- | --- | --- | --- |
| x86-64 | x32 ILP32 | UEFI PC | `ptos-cxx-x86-64` |
| ARM | ARMv6K, ARM state, AAPCS hard-float with VFP | Cortex-A7 `virt` | `ptos-cxx-arm` |
| m68k | Native ELF32, soft-float stack calling convention | MMU-enabled 68040 `virt` | `ptos-cxx-m68k` |

Use the default ABI flags for hosted programs. On m68k, the hosted library
uses 68020 instructions for its atomic operations. The x86-64 LP64 kernel and
m68k alternate multilibs, including fastcall and short-int, have their existing
freestanding support. Earlier GCC recipes also retain freestanding support.
Exception handling uses DWARF unwind tables on x32, ARM EHABI tables on ARM,
and GCC's setjmp/longjmp unwinder on m68k.

```sh
sudo apt install ptos-cxx-x86-64
x86_64-unknown-ptos-elfx32-g++ -std=c++20 tests/cxx20-probe.cc -o PROBE.TOS
```

Declare `extern "C" int main()` for the pt/libc entry point. The installed-SDK
probe exercises `std::string`, `std::span`, `std::vector`, narrow streams,
global initialization and destruction, and typed exception handling with
stack unwinding.

Hosted `g++` links use the pTOS ELF vector entry supported by EmuCON and
`Pexecve`. The C driver defaults to basepage startup. Use
`--ptos-elf-entry` when building a C program for vector entry, or
`--ptos-basepage-entry` for a C++ program launched with the legacy basepage
convention. Use `-mmintelf` to build an m68k PRG with basepage startup.

The runtime targets static ELF vector executables on a pTOS kernel with
managed threads and native TLS, such as the pTOS revision used in SDK CI.
`std::thread`, mutexes and condition variables use the pthread API in pt/libc.
`thread_local` uses the native ELF TLS ABI and runs destructors at thread exit.
`system_clock` uses realtime, while `steady_clock`, relative sleeps and
steady-clock waits use the monotonic clock. For m68k, the threaded runtime
requires the native MMU configuration on a 68040 or later.

`std::filesystem` accepts drive-qualified paths, drive-relative paths such as
`C:FILE.DAT`, and both `/` and `\` as directory separators. It uses wide
native file metadata and pt/libc directory enumeration. Name casing and
length, timestamp resolution, permissions, hard links and symbolic links
depend on the mounted filesystem. For example, FAT has no native hard links
or symbolic links and has coarse timestamps. Some POSIX operations still
depend on libc APIs such as permission changes and filesystem space queries.
The runtime uses the C locale. Wide locale facilities and full extended-precision
libm support are outside the current SDK. [pt/libc](https://github.com/kelihlodversson/pt-libc)

Run `tests/cxx-smoke.sh <prefix> <arch>` to check the installed headers and
ELF ABI. SDK CI boots pTOS under QEMU on all three targets and runs both
the baseline and runtime probes from the installed SDK. The runtime probe
checks mutex contention, notification and timed waits, TLS initialization
and destruction, clock changes, and filesystem operations on a writable
FAT disk.

## Build the pTOS kernel

Run these commands from a pTOS checkout with its submodules initialised.
Use separate checkouts or `make distclean` between configurations.

```sh
make virt-m68k-cli-elf_defconfig
make CROSS_COMPILE=m68k-unknown-ptos-prgelf- CROSSPREFIX=m68k-unknown-ptos-prgelf- BUILD_TOOLCHAIN_ELF=y

make virt-arm_defconfig
make CROSS_COMPILE=arm-unknown-ptos-elf- CROSSPREFIX=arm-unknown-ptos-elf-

make pc-x86_64_defconfig
make CROSS_COMPILE=x86_64-unknown-ptos-elfx32-
```

With the current pTOS Makefile, pass `LDSO_M68K_PREFIX=m68k-unknown-ptos-prgelf-`
to select this toolchain for m68k shared libraries as well. Select the ELF
EmuCON link with `BUILD_TOOLCHAIN_ELF=y` and the ELF test-harness link with
`TEST_LDFLAGS='-Wl,-q,-Ttext=0,-e,_start'`. The `relocprobe2-unpacked.tos`
fixture in the current pTOS test suite uses the MiNT linker script layout.
Add `-m m68kmintelf` to its direct `ld` invocation and keep its explicit
`--oformat=elf32-m68k`. For a PRG compatibility application, add `-mmintelf`
to the GCC link flags.

The x86-64 Makefile already selects `-m64 -mno-red-zone` for the kernel and
the `i386pep` linker emulation for its boot image. The driver selects a
dedicated no-red-zone LP64 `libgcc` for that build. Applications use x32.

## Verification

Run `bash tests/host.sh` to check host setup and rejection of failed or
corrupt downloads without building a compiler. GitHub Actions builds all
three SDKs on Linux and macOS and runs the smoke tests for each target.
For a manual run, open **Actions → Build SDK → Run workflow** and choose the
GCC and Binutils versions independently from the dropdowns. `latest` selects
the newest supported recipe. Push and pull-request builds use `latest` for
both components. All six OS/architecture combinations use the selected pair;
unsupported versions are rejected before dependency installation. Keep the
workflow's dropdown options in sync when adding recipes to `versions.json`.

The SDK smoke tests cover the three application ABIs, m68k PRG+ELF,
fastcall library selection and GOT/PLT relocations, and x86-64 LP64 and
EFI linking. The x32 shared-library test also checks stack permissions and
GNU RELRO against pTOS's runtime loader requirements.

The m68k copy-loop regression checks source auto-increment/decrement
dependencies at `-Os` and `-O2` for 68000, 68020 and 68040, with each
available calling convention. Linux CI also runs the copies under
`qemu-m68k`. To run that check with an installed SDK:

```sh
python3 tests/m68k_auto_inc_dec.py m68k-unknown-ptos-prgelf-gcc --runner qemu-m68k
```

See the [copy-loop validation report](validation/m68k-auto-inc-dec.md) for
the GCC 16 backend fix and version coverage.

The m68k reload regression checks that an inline asm with an SImode and an
HImode input both equal to zero does not get a word-sized clear for its
longword input, using the same CPU, optimization and ABI matrix. Linux CI
also runs it under `qemu-m68k` with stale upper halves in every register:

```sh
python3 tests/m68k_reload_const_modes.py m68k-unknown-ptos-prgelf-gcc --runner qemu-m68k
```

See the [reload validation report](validation/m68k-reload-const-modes.md).

Runtime validation results and exact test settings are recorded in the
[GCC 12–15 report](validation/gcc-12-15.md) and
[GCC 16.2 report](validation/gcc-16.2.md), including QEMU regression tests
and Hatari ROM tests.

## Patches

The m68k fastcall and MiNT PRG+ELF support comes from
[Thorsten Otto's CrossMiNT](https://github.com/th-otto/crossmint). Upstream
patches are archived in this repository at a pinned revision and applied
directly from Git.

Local additions port the MiNT patches to GCC 12.5.0, 13.5.0, 14.4.0, 15.3.0
and 16.2.0. The GCC 16.2 port also fixes volatile MMIO access width and ROM
byte-access alignment. See [patches/README.md](patches/README.md) for patch
provenance, local changes and validation details.
