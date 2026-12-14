#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C

[[ $# -ge 2 && $# -le 3 ]] || { echo "Usage: $0 <install-prefix> <arch> [output]" >&2; exit 2; }
source_dir=$(cd -- "$(dirname -- "$0")" && pwd)
case $2 in
    x86_64) target=x86_64-unknown-ptos-elfx32; machine='Advanced Micro Devices X86-64'; endian=little ;;
    arm) target=arm-unknown-ptos-elf; machine=ARM; endian=little ;;
    m68k) target=m68k-unknown-ptos-prgelf; machine=MC68000; endian=big ;;
    *) exit 2 ;;
esac
driver="$1/bin/$target"
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
output=${3:-$work/probe.elf}
"$driver-g++" -std=c++20 "$source_dir/cxx20-probe.cc" -o "$output"
header=$("$driver-readelf" -h "$output")
grep -Eq 'Class: +ELF32' <<< "$header"
grep -Eq 'Type: +EXEC' <<< "$header"
grep -Eq "Machine: +$machine" <<< "$header"
grep -Eq "Data: .* $endian endian" <<< "$header"
notes=$("$driver-readelf" -n "$output")
grep -Fq '.note.ptos.entry' <<< "$notes"
segments=$("$driver-readelf" -l "$output")
if grep -Eq '^[[:space:]]+INTERP[[:space:]]' <<< "$segments"; then
    echo "$2: hosted C++20 probe unexpectedly needs a program interpreter" >&2
    exit 1
fi
if [[ $2 == arm ]]; then
    grep -Eq 'Version5 EABI, hard-float ABI' <<< "$header"
fi
echo "$2: linked hosted C++20 probe as native ELF32"
