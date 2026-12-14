#!/usr/bin/env python3
"""Register the pTOS targets in the pinned GCC and Binutils releases.

The m68k patches selected by versions.json carry every m68k-only source
change. This script adds the ARM and x86-64 targets and the parts shared by
all three: config.sub, the common config.gcc block and the generated ptos.h.
"""

import argparse
from pathlib import Path
import subprocess


def replace(root, path, original, replacement):
    file = root / path
    source = file.read_text()
    if source.count(original) != 1:
        raise ValueError(f"{file}: expected one occurrence of {original!r}")
    file.write_text(source.replace(original, replacement))


def add_target_names(root):
    # Keep these four-part names intact. The last component is the pTOS ABI.
    marker = "# Split fields of configuration type\n"
    replace(root, "config.sub", marker, """case $1 in
    m68k-*-ptos-prgelf | arm-*-ptos-elf | x86_64-*-ptos-elfx32)
        echo "$1"
        exit ;;
esac

""" + marker)


def prepare_binutils(root, arch):
    # The m68k target registration is part of each m68k patch in patches/.
    if arch == "m68k":
        return
    if arch == "arm":
        replace(root, "bfd/config.bfd", "  arm-*-elf | arm*-*-freebsd*",
                "  arm-*-ptos-elf | arm-*-elf | arm*-*-freebsd*")
        replace(root, "gas/configure.tgt", "  arm-*-eabi* | arm-*-rtems*",
                "  arm-*-ptos-elf | arm-*-eabi* | arm-*-rtems*")
        replace(root, "ld/configure.tgt", "arm-*-elf | arm*-*-eabi*",
                "arm-*-ptos-elf | arm-*-elf | arm*-*-eabi*")
    else:
        replace(root, "bfd/config.bfd", "  x86_64-*-elf* | x86_64-*-rtems*", """\
  x86_64-*-ptos-elfx32)
    targ_defvec=x86_64_elf32_vec
    targ_selvecs="x86_64_elf64_vec x86_64_pe_vec x86_64_pei_vec"
    want64=true
    ;;
  x86_64-*-elf* | x86_64-*-rtems*""")
        replace(root, "gas/configure.tgt", "  i386-*-elf*)\t", """\
  i386-*-ptos-elfx32)\t\t\tfmt=elf arch=x86_64:32 ;;
  i386-*-elf*)\t""")
        replace(root, "ld/configure.tgt", "x86_64-*-elf* | x86_64-*-rtems*", """\
x86_64-*-ptos-elfx32)\ttarg_emul=elf32_x86_64
\t\t\ttarg_extra_emuls="elf_x86_64 i386pep"
\t\t\ttarg_extra_ofiles="$targ_extra_ofiles deffilep.o pdb.o pep-dll-x86_64.o pe-dll.o"
\t\t\t;;
x86_64-*-elf* | x86_64-*-rtems*""")


def prepare_gcc(root, arch):
    if arch == "m68k":
        # The target registration, m68k/ptos.opt and the m68k backend fixes
        # are part of each m68k patch in patches/. Build the startup parts
        # used by the shared pTOS driver specs.
        replace(root, "libgcc/config.host", "m68k-*-ptos-prgelf | m68k-*-elf* | fido-*-elf)", """\
m68k-*-ptos-prgelf)
	tmake_file="$tmake_file m68k/t-floatlib"
	extra_parts="$extra_parts crtbegin.o crtend.o"
	;;
m68k-*-elf* | fido-*-elf)""")
        target_header = r"""
#undef SUBTARGET_OVERRIDE_OPTIONS
#define SUBTARGET_OVERRIDE_OPTIONS do { } while (0)

/* The MiNT ELF target uses the stack and floating-point ABI selected by
   the CPU flags. pTOS kernels pass -msoft-float explicitly. */
#define PTOS_RELOCATABLE_LINK "%{!mmintelf:-q " PTOS_TEXT_LAYOUT "} "
#undef LINK_SPEC
#define LINK_SPEC PTOS_LINK_MODE PTOS_APPLICATION_LINK \
  "%{mmintelf:%{shared|pie|static-pie:%e-mmintelf requires a static executable} " \
  "-m m68kmintelf}"
#undef STARTFILE_SPEC
#define STARTFILE_SPEC "%{!shared:%{mmintelf:ptos-crt0.o%s;:" PTOS_STARTFILE "} crtbegin.o%s}"
"""
    elif arch == "arm":
        marker = " # Avoid special cases that are not obsolete\n"
        replace(root, "gcc/config.gcc", marker, marker + "   arm-*-ptos-elf) ;;\n")
        for path, pattern, secondary in (
            ("gcc/config.gcc", "arm*-*-eabi* | arm*-*-symbianelf* | arm*-*-rtems* | arm*-*-fuchsia*)",
             "\tarm*-*-eabi*)\n\t  tm_file=\"$tm_file newlib-stdint.h\""),
            ("libgcc/config.host", "arm*-*-eabi* | arm*-*-symbianelf* | arm*-*-rtems*)",
             "\tarm*-*-eabi* | arm*-*-rtems*)"),
        ):
            replace(root, path, pattern, "arm-*-ptos-elf | " + pattern)
            replace(root, path, secondary, "\tarm-*-ptos-elf | " + secondary.lstrip())
        target_header = r"""
#define PTOS_RELOCATABLE_LINK "-q " PTOS_TEXT_LAYOUT " "
#undef LINK_SPEC
#define LINK_SPEC BPABI_LINK_SPEC " " PTOS_APPLICATION_LINK

/* The static ELF loader can rebase absolute words, not split MOVW/MOVT. */
#undef CC1_SPEC
#define CC1_SPEC "%{!mno-word-relocations:-mword-relocations}"
"""
    else:
        replace(root, "gcc/config.gcc", "x86_64-*-elf*)\n", """\
x86_64-*-ptos-elfx32)
    tm_file="${tm_file} i386/unix.h i386/att.h elfos.h newlib-stdint.h i386/i386elf.h i386/x86-64.h"
    tmake_file="${tmake_file} i386/t-ptos"
    ;;
x86_64-*-elf*)
""")
        replace(root, "libgcc/config.host", "x86_64-*-elf* | x86_64-*-rtems*)",
                "x86_64-*-ptos-elfx32 | x86_64-*-elf* | x86_64-*-rtems*)")
        replace(root, "libgcc/config.host", "case ${host} in\n\t  x86_64-*-rtems*)", """\
case ${host} in
	  x86_64-*-ptos-elfx32*)
	    extra_parts="$extra_parts crtbegin.o crtend.o"
	    ;;
	  x86_64-*-rtems*)""")
        (root / "gcc/config/i386/t-ptos").write_text("""\
MULTILIB_OPTIONS = m64/mx32 mno-red-zone
MULTILIB_DIRNAMES = 64 x32 no-red-zone
MULTILIB_REQUIRED = m64 m64/mno-red-zone
""")
        target_header = r"""
#undef MULTILIB_DEFAULTS
#define MULTILIB_DEFAULTS { "mx32" }
#undef SUBTARGET_DRIVER_SELF_SPECS
#define SUBTARGET_DRIVER_SELF_SPECS \
  "%{m16|m32:%eUse -mx32 for pTOS applications or -m64 for the kernel}"

#define PTOS_RELOCATABLE_LINK "%{!m64:-q -z max-page-size=4096 -z noseparate-code} "
#undef LINK_SPEC
#define LINK_SPEC PTOS_LINK_MODE PTOS_APPLICATION_LINK "%{m64:-m elf_x86_64}"

/* The SDK provides the ILP32 user ABI. LP64 is for freestanding kernels. */
#undef STARTFILE_SPEC
#define STARTFILE_SPEC "%{!shared:%{m64:%eUse -nostdlib for the LP64 kernel;:" PTOS_STARTFILE " crtbegin.o%s}}"
#undef LIB_SPEC
#define LIB_SPEC "%{!m64:-lc}"
"""

    common_config = """\
case ${target} in
*-*-ptos-*)
    tm_file="${tm_file} ptos.h"
    extra_options="${extra_options} ptos.opt"
    gas=yes
    gnu_ld=yes
    gcc_cv_initfini_array=yes
    use_gcc_stdint=provide
    # Build libgcc before installing the pTOS C library in the sysroot.
    inhibit_libc=true
    ;;
esac

"""
    marker = "case ${target} in\ni[34567]86-*-linux* | x86_64-*-linux*)\n"
    replace(root, "gcc/config.gcc", marker, common_config + marker)
    (root / "gcc/config/ptos.opt").write_text("""\
; pTOS linker entry options.

-ptos-elf-entry
Driver RejectNegative Negative(-ptos-basepage-entry)
Select the standard pTOS ELF vector startup.

-ptos-basepage-entry
Driver RejectNegative Negative(-ptos-elf-entry)
Select the legacy pTOS basepage startup.

""")
    (root / "gcc/config/ptos.opt.urls").touch()
    (root / "gcc/config/ptos.h").write_text(r"""
/* GCC driver settings for the pTOS C SDK. */
#undef TARGET_OS_CPP_BUILTINS
#define TARGET_OS_CPP_BUILTINS() \
  do { builtin_define ("__ptos__"); \
       builtin_define ("__GCC_HAVE_INITFINI_ARRAY_SUPPORT"); } while (0)

/* pt/libc walks the ELF arrays directly. */
#undef INIT_SECTION_ASM_OP
#undef FINI_SECTION_ASM_OP

/* When a caller supplies its own link or startup, leave its layout alone. */
#define PTOS_APPLICATION_LINK \
  "%{!nostdlib:%{!nostartfiles:%{!shared:%{!r:%{!pie:%{!static-pie:" \
  "%{!T*:-static " PTOS_RELOCATABLE_LINK "} %{!e*:-e _start}}}}}}} "
#define PTOS_LINK_MODE "%{static:-static} %{shared:-shared} %{rdynamic:-export-dynamic} "
/* Leave room before .text for the standard startup's ELF note. */
#define PTOS_TEXT_LAYOUT "%{-ptos-elf-entry:-Ttext-segment=0x400000;:-Ttext=0}"

#undef STARTFILE_PREFIX_SPEC
#define STARTFILE_PREFIX_SPEC "/lib/"
#define PTOS_STARTFILE "%{-ptos-basepage-entry|!-ptos-elf-entry:ptos-crt0.o%s;:ptos-elfcrt0.o%s}"
#undef STARTFILE_SPEC
#define STARTFILE_SPEC "%{!shared:" PTOS_STARTFILE " crtbegin.o%s}"
#undef ENDFILE_SPEC
#define ENDFILE_SPEC "%{!shared:crtend.o%s}"
#undef LIB_SPEC
#define LIB_SPEC "-lc"
""".lstrip() + target_header)


def prepare_libstdcxx(root):
    driver = "gcc/cp/g++spec.cc"
    replace(root, driver, "  int library = 0;\n", "  int library = 0;\n  bool explicit_ptos_entry = false;\n")
    replace(root, driver, "\tcase OPT_static_libstdc__:\n", """\
	case OPT__ptos_elf_entry:
	case OPT__ptos_basepage_entry:
	  explicit_ptos_entry = true;
	  break;

	case OPT_static_libstdc__:
""")
    replace(root, driver, "  new_decoded_options = XNEWVEC", """\
  bool default_ptos_entry = library > 0 && !explicit_ptos_entry;
  num_args += default_ptos_entry;
  new_decoded_options = XNEWVEC""")
    replace(root, driver, "  /* Add `-lstdc++' if we haven't already done so.  */", """\
  if (default_ptos_entry)
    generate_option (OPT__ptos_elf_entry, NULL, 1, CL_DRIVER,
		     &new_decoded_options[j++]);

  /* Add `-lstdc++' if we haven't already done so.  */""")
    # Use the generic port with the pt/libc headers and archives.
    for path in ("crossconfig.m4", "configure"):
        replace(root, f"libstdc++-v3/{path}", "  *-fuchsia*)\n    SECTION_FLAGS=",
                "  *-ptos-* | *-fuchsia*)\n    SECTION_FLAGS=")
    # 68000 emits calls to legacy __sync helpers for atomic word updates.
    # They are no more suitable here than out-of-line __atomic calls.
    for path in ("acinclude.m4", "configure"):
        replace(root, f"libstdc++-v3/{path}", "grep __atomic_ conftest.s",
                "grep -E '__atomic_|__sync_' conftest.s")
    replace(root, "libstdc++-v3/src/filesystem/dir-common.h",
            "#if ! defined O_CLOEXEC && defined FD_CLOEXEC\n",
            "#if ! defined O_CLOEXEC && defined FD_CLOEXEC && !defined __ptos__\n")
    debugging = "libstdc++-v3/src/c++26/debugging.cc"
    replace(root, debugging, "#include <csignal> // std::raise\n",
            "#if __has_include(<signal.h>)\n#include <csignal> // std::raise\n#endif\n")
    replace(root, debugging, """\
  if (__gnu_cxx::debugger_signal_for_breakpoint > 0)
    std::raise(__gnu_cxx::debugger_signal_for_breakpoint);
""", """\
#if __has_include(<signal.h>)
  if (__gnu_cxx::debugger_signal_for_breakpoint > 0)
    std::raise(__gnu_cxx::debugger_signal_for_breakpoint);
#endif
""")
    # The pinned source's C++23 rvalue overload requires a ref-qualified
    # lvalue overload. Earlier standards retain the original declaration.
    replace(root, "libstdc++-v3/include/bits/basic_string.h",
            "      substr(size_type __pos = 0, size_type __n = npos) const\n",
            """\
      substr(size_type __pos = 0, size_type __n = npos) const
#if __cplusplus >= 202302L
      &
#endif
""")
    for header, functions in (
        ("stdlib", ("system",)),
        ("stdio", ("tmpfile", "tmpnam")),
        ("time", ("asctime", "ctime")),
    ):
        for function in functions:
            for path, declaration in (
                (f"c_global/c{header}", f"  using ::{function};\n"),
                (f"c_compatibility/{header}.h", f"using std::{function};\n"),
            ):
                replace(root, f"libstdc++-v3/include/{path}", declaration,
                        "#ifndef __ptos__\n" + declaration + "#endif\n")


def prepare_m68k_hosted_driver(root):
    # Select the hosted CPU before GCC chooses assembler flags and multilibs.
    driver = "gcc/cp/g++spec.cc"
    replace(root, driver, "  bool explicit_ptos_entry = false;\n", """\
  bool explicit_ptos_entry = false;
  bool freestanding = false;
  bool legacy = false;
  bool explicit_cpu = false;
  bool explicit_float = false;
""")
    replace(root, driver, "\tcase OPT__ptos_basepage_entry:\n", """\
	case OPT__ptos_basepage_entry:
	  legacy |= decoded_options[i].opt_index == OPT__ptos_basepage_entry;
""")
    replace(root, driver, "\tcase OPT_static_libstdc__:\n", """\
	case OPT_ffreestanding:
	  freestanding = decoded_options[i].value != 0;
	  break;

	case OPT_fhosted:
	  freestanding = decoded_options[i].value == 0;
	  break;

	case OPT_mmintelf:
	  legacy = true;
	  break;

	case OPT_mcpu_:
	case OPT_march_:
	case OPT_m68020_40:
	case OPT_m68020_60:
	  explicit_cpu = true;
	  break;

	case OPT_m68881:
	case OPT_mhard_float:
	case OPT_msoft_float:
	  explicit_float = true;
	  break;

	case OPT_static_libstdc__:
""")
    replace(root, driver, "  num_args += default_ptos_entry;\n", """\
  bool default_ptos_cpu = !freestanding && !legacy && !explicit_cpu;
  bool default_ptos_float = default_ptos_cpu && !explicit_float;
  num_args += default_ptos_entry + default_ptos_cpu + default_ptos_float;
""")
    replace(root, driver, "  new_decoded_options[j++] = decoded_options[i++];\n", """\
  new_decoded_options[j++] = decoded_options[i++];
  if (default_ptos_cpu)
    generate_option (OPT_mcpu_, "68020", 1, CL_DRIVER | CL_TARGET,
\t\t     &new_decoded_options[j++]);
  if (default_ptos_float)
    generate_option (OPT_msoft_float, NULL, 1, CL_DRIVER | CL_TARGET,
\t\t     &new_decoded_options[j++]);
""")


def prepare_gthreads(root):
    # GCC otherwise omits thread-local destructor registration. Keep the
    # freestanding default and honor an explicit -fno-use-cxa-atexit.
    replace(root, "gcc/gcc.cc", '#define CC1PLUS_SPEC ""',
            '#define CC1PLUS_SPEC "%{!ffreestanding:%{!fuse-cxa-atexit:'
            '%{!fno-use-cxa-atexit:-fuse-cxa-atexit}}}"')

    # pt/libc supplies these pthread functions in its static libc archive.
    # Do not let weak references suppress extraction from that archive.
    path = "libgcc/gthr-posix.h"
    replace(root, path, "#include <pthread.h>\n", """\
#ifdef __ptos__
/* tsystem.h defines abort() for libgcc's inhibit_libc build. */
# pragma push_macro("abort")
# undef abort
#endif
#include <pthread.h>
#ifdef __ptos__
# include <sched.h>
# undef GTHREAD_USE_WEAK
# define GTHREAD_USE_WEAK 0
#endif
""")
    replace(root, path, "#ifdef __has_attribute\n", """\
#ifdef __ptos__
# pragma pop_macro("abort")
#endif

#ifdef __has_attribute
""")
    replace(root, path, "#ifndef __BIONIC__\n__gthrw(pthread_cancel)",
            "#if !defined(__BIONIC__) && !defined(__ptos__)\n__gthrw(pthread_cancel)")
    for line in ("typedef pthread_rwlock_t", "#define __GTHREAD_RWLOCK_INIT",
                 "__gthrw(pthread_rwlock_rdlock)", "__GTHREAD_INLINE int\n__gthread_rwlock_rdlock"):
        replace(root, path, "#ifndef __cplusplus\n" + line,
                "#if !defined(__cplusplus) && !defined(__ptos__)\n" + line)

    # LP64 on x86 is reserved for the freestanding kernel. ColdFire uses
    # the classic runtime. Their libgcc multilibs have no pthread ABI.
    replace(root, path, "#define __GTHREADS 1\n", """\
#if defined(__ptos__) && !defined(__cplusplus) && (defined(__LP64__) || defined(__mcoldfire__))
# include "gthr-single.h"
#else
#define __GTHREADS 1
""")
    replace(root, path, "#endif /* ! GCC_GTHR_POSIX_H */", """\
#endif /* hosted ILP32 ABI */
#endif /* ! GCC_GTHR_POSIX_H */""")

    # The pTOS CRT initializes native ELF TLS and pt/libc owns its exit list.
    for path in ("crossconfig.m4", "configure"):
        name = f"libstdc++-v3/{path}"
        marker = "  *-ptos-* | *-fuchsia*)\n"
        if path == "configure":
            defs = ("$as_echo '#define HAVE_TLS 1' >>confdefs.h\n"
                    "$as_echo '#define HAVE___CXA_THREAD_ATEXIT_IMPL 1' >>confdefs.h\n")
        else:
            defs = "    AC_DEFINE(HAVE_TLS)\n    AC_DEFINE(HAVE___CXA_THREAD_ATEXIT_IMPL)\n"
        replace(root, name, marker, "  *-ptos-*)\n"
                "    SECTION_FLAGS='-ffunction-sections -fdata-sections'\n"
                + ("    AC_SUBST(SECTION_FLAGS)\n" if path == "crossconfig.m4" else "")
                + defs + "    ;;\n\n  *-fuchsia*)\n")

    # The clock-lock probes normally link libpthread, while pTOS libc
    # provides both functions directly.
    for path in ("acinclude.m4", "configure"):
        file = root / "libstdc++-v3" / path
        source = file.read_text()
        marker = '  LIBS="$LIBS -lpthread"\n'
        if source.count(marker) != 3:
            raise ValueError(f"{file}: expected three pthread clock probes")
        file.write_text(source.replace(marker, """\
  case $target in
    *-ptos-*) ;;
    *) LIBS="$LIBS -lpthread" ;;
  esac
"""))


def prepare_arm_unwinder(root):
    # pTOS loads static applications by rebasing absolute relocation slots.
    # Use the executable's EHABI table directly, without the optional weak
    # shared-library lookup whose null address would also be rebased.
    path = "libgcc/unwind-arm-common.inc"
    replace(root, path, "  if (__gnu_Unwind_Find_exidx)\n",
            "#if !defined(__ptos__)\n  if (__gnu_Unwind_Find_exidx)\n")
    replace(root, path, "  else\n    {\n      eitp = &__exidx_start;\n",
            "  else\n#endif\n    {\n      eitp = &__exidx_start;\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("component", choices=("binutils", "gcc"))
    parser.add_argument("arch", choices=("m68k", "arm", "x86_64"))
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    add_target_names(args.source)
    if args.component == "binutils":
        prepare_binutils(args.source, args.arch)
    else:
        prepare_gcc(args.source, args.arch)
        if (args.source / "gcc/BASE-VER").read_text().strip() == "16.2.0":
            prepare_libstdcxx(args.source)
            prepare_gthreads(args.source)
            if args.arch == "m68k":
                prepare_m68k_hosted_driver(args.source)
            patch = Path(__file__).with_name("patches") / "gcc-16.2.0-ptos-filesystem.patch"
            with patch.open() as stream:
                subprocess.run(["patch", "-d", str(args.source), "-p1", "--batch", "--silent"],
                               stdin=stream, check=True)
            if args.arch == "arm":
                prepare_arm_unwinder(args.source)
            (args.source / ".ptos-posix").touch()


if __name__ == "__main__":
    main()
