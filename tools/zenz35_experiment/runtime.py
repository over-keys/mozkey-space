#!/usr/bin/env python3
"""Build and exercise the pinned experimental Zenz runtime, without installing it."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

SOURCE = "https://github.com/azooKey/llama.cpp.git"
COMMIT = "1d50055985c521dde0d784f042b8fbc5fcd6958e"
MODEL_REV = "3f1dd14ab8e172e9be09ed02b9772678b9b5705a"
MODEL_URL = (
    "https://huggingface.co/Miwa-Keita/zenz-v3.5-xsmall-gguf/resolve/"
    f"{MODEL_REV}/ggml-model-Q8_0.gguf"
)
MODEL_NAME = "zenz-v3.5-xsmall-Q8_0.gguf"
MODEL_SHA = "47267b1158ef284d6b1229afd96c66ac6e1c520c41f73219792c49c9381df64b"
SERVER = "llama-server.exe" if os.name == "nt" else "llama-server"
ENTRY = "int main(int argc, char ** argv) {"
PROBES = [("テスト", None), ("キョウハイイテンキデス", "今日はいい天気です")]


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def run(*args: str, cwd: Path | None = None) -> None:
    subprocess.run(args, cwd=cwd, check=True)


def patch_entry(source: Path) -> None:
    path = source / "examples/server/server.cpp"
    text = path.read_text(encoding="utf-8")
    if text.count(ENTRY) != 1:
        raise ValueError("Pinned server entry point not found exactly once")
    wrapper = Path(__file__).with_name("worker_entry.inc").read_text(encoding="utf-8")
    path.write_text(
        text.replace(ENTRY, ENTRY.replace("int main(", "static int mozkey_hc4_server_main("))
        + "\n"
        + wrapper,
        encoding="utf-8",
    )


def patch_windows_arm64_fp16(source: Path) -> None:
    """ClangCL uses Clang's NEON intrinsics despite defining _MSC_VER."""
    # Both pinned headers declare the type. The CPU header also selects
    # the NEON vector initializer layout, which follows Clang, not MSVC.
    patches = (
        ("ggml/src/ggml-impl.h",
         "#if defined(_MSC_VER) || (defined(__CUDACC__) && __CUDACC_VER_MAJOR__ <= 11)",
         "#if (defined(_MSC_VER) && !defined(__clang__))"
         " || (defined(__CUDACC__) && __CUDACC_VER_MAJOR__ <= 11)",
         "\n        typedef uint16_t ggml_fp16_internal_t;"),
        ("ggml/src/ggml-cpu/ggml-cpu-impl.h",
         "#ifdef _MSC_VER", "#if defined(_MSC_VER) && !defined(__clang__)",
         "\n\ntypedef uint16_t ggml_fp16_internal_t;"),
    )
    updates = []
    for name, old, new, suffix in patches:
        path = source / name
        text = path.read_text(encoding="utf-8")
        anchor = old + suffix
        if text.count(anchor) != 1:
            raise ValueError(f"Pinned NEON FP16 typedef guard not found exactly once in {name}")
        updates.append((path, text.replace(anchor, new + suffix)))
    for path, text in updates:
        path.write_text(text, encoding="utf-8")


def build(output: Path, model: Path | None, jobs: int, arm64_clangcl: bool = False) -> None:
    if arm64_clangcl and os.name != "nt":
        raise ValueError("The Windows ARM64 ClangCL profile requires Windows")
    if output.exists():
        raise FileExistsError(f"Use a new scratch directory: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="zenz35-", dir=output.parent) as temp:
        root = Path(temp)
        source, build_dir, stage = root / "source", root / "build", root / "stage"
        model_path = stage / "models" / MODEL_NAME
        model_path.parent.mkdir(parents=True)
        if model is None:
            with urllib.request.urlopen(MODEL_URL, timeout=90) as src, model_path.open("wb") as dst:
                shutil.copyfileobj(src, dst)
        else:
            shutil.copyfile(model, model_path)
        if sha256(model_path) != MODEL_SHA:
            raise ValueError("Model SHA-256 mismatch")

        source.mkdir()
        run("git", "init", "--quiet", cwd=source)
        run("git", "fetch", "--depth=1", SOURCE, COMMIT, cwd=source)
        run("git", "checkout", "--quiet", "--detach", "FETCH_HEAD", cwd=source)
        actual = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=source, text=True)
        if actual.strip() != COMMIT:
            raise ValueError("Unexpected llama.cpp commit")
        patch_entry(source)
        if arm64_clangcl:
            patch_windows_arm64_fp16(source)
        generator_args = (
            ["-G", "Visual Studio 18 2026", "-A", "ARM64", "-T", "ClangCL",
             "-DGGML_CPU_ARM_ARCH=armv8-a"]
            if arm64_clangcl else ["-G", "Ninja"]
        )
        run(
            "cmake", "-S", str(source), "-B", str(build_dir), *generator_args,
            "-DCMAKE_BUILD_TYPE=Release", "-DBUILD_SHARED_LIBS=OFF",
            "-DLLAMA_CURL=OFF", "-DLLAMA_BUILD_COMMON=ON", "-DLLAMA_BUILD_SERVER=ON",
            "-DLLAMA_BUILD_EXAMPLES=ON", "-DLLAMA_BUILD_TESTS=OFF",
            "-DGGML_NATIVE=OFF", "-DGGML_OPENMP=OFF", "-DGGML_METAL=OFF",
        )
        output_bin = build_dir / "bin"
        build_config = []
        if arm64_clangcl:
            cache = (build_dir / "CMakeCache.txt").read_text(encoding="utf-8")
            toolset = next((line.split("=", 1)[1] for line in cache.splitlines()
                            if line.startswith("CMAKE_GENERATOR_TOOLSET:INTERNAL=")), "")
            if toolset.split(",")[0] != "ClangCL":
                raise RuntimeError("ARM64 runtime must be configured with ClangCL")
            output_bin /= "Release"
            build_config = ["--config", "Release"]
        run("cmake", "--build", str(build_dir), *build_config,
            "--target", "llama-server", "--parallel", str(jobs))
        shutil.copy2(output_bin / SERVER, stage / SERVER)
        shutil.copy2(source / "LICENSE", stage / "llama.cpp-LICENSE")
        (stage / "SOURCE.json").write_text(json.dumps({
            "llama_cpp_repository": SOURCE, "llama_cpp_commit": COMMIT,
            "llama_server_sha256": sha256(stage / SERVER),
            "worker_wrapper_sha256": sha256(Path(__file__).with_name("worker_entry.inc")),
            "model_url": MODEL_URL, "model_sha256": MODEL_SHA,
            "model_license": "CC-BY-SA-4.0", "cpu_only": True,
            "windows_arm64_clangcl": arm64_clangcl,
            "windows_arm64_neon_typedef_fix": arm64_clangcl,
        }, indent=2) + "\n", encoding="utf-8")
        smoke(stage)
        stage.rename(output)


def smoke(runtime: Path) -> None:
    model = runtime / "models" / MODEL_NAME
    if sha256(model) != MODEL_SHA:
        raise ValueError("Model SHA-256 mismatch")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    if sys.platform == "darwin" or sys.platform.startswith("linux"):
        invalid_lifetime = subprocess.run(
            [str(runtime / SERVER), "--mozkey-zenz-dual-liveness-v1"],
            capture_output=True, timeout=5,
        )
        if invalid_lifetime.returncode != 73:
            raise RuntimeError("Worker did not reject missing guard pipes")
    key = secrets.token_hex(32)
    env = {k: v for k, v in os.environ.items()
           if not k.upper().startswith(("LLAMA_", "GGML_"))}
    http = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    url = f"http://127.0.0.1:{port}/completion"
    args = [str(runtime / SERVER), "-m", str(model), "-c", "256", "-t", "4",
            "--parallel", "1", "--no-webui", "--host", "127.0.0.1",
            "--port", str(port), "--api-key", key]
    with tempfile.TemporaryFile() as log:
        proc = subprocess.Popen(args, env=env, stdout=log, stderr=log)
        try:
            health = f"http://127.0.0.1:{port}/health"
            deadline = time.monotonic() + 45
            while True:
                if proc.poll() is not None or time.monotonic() >= deadline:
                    raise RuntimeError("llama-server did not become ready")
                try:
                    with http.open(health, timeout=2) as res:
                        if res.status == 200:
                            break
                except (OSError, urllib.error.URLError):
                    pass
                time.sleep(0.2)
            for index, (kana, expected) in enumerate(PROBES):
                payload = json.dumps({
                    "prompt": "\uee02\uee00" + kana + "\uee01",
                    "n_predict": 24, "temperature": 0, "top_k": 1, "top_p": 1,
                    "stream": False, "cache_prompt": True,
                    "stop": [chr(0xEE00 + i) for i in range(16)] + ["\n", "\r"],
                }).encode()
                request = urllib.request.Request(
                    url, payload, {"Content-Type": "application/json"})
                if index == 0:
                    try:
                        with http.open(request, timeout=5):
                            raise RuntimeError("Unauthenticated completion accepted")
                    except urllib.error.HTTPError as exc:
                        if exc.code not in (401, 403):
                            raise
                request.add_header("Authorization", "Bearer " + key)
                with http.open(request, timeout=15) as res:
                    output = json.load(res)["content"].strip()
                if not output or any(0xEE00 <= ord(ch) <= 0xEE0F for ch in output):
                    raise ValueError(f"Invalid correction response: {output!r}")
                if expected is not None and output != expected:
                    raise ValueError(f"Known correction changed: {output!r} != {expected!r}")
                print(json.dumps({"kana": kana, "output": output, "expected": expected},
                                 ensure_ascii=True))
        except Exception:
            log.seek(0)
            print(log.read().decode("utf-8", errors="replace")[-6000:].replace(key, "[redacted]"))
            raise
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["build", "smoke"])
    parser.add_argument("directory", type=Path)
    parser.add_argument("--model", type=Path, help="Use a local copy, still checked by SHA-256")
    parser.add_argument("--jobs", type=int, default=min(4, os.cpu_count() or 1))
    parser.add_argument("--windows-arm64-clangcl", action="store_true")
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    path = args.directory.resolve()
    if args.command == "build":
        build(path, args.model, args.jobs, args.windows_arm64_clangcl)
    else:
        smoke(path)


if __name__ == "__main__":
    main()
