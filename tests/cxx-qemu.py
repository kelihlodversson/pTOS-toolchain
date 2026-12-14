#!/usr/bin/env python3
"""Boot a pTOS kernel with a launcher that checks the hosted C++20 probe."""
import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time

TESTS = Path(__file__).resolve().parent
TARGETS = {
    "x86_64": "x86_64-unknown-ptos-elfx32",
    "arm": "arm-unknown-ptos-elf",
    "m68k": "m68k-unknown-ptos-prgelf",
}


def run(arch, prefix, kernel, disk_builder, work):
    stage = work / "stage"
    stage.mkdir()
    subprocess.run(["bash", TESTS / "cxx-smoke.sh", prefix, arch, stage / "PROBE.TOS"], check=True)
    driver = prefix / "bin" / TARGETS[arch]
    subprocess.run([f"{driver}-g++", "-std=c++20", TESTS / "cxx-runtime-probe.cc",
                    "-o", stage / "RUNTIME.TOS"], check=True)
    subprocess.run([prefix / "bin" / f"{TARGETS[arch]}-gcc", "--ptos-elf-entry", TESTS / "cxx-launcher.c",
                    "-o", stage / "EMUCON.TOS"], check=True)
    disk = work / "disk.img"
    qemu = [f"qemu-system-{arch}", "-nic", "none", "-display", "none", "-monitor", "none"]
    if arch == "x86_64":
        ovmf = Path(os.environ.get("OVMF_DIR", "/usr/share/OVMF"))
        vars_file = work / "vars.fd"
        shutil.copyfile(ovmf / "OVMF_VARS_4M.fd", vars_file)
        boot = stage / "EFI/BOOT"
        boot.mkdir(parents=True)
        shutil.copyfile(kernel, boot / "BOOTX64.EFI")
        qemu += ["-machine", "pc", "-cpu", "qemu64,+pdpe1gb", "-m", "256",
                 "-drive", f"if=pflash,format=raw,readonly=on,file={ovmf / 'OVMF_CODE_4M.fd'}",
                 "-drive", f"if=pflash,format=raw,file={vars_file}",
                 "-drive", f"format=raw,file={disk}"]
    else:
        machine, cpu = ("virt,highmem=off", "cortex-a7") if arch == "arm" else ("virt", "m68040")
        qemu += ["-machine", machine, "-cpu", cpu, "-m", "128", "-kernel", str(kernel),
                 "-global", "virtio-mmio.force-legacy=false",
                 "-drive", f"if=none,id=disk,format=raw,file={disk}",
                 "-device", "virtio-blk-device,drive=disk"]
    subprocess.run(["sh", disk_builder, disk, "33554432", *sorted(stage.iterdir())], check=True)

    serial = work / "serial.log"
    qemu += ["-serial", f"file:{serial}"]
    with (work / "qemu.log").open("w") as qemu_log, subprocess.Popen(
            qemu, stdout=qemu_log, stderr=subprocess.STDOUT) as process:
        try:
            deadline = time.monotonic() + 120
            while time.monotonic() < deadline and process.poll() is None:
                boot_log = serial.read_text(errors="replace") if serial.exists() else ""
                if ("panic:" in boot_log or "process fault:" in boot_log or
                        (arch == "x86_64" and boot_log.count("EFI entry reached") > 1)):
                    break
                _, started, result = boot_log.partition("C++20 launcher: BEGIN")
                if started:
                    lines = result.rpartition("\n")[0].splitlines()
                    exits = [line for line in lines if line.startswith("C++20 launcher:")]
                    if ("C++20 launcher: baseline exit status 0" in exits
                            and "C++20 launcher: runtime exit status 0" in exits
                            and "C++20 global destructor ran" in lines
                            and "C++20 hosted runtime: PASS" in lines):
                        print(f"{arch}: QEMU verified the C++20 baseline, threads, TLS, clocks and filesystem")
                        return
                    if (any(line.startswith("C++20 hosted runtime: FAIL") for line in lines)
                            or len(exits) == 2):
                        break
                time.sleep(0.1)
            if serial.exists():
                boot_log = serial.read_text(errors="replace")
                print(boot_log[-8000:])
                addresses = sorted(set(re.findall(r"process fault:[^\n]*\bpc=(0x[0-9a-fA-F]+)", boot_log)))
                if addresses:
                    executable = "RUNTIME.TOS" if "C++20 launcher: baseline exit status 0" in boot_log else "PROBE.TOS"
                    subprocess.run([f"{driver}-addr2line", "-fCe", stage / executable, *addresses],
                                   check=False)
            raise RuntimeError(f"{arch}: hosted C++20 probe failed in QEMU\n"
                               + (work / "qemu.log").read_text(errors="replace")[-2000:])
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arch", choices=TARGETS)
    parser.add_argument("prefix", type=Path)
    parser.add_argument("kernel", type=Path)
    parser.add_argument("disk_builder", type=Path, help="pTOS tools/mkhdisk.sh")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="ptos-cxx-") as workdir:
        run(args.arch, args.prefix.resolve(), args.kernel.resolve(),
            args.disk_builder.resolve(), Path(workdir))
