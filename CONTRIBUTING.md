# Contributing to Mozkey

## Before you begin

### Licensing of contributions

Unless otherwise agreed in writing, by submitting an original contribution
for inclusion in Mozkey, you license that contribution under the BSD 3-Clause
License (BSD-3-Clause), as described in [LICENSE](LICENSE). You (or your
employer, where applicable) retain copyright; no copyright assignment is
required. You must have the right to submit and license the contribution.

For third-party material, identify its source and applicable license, preserve
required copyright and license notices, and ensure that the material may be
included and redistributed under its applicable terms. Do not relicense
third-party material as BSD-3-Clause merely by submitting it to Mozkey.

### Contributions to upstream Mozc

Mozkey does not require a Google Contributor License Agreement (CLA) for
contributions to Mozkey itself. Contributions submitted separately to upstream
Mozc must follow [upstream's contribution guidelines](https://github.com/google/mozc/blob/master/CONTRIBUTING.md),
including any applicable Google CLA requirements.

## Coding style guide

Mozkey follows the Google Style Guide, consistent with upstream Mozc. Please
follow it when submitting pull requests.

https://google.github.io/styleguide/

## Bringing upstream Mozkey updates into mozkey-space

Keep the fork's explicit Space conversion and its independent 0 ms Zenz
correction start delay, the default-off live/punctuation conversion options,
and the slash after a digit. In particular, preserve these Enter semantics:

- After an explicit Space and while the deferred Zenz presentation is pending,
  plain Enter commits exactly once: use a validated Zenz result received by
  the original presentation deadline, otherwise use the existing Mozc
  candidate. A late callback must not replace or commit text again.
- Enter without an explicit Space, custom key sequences, and the setting that
  shows Mozc immediately keep their existing behavior.

After resolving upstream conflicts, run the full session test target on both
platforms, including `SpaceZenzEnterCommitsOneValidatedResultOrMozc`, and the
`zenz_live_corrector_test` target. On a native Win/Mac install also check a warm
conversion, the first conversion after idle, fast subsequent typing, and
switching focus just after Enter. Do not publish upstream integrations that
regress any of the fork behaviors above.
