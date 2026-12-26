# Copyright 2026 Mozkey contributors
# SPDX-License-Identifier: BSD-3-Clause

"""Stage and inspect the pinned Nano and Medium development MSI on Windows x64."""

import argparse
import ctypes
import sys
from pathlib import Path
import shutil
import subprocess
import tempfile

import build_worker as mw
from fetch_models import model_inputs
from pack_medium import PACKED_SHA256
from stage_macos import digest, require

ROOT = mw.TOOLS.parents[1]
INSTALLER = ROOT / "src/win32/installer"
STAGE = INSTALLER / "mitsume"
ZROOT = INSTALLER / "zenz_runtime"
WORKER = "mozkey_mitsume_worker_direct_16.exe"
ZMODEL = "zenz-v3.2-small-Q5_K_M.gguf"
ZENZ_FILES = {
    "x64/llama-server.exe":
        "35b953c97f870cbd7426dc865783be36090f841c273ae779bd098e9f080f3735",
    f"models/{ZMODEL}":
        "29c223d4c23327b80fd13ebb5ab2555057a46317997d5da391584ffbef0db673",
}
FILE_IDS = {
    "Mitsumemozkey_mitsume_worker_exe_File": STAGE / WORKER,
    **{f"Mitsumenano_{name.replace('.', '_')}_File": STAGE / "nano" / name
       for name in mw.NANO_FILES},
    **{f"Mitsumemedium_{name.replace('.', '_')}_File": STAGE / "medium" / name
       for name in mw.MEDIUM_FILES},
    "MitsumeNoticesFile": STAGE / "licenses/Mitsume-notices.txt",
    "Mitsumelicenses_mitsume_LICENSE_txt_File": STAGE / "licenses/mitsume-LICENSE.txt",
    "Mitsumelicenses_ggml_LICENSE_txt_File": STAGE / "licenses/ggml-LICENSE.txt",
    "llama_server_exe": ZROOT / "x64/llama-server.exe",
    "zenz_v3_2_small_Q5_K_M_gguf": ZROOT / "models" / ZMODEL,
}


def stage():
    for relative, expected in ZENZ_FILES.items():
        require(digest(ZROOT / relative) == expected, f"Zenz asset differs: {relative}")
    require(not any((STAGE / n).exists() for n in (WORKER, "nano", "medium", "licenses")),
            "Use a clean checkout: Mitsume inputs already exist")
    with tempfile.TemporaryDirectory(prefix="mitsume-ci-") as tmp:
        work = Path(tmp).resolve()
        engine = work / "engine"
        git = ["git", "--no-replace-objects", "-C", str(engine)]
        subprocess.run(["git", "init", "-q", str(engine)], check=True)
        subprocess.run([*git, "fetch", "--no-tags", "--depth=1",
                        "https://github.com/sizumita/mitsume-engine.git", mw.ENGINE],
                       check=True)
        subprocess.run([*git, "checkout", "--detach", mw.ENGINE], check=True)
        subprocess.run([*git, "submodule", "update", "--init", "--depth", "1",
                        "--", "third_party/ggml"], check=True)
        ggml = subprocess.check_output(
            ["git", "-C", str(engine / "third_party/ggml"), "rev-parse", "HEAD"],
            text=True).strip()
        require(ggml == mw.GGML, "Unexpected GGML commit")
        subprocess.run(["cargo", "fetch", "--locked", "--target",
                        "x86_64-pc-windows-msvc"], cwd=engine, check=True)
        nano = work / "nano"
        medium = work / "medium-original"
        packed_medium = work / "medium"
        model_inputs(nano, "nano", curl="curl.exe")
        model_inputs(medium, "medium", curl="curl.exe")
        subprocess.run([sys.executable, str(mw.TOOLS / "build_worker.py"),
                        "--engine", str(engine), "--nano", str(nano),
                        "--medium", str(medium), "--packed-medium-out", str(packed_medium),
                        "--licenses", str(work / "licenses"),
                        "--output", str(work / WORKER)], check=True)
        STAGE.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(work / WORKER, STAGE / WORKER)
        shutil.copytree(nano, STAGE / "nano")
        shutil.copytree(packed_medium, STAGE / "medium")
        shutil.copytree(work / "licenses", STAGE / "licenses")


def verify(package):
    require(digest(STAGE / "medium/model.safetensors") == PACKED_SHA256,
            "Packaged Medium input differs from the reference quantized weights")
    # Read the File table directly; do not install or run MSI custom actions.
    msi = ctypes.WinDLL("msi.dll")
    handle = ctypes.c_uint
    output = ctypes.POINTER(handle)
    msi.MsiOpenDatabaseW.argtypes = [ctypes.c_wchar_p, ctypes.c_void_p, output]
    msi.MsiDatabaseOpenViewW.argtypes = [handle, ctypes.c_wchar_p, output]
    msi.MsiViewExecute.argtypes = [handle, handle]
    msi.MsiViewFetch.argtypes = [handle, output]
    msi.MsiRecordGetInteger.argtypes = [handle, ctypes.c_uint]
    msi.MsiCloseHandle.argtypes = [handle]

    def check(code):
        require(code == 0, f"Windows Installer API error {code}")

    db, view, row = handle(), handle(), handle()
    check(msi.MsiOpenDatabaseW(str(package.resolve()), None, ctypes.byref(db)))
    try:
        for key, path in FILE_IDS.items():
            check(msi.MsiDatabaseOpenViewW(
                db, f"SELECT `FileSize` FROM `File` WHERE `File` = '{key}'",
                ctypes.byref(view)))
            try:
                check(msi.MsiViewExecute(view, 0))
                check(msi.MsiViewFetch(view, ctypes.byref(row)))
                try:
                    require(msi.MsiRecordGetInteger(row, 1) == path.stat().st_size,
                            f"MSI asset size mismatch: {key}")
                finally:
                    msi.MsiCloseHandle(row)
            finally:
                msi.MsiCloseHandle(view)
    finally:
        msi.MsiCloseHandle(db)
    print(f"WINDOWS_MITSUME_MSI=PASS PackageSHA256={digest(package)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-msi", type=Path)
    args = parser.parse_args()
    if args.verify_msi:
        verify(args.verify_msi)
    else:
        stage()


if __name__ == "__main__":
    main()
