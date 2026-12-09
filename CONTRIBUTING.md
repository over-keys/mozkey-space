# Contributing Guide

## Before you begin

### Sign our Contributor License Agreement

Contributions to this project must be accompanied by a
[Contributor License Agreement](https://cla.developers.google.com/about) (CLA).
You (or your employer) retain the copyright to your contribution; this simply
gives us permission to use and redistribute your contributions as part of the
project.

If you or your current employer have already signed the Google CLA (even if it
was for a different project), you probably don't need to do it again.

Visit <https://cla.developers.google.com/> to see your current agreements or to
sign a new one.

## Coding style guide

The Mozc project follows Google Style Guide. Your PR is also requested to follow
the style guide.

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
