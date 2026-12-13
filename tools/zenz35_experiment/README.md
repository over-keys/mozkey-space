# Zenz v3.5 comparison branch

This is an opt-in experiment, not a public release. The default keeps
the original v3.2 scorer and the Windows/macOS release locks unchanged.
The experimental scorer changes only the model filename and llama-server
startup options. Space/Enter deadlines, Mozc fallback, numeric slash, and
settings remain unchanged in IME source.

## Build the isolated runtime

Use Python 3.11+, Git, CMake, Ninja and a native C++ compiler. On Windows,
use the appropriate Visual Studio developer prompt. On any OS, choose a
new scratch directory, never the installed IME's runtime directory:

```sh
python tools/zenz35_experiment/runtime.py build /absolute/path/to/zenz35-runtime
```

The script fetches the exact HC4 llama.cpp commit from azooKey PR #1 and checks
the GGUF file's SHA-256 before use. It emits a CPU-only runtime with a local
authenticated completion smoke test. It carries Mozkey's two-pipe worker
lifetime contract on macOS and Linux. It does not install, upload, or publish
the model or binary. No production pins or checks are disabled.

For scorer-level experiments, build the matching experimental scorer from
`src` with Bazel, adding the usual platform toolchain/configuration flags:

```sh
bazelisk build -c opt --define=mozkey_zenz_experiment=v35 //zenz_scorer:mozc_zenz_scorer
```

On macOS/Linux also build `//zenz_scorer:mozc_zenz_guard`. Copy the scorer
and, on POSIX, the guard to the scratch runtime beside `llama-server`.
The Windows scorer and server have the `.exe` extension. The scorer expects
`models/zenz-v3.5-xsmall-Q8_0.gguf` and does not silently use an older model.
On Linux use a private 0700 `XDG_RUNTIME_DIR` for an isolated socket. On
macOS/Windows the unmodified scorer endpoint can conflict with an installed
IME scorer: only run it in an isolated account or test VM, not alongside
your active scorer. The installers below are not side-by-side packages.

## Win/Mac test installers

The experiment branch has separate Windows x64/ARM64 and macOS Universal
Actions jobs. Use only artifacts from successful jobs on this exact branch,
not intermediate build inputs. The MSI requires a clean Windows test
environment: it uses the same product/service identity as the stable IME.
The macOS PKG uses the same installation path and replaces an installed
Mozkey; use a disposable test Mac/VM or have the stable 1.2.1 PKG ready
before trying it. The MSI is unsigned and the PKG is not notarized.

These are supervised test artifacts, with no push to main, release entry
or change to normal release build inputs.

## Adoption checks

Compare conversion results and cold/warm/resumed Space-to-Enter latency
against the shipped v3.2-small Q5_K_M. Verify native Windows x64/ARM64 and
macOS, retained zero-delay configuration, deadline/once-only Mozc fallback,
Undo and numeric slash before considering any release. The smoke inputs are
not a quality benchmark; they only exercise the model/server protocol.
The new model card declares CC BY-SA 4.0; the forked llama.cpp is MIT.
Review distribution notices and provenance separately before packaging.
