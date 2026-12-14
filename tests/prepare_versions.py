#!/usr/bin/env python3
"""Check every source recipe without compiling (requires a populated download cache)."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import tempfile

PROJECT = Path(__file__).resolve().parents[1]
# Files prepare.py edits for the ARM and x86-64 targets and for all three.
# The m68k patches name the m68k-only files they change.
PREPARE_FILES = {
    "config.sub", "bfd/config.bfd", "gas/configure.tgt", "ld/configure.tgt",
    "gcc/BASE-VER", "gcc/config.gcc", "gcc/cp/g++spec.cc", "gcc/gcc.cc", "libgcc/config.host",
    "libgcc/gthr-posix.h", "libgcc/unwind-arm-common.inc", "libgcc/unwind-sjlj.c",
    "libstdc++-v3/configure", "libstdc++-v3/crossconfig.m4", "libstdc++-v3/acinclude.m4",
    "libstdc++-v3/src/filesystem/dir-common.h", "libstdc++-v3/src/c++26/debugging.cc",
    "libstdc++-v3/include/bits/basic_string.h", "libstdc++-v3/include/bits/fs_path.h",
    "libstdc++-v3/src/c++17/fs_path.cc", "libstdc++-v3/src/c++17/fs_ops.cc",
    "libstdc++-v3/src/filesystem/ops-common.h",
    *(f"libstdc++-v3/include/c_global/c{name}" for name in ("stdio", "stdlib", "time")),
    *(f"libstdc++-v3/include/c_compatibility/{name}.h" for name in ("stdio", "stdlib", "time")),
}
TARGETS = {
    "m68k": "m68k-unknown-ptos-prgelf",
    "arm": "arm-unknown-ptos-elf",
    "x86_64": "x86_64-unknown-ptos-elfx32",
}


def check(cache, component, recipe):
    archive = cache / recipe["url"].rsplit("/", 1)[-1]
    patch = PROJECT / recipe["patch"]
    with archive.open("rb") as stream:
        assert hashlib.file_digest(stream, "sha256").hexdigest() == recipe["sha256"], archive
    # Only extract files read by prepare.py or changed by the m68k patch.
    patch_text = patch.read_text()
    needed = PREPARE_FILES | set(re.findall(r"^--- a/(.*)$", patch_text, re.M))
    needed |= set(re.findall(r"^rename from (.*)$", patch_text, re.M))
    with tempfile.TemporaryDirectory() as scratch:
        base = Path(scratch) / "base"
        base.mkdir()
        with tarfile.open(archive) as source:
            for member in source:
                relative = member.name.partition("/")[2]
                if relative in needed and member.isfile():
                    path = base / relative
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(source.extractfile(member).read())
        for arch, target in TARGETS.items():
            root = Path(scratch) / arch
            shutil.copytree(base, root)
            if arch == "m68k":
                with patch.open() as stream:
                    subprocess.run(["patch", "-d", str(root), "-p1", "--batch", "--forward", "--silent"],
                                   stdin=stream, check=True)
            for directory in ("include", "gcc/config/m68k", "gcc/config/i386"):
                (root / directory).mkdir(parents=True, exist_ok=True)
            subprocess.run(["python3", str(PROJECT / "prepare.py"), component, arch, str(root)], check=True)
            canonical = subprocess.check_output(["sh", str(root / "config.sub"), target], text=True).strip()
            assert canonical == target, (recipe["version"], arch, canonical)
    print(f"{component} {recipe['version']}: source preparation passed", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    args = parser.parse_args()
    recipes = json.loads((PROJECT / "versions.json").read_text())
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [pool.submit(check, args.cache, component, recipe)
                   for component, entries in recipes.items() for recipe in entries]
        for future in futures:
            future.result()


if __name__ == "__main__":
    main()
