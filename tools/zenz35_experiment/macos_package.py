#!/usr/bin/env python3
"""Stage checked macOS thin runtimes and verify the experimental Universal PKG."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET

from runtime import COMMIT, MODEL_NAME, MODEL_REV, MODEL_SHA, MODEL_URL, SOURCE

ARCHES = ("arm64", "x86_64")
WORKER_MARKER = b"--mozkey-zenz-dual-liveness-v1"
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
STAGE = REPO / "src/mac/installer/zenz_runtime"


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def command(*args, **kwargs):
    return subprocess.run([str(x) for x in args], check=True, timeout=90, **kwargs)


def output(*args):
    return command(*args, capture_output=True, text=True).stdout.strip()


def one(items, label):
    items = list(items)
    require(len(items) == 1, f"Expected exactly one {label}, got {items}")
    return items[0]


def arches(binary):
    return set(output("/usr/bin/lipo", "-archs", binary).split())


def verify_worker(binary, wanted):
    require(arches(binary) == set(wanted), f"Wrong architecture: {binary}")
    with tempfile.TemporaryDirectory(prefix="zenz35-slices-") as tmp:
        for arch in wanted:
            thin = Path(tmp) / arch
            if len(wanted) > 1:
                command("/usr/bin/lipo", "-thin", arch, binary, "-output", thin)
            else:
                thin = binary
            require(WORKER_MARKER in thin.read_bytes(), f"Worker guard marker missing: {arch}")
            build = output("/usr/bin/vtool", "-show-build", thin)
            minimum = [ln.split()[-1] for ln in build.splitlines()
                       if ln.strip().startswith("minos ")]
            if not minimum and "LC_VERSION_MIN_MACOSX" in build:
                minimum = [ln.split()[-1] for ln in build.splitlines()
                           if ln.strip().startswith("version ")]
            require(minimum in (["12.0"], ["12.0.0"]), f"Unexpected worker deployment target: {build}")
            dylibs = output("/usr/bin/otool", "-L", thin).splitlines()[1:]
            require(all(ln.strip().split()[0].startswith(("/usr/lib/", "/System/Library/"))
                        for ln in dylibs if ln.strip()), f"Non-system dylibs in {arch} worker")


def stage(thin_arm, thin_x86, model, commit):
    require(len(commit) == 40 and all(c in "0123456789abcdef" for c in commit),
            "Expected an exact source commit")
    model_out = STAGE / "models" / MODEL_NAME
    worker_out = STAGE / "llama-server"
    license_out = STAGE / "licenses/zenz35-llama.cpp-MIT.txt"
    contract_out = STAGE / "BUILD-CONTRACT.txt"
    require(not any(p.exists() or p.is_symlink() for p in
                    (model_out, worker_out, license_out, contract_out)),
            "Use a fresh, unstaged checkout (will not overwrite stable assets)")
    contract = {
        "format": "mozkey-zenz35-macos-experiment-v1",
        "mozkey_source": commit,
        "llama_cpp_repository": SOURCE,
        "llama_cpp_commit": COMMIT,
        "model": MODEL_NAME,
        "model_revision": MODEL_REV,
        "model_url": MODEL_URL,
        "model_sha256": MODEL_SHA,
        "model_license": "CC-BY-SA-4.0",
        "minimum_macos": "12.0",
        "thin_worker_sha256": {},
    }
    workers = []
    expected_wrapper = sha(HERE / "worker_entry.inc")
    for arch, root in zip(ARCHES, (thin_arm, thin_x86)):
        obj = json.loads((root / "SOURCE.json").read_text(encoding="utf-8"))
        worker = root / "llama-server"
        require(obj["llama_cpp_repository"] == SOURCE and obj["llama_cpp_commit"] == COMMIT
                and obj["worker_wrapper_sha256"] == expected_wrapper
                and obj["model_url"] == MODEL_URL and obj["model_sha256"] == MODEL_SHA
                and obj["model_license"] == "CC-BY-SA-4.0" and obj["cpu_only"] is True,
                f"Invalid {arch} source contract")
        require(sha(worker) == obj["llama_server_sha256"], f"Worker hash mismatch: {arch}")
        verify_worker(worker, [arch])
        contract["thin_worker_sha256"][arch] = sha(worker)
        workers.append(worker)
    require(sha(model) == MODEL_SHA, "Model SHA-256 mismatch")
    license_path = thin_arm / "llama.cpp-LICENSE"
    require(license_path.read_bytes() == (thin_x86 / "llama.cpp-LICENSE").read_bytes(),
            "Worker license disagreement")
    with tempfile.TemporaryDirectory(prefix="zenz35-universal-") as tmp:
        universal = Path(tmp) / "llama-server"
        command("/usr/bin/lipo", "-create", *workers, "-output", universal)
        verify_worker(universal, ARCHES)
        contract["universal_unsigned_sha256"] = sha(universal)
        contract["worker_license_sha256"] = sha(license_path)
        model_out.parent.mkdir(exist_ok=True)
        shutil.copyfile(model, model_out)
        shutil.copyfile(license_path, license_out)
        shutil.copyfile(universal, worker_out)
        worker_out.chmod(0o755)
        contract_out.write_text(json.dumps(contract, indent=2, sort_keys=True) + "\n",
                                encoding="utf-8")


def verify(pkg, probe, expected_commit, expected_sealed_hash, expected_preinstall, report):
    require(sha(pkg) == expected_sealed_hash, "Package hash differs from build job")
    with tempfile.TemporaryDirectory(prefix="zenz35-pkg-") as tmp:
        expanded = Path(tmp) / "expanded"
        command("/usr/sbin/pkgutil", "--expand-full", pkg, expanded)
        distribution = ET.parse(one(expanded.rglob("Distribution"), "distribution")).getroot()
        limits = {n.get("min") for n in distribution.findall(".//allowed-os-versions/os-version")}
        options = one(distribution.findall(".//options"), "distribution options")
        require("12.0" in limits and options.get("rootVolumeOnly") == "true"
                and set(options.get("hostArchitectures", "").split(",")) == set(ARCHES),
                "Unexpected install targets")
        component = ET.parse(one(expanded.rglob("PackageInfo"), "component package info")).getroot()
        require(component.get("identifier") == "org.mozc.pkg.JapaneseInput"
                and component.get("version") == "101.2.1", "Unexpected component identity or version")
        preinstall = one(expanded.rglob("preinstall"), "preinstall script")
        require(sha(preinstall) == expected_preinstall, "Packaged preinstall differs from build job")
        contents = one(expanded.rglob("Mozc.app"), "IME app") / "Contents"
        app_exec = contents / "MacOS/Mozc"
        runtime = contents / "Resources/ZenzRuntime"
        contract_path = runtime / "BUILD-CONTRACT.txt"
        contract = json.loads(contract_path.read_text(encoding="utf-8"))
        require(contract["format"] == "mozkey-zenz35-macos-experiment-v1"
                and contract["mozkey_source"] == expected_commit
                and contract["llama_cpp_repository"] == SOURCE
                and contract["llama_cpp_commit"] == COMMIT
                and contract["model_revision"] == MODEL_REV
                and contract["model_url"] == MODEL_URL and contract["model_sha256"] == MODEL_SHA,
                "Wrong bundled experiment contract")
        model = runtime / "models" / MODEL_NAME
        require(sha(model) == MODEL_SHA, "Wrong bundled experimental GGUF")
        require(list((runtime / "models").glob("*.gguf")) == [model], "Unexpected model in PKG")
        notice = runtime / "licenses/zenz-v3.5-xsmall-gguf.txt"
        require(sha(notice) == sha(STAGE / "licenses/zenz-v3.5-xsmall-gguf.txt"), "Wrong model attribution")
        license_path = runtime / "licenses/zenz35-llama.cpp-MIT.txt"
        require(sha(license_path) == contract["worker_license_sha256"], "Wrong llama.cpp license")
        scorer, guard, worker = [runtime / name for name in
                                 ("mozc_zenz_scorer", "mozc_zenz_guard", "llama-server")]
        verify_worker(worker, ARCHES)
        for binary in (app_exec, scorer, guard):
            require(arches(binary) == set(ARCHES), f"Not Universal: {binary}")
        for binary in (scorer, guard, worker):
            command("/usr/bin/codesign", "--verify", "--strict", binary)
        command("/usr/bin/codesign", "--verify", "--deep", "--strict", contents.parent)
        # Fresh hosted runner only. Never install or touch an existing IME.
        command(probe, "--assert-unavailable")
        with tempfile.TemporaryFile() as log:
            proc = subprocess.Popen([scorer], stdout=log, stderr=log)
            try:
                command("/usr/bin/python3", REPO / "tools/macos_offline_socket_audit.py",
                        "--scorer-pid", proc.pid, "--report", report, "--", probe, "--request")
            except BaseException:
                log.seek(0)
                print(log.read().decode(errors="replace")[-12000:])
                raise
            finally:
                if proc.poll() is None:
                    proc.terminate()
                    try:
                        proc.wait(timeout=8)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.wait()
        command(probe, "--assert-unavailable")
        print(f"PACKAGED_EXPERIMENTAL_SCORER=PASS ({os.uname().machine})")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="mode", required=True)
    sp = sub.add_parser("stage")
    for n in ("thin_arm", "thin_x86", "model"):
        sp.add_argument(n, type=Path)
    sp.add_argument("commit")
    vp = sub.add_parser("verify")
    for n in ("pkg", "probe"):
        vp.add_argument(n, type=Path)
    for n in ("expected_commit", "expected_sealed_hash", "expected_preinstall"):
        vp.add_argument(n)
    vp.add_argument("report", type=Path)
    args = vars(ap.parse_args())
    mode = args.pop("mode")
    (stage if mode == "stage" else verify)(**args)


if __name__ == "__main__":
    main()
