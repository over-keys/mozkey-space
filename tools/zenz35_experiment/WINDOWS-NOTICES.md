# mozkey-space experimental Windows Zenz runtime notices

## Miwa-Keita: Zenz v3.5-xsmall GGUF

- Author: Miwa-Keita.
- Source: [Miwa-Keita/zenz-v3.5-xsmall-gguf](https://huggingface.co/Miwa-Keita/zenz-v3.5-xsmall-gguf).
- Model file: `ggml-model-Q8_0.gguf` at commit `3f1dd14ab8e172e9be09ed02b9772678b9b5705a`.
- [Pinned model card, attribution and metadata](https://huggingface.co/Miwa-Keita/zenz-v3.5-xsmall-gguf/blob/3f1dd14ab8e172e9be09ed02b9772678b9b5705a/README.md).
- SHA-256: `47267b1158ef284d6b1229afd96c66ac6e1c520c41f73219792c49c9381df64b`.
- The model is distributed under [Creative Commons Attribution-ShareAlike 4.0 International](https://creativecommons.org/licenses/by-sa/4.0/legalcode.en), as declared in the source card. The packaged model bytes are unmodified; only the installed filename is changed to `zenz-v3.5-xsmall-Q8_0.gguf`.

## llama.cpp / ggml

- Source: [azooKey/llama.cpp](https://github.com/azooKey/llama.cpp/tree/1d50055985c521dde0d784f042b8fbc5fcd6958e) (HC4 support; upstream ggml/llama.cpp).
- The candidate is compiled CPU-only with the repository's experimental worker-entry wrapper. On Windows the wrapper forwards to the original server entrypoint. The exact upstream MIT license is included alongside this notice as `llama.cpp-MIT.txt`.
- The scorer starts a loopback-only authenticated inference process. This experiment is not a public release or a drop-in side-by-side installation.
