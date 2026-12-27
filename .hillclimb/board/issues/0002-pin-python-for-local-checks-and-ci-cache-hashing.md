# Pin Python for local checks and CI cache hashing

- Status: open
- Tags: ci, python

## Problem

The CI job hashes Dylint inputs before installing mise, so the runner image selects the Python interpreter. Locally,
`mise exec -- python3 --version` reports 3.15.3, but the `3.15` selector allows fresh installations to use another
patch.

## Goal

Use the same Python patch for local checks, CI checks and the Dylint cache-key script.

## Acceptance criteria

- `mise.toml` pins Python to `3.15.3`.
- CI installs and caches mise tools before hashing Dylint inputs. The hash step reports the interpreter version and
  still writes just the digest to the `digest` output.
- The project checks pass with the pinned interpreter.

## Verification

1. Run `mise exec -- python3 --version` and confirm `Python 3.15.3`.
2. Run the workflow's hash step after mise setup. Confirm the same version in the log and a single 64-character
   hexadecimal digest in `GITHUB_OUTPUT`. Check the version in the next GitHub Actions run.
3. Run `mise run check`.

## References

- [CI workflow](../../../.github/workflows/CI.yml) and [mise tools](../../../mise.toml)
- [abos-rs CI step order](https://github.com/A-Box-of-Scraps/abos-rs/blob/f7c45dd54ad2fe82b97cd0ff1bd49f55d0d957fb/.github/workflows/CI.yml)
