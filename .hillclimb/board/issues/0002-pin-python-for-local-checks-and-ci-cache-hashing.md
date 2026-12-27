# Pin Python for local checks and CI cache hashing

- Status: resolved
- Tags: ci, python

## Problem

The CI job hashes Dylint inputs before installing mise, so the runner image selects the Python interpreter. Locally,
`mise exec -- python3 --version` reports 3.15.3, but the `3.15` selector allows fresh installations to use another
patch.

## Goal

Use the same Python patch for local checks, CI checks and the Dylint cache-key script.

## Acceptance criteria

- `mise.toml` pins Python to `3.15.3`.
- CI installs and caches mise tools before hashing Dylint inputs. The hash step writes only the digest to the `digest`
  output.
- The project checks pass with the pinned interpreter.

## Verification

1. Run `mise exec -- python3 --version` and confirm `Python 3.15.3`.
2. Run the workflow's hash step after mise setup. Confirm `GITHUB_OUTPUT` contains a single `digest` entry with 64
   hexadecimal characters.
3. Run `mise run check`.

## References

- [CI workflow](../../../.github/workflows/CI.yml) and [mise tools](../../../mise.toml)
- [abos-rs CI step order](https://github.com/A-Box-of-Scraps/abos-rs/blob/f7c45dd54ad2fe82b97cd0ff1bd49f55d0d957fb/.github/workflows/CI.yml)

## Resolution

Pinned Python to 3.15.3 and moved the existing mise setup ahead of the Dylint hash step. Verified the version separately
so the workflow does not log it.

With only `/usr/bin:/bin` on the initial path, system Python reported 3.14.10 and mise selected 3.15.3. The workflow's
hash block ran silently under mise and wrote only `digest=` followed by the script's 64 hexadecimal characters and a
newline. Actionlint with ShellCheck and the Hillclimb gate (including `mise run check`) passed.
