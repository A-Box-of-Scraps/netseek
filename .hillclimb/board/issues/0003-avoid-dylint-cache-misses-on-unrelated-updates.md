# Avoid Dylint cache misses on unrelated updates

- Status: resolved
- Tags: ci, dylint

## Problem

The cache script hashes all mise tools and workspace dependencies. At `ce1d1e6`, the digest starts with `f18dd67b3ffa`.
Changing only Ruff from 0.17.8 to 0.17.9 gives `39d3559c5676`; changing only anyhow from 1 to 2 gives `ccbd9010488b`.
Neither update should force CI to rebuild the Dylint driver and lint libraries.

## Goal

Reuse compiled Dylint artifacts across unrelated updates while invalidating them when their build inputs change.

## Acceptance criteria

- Hash only the `cargo-dylint` and `dylint-link` entries under `tools` and the complete `workspace.metadata.dylint`
  section, including the abos-rs Git revision.
- Keep runner OS, architecture, `LINT_TOOLCHAIN`, `.cargo/config.toml` and `rust-toolchain.toml` in the workflow key.
- A second CI run on the same ref restores the saved Dylint cache.

## Verification

1. In disposable copies of both manifests, run `python3 scripts/dylint_cache_key.py` before and after each isolated
   edit. Ruff and application dependency edits must preserve the digest. Changing either Dylint tool or the lint
   revision must change it.
2. Compare the full workflow keys with different lint nightlies. They must differ even with identical manifests.
3. Run `mise run check`. Run CI twice on the same ref and inspect the Dylint cache save and restore logs.

## Constraints

Netseek consumes abos-rs lints from Git. There is no local lint source tree to hash. Keep `nightly-2026-11-20`,
confirmed against the pinned revision below. Recheck `lints/rust-toolchain.toml` whenever the revision changes.

## References

- [Cache script](../../../scripts/dylint_cache_key.py) and [workflow key](../../../.github/workflows/CI.yml)
- [Workspace manifest](../../../Cargo.toml) and [mise tools](../../../mise.toml)
- [Pinned lint toolchain](https://github.com/A-Box-of-Scraps/abos-rs/blob/b125ca4385b9607d9f5196bff545ec02db42ef72/lints/rust-toolchain.toml)

## Resolution

Commit `2b956fb` limits the manifest digest to the two Dylint tool entries and `workspace.metadata.dylint`. Both CI runs
passed on that commit on `main`. The [first run](https://github.com/A-Box-of-Scraps/netseek/actions/runs/52084171000)
saved the new Dylint cache. The [second run](https://github.com/A-Box-of-Scraps/netseek/actions/runs/52084426609)
reported an exact hit on the primary key and restored the cache successfully.

## Log

### 2026-12-27

- Narrowed the digest to both Dylint tool entries and the complete lint metadata. Added `mise run test:dylint-cache` to
  the project checks. The regression test failed on the original script when only Ruff changed, then passed with the new
  input selection.
- In copies of the workspace manifests, changing Ruff, Python or anyhow individually preserved `7eecc63c08c1`. Updating
  cargo-dylint, dylint-link or the abos-rs revision instead gave `a26977aba4ff`, `720760b8f698` and `d474af87079f`
  respectively. Changing tool matching or the lint pattern also changed the digest.
- The workflow key is unchanged in structure. Substituting `nightly-2026-11-21` for `nightly-2026-11-20` changed the
  full key with identical manifests. The Hillclimb gate passed, including `mise run check`.
