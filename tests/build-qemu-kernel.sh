#!/usr/bin/env bash
# Configure the pinned pTOS checkout to load the smoke launcher as EmuCON.
set -euo pipefail

case ${1:?Expected SDK architecture} in
    x86_64) config=pc-x86_64; target=x86_64-unknown-ptos-elfx32 ;;
    arm) config=virt-arm-aspace; target=arm-unknown-ptos-elf ;;
    m68k) config=virt-m68k-aspace; target=m68k-unknown-ptos-prgelf ;;
    *) exit 2 ;;
esac
make "${config}_defconfig"
CONFIG_= python3 - <<'PY'
import kconfiglib

config = kconfiglib.Kconfig()
config.load_config()
for name in ("CONF_EXTERNAL_DESK", "CONF_WITH_X86_64_MEMTEST", "CONF_WITH_ELF_SHARED"):
    config.syms[name].set_value(0)
config.syms["CONF_WITH_CLI"].set_value(2)
if config.syms["CONF_WITH_CLI"].tri_value != 2:
    raise SystemExit("pTOS config must support an external EmuCON")
config.write_config()
PY
make -j"${JOBS:-3}" CROSS_COMPILE="$target-"
