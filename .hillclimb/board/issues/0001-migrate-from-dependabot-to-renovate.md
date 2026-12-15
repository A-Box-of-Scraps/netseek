# Migrate from Dependabot to Renovate

- Status: open
- Tags: dependencies, automation

## Problem

Dependabot checks Cargo dependencies and GitHub Actions every Monday. It does not read `mise.toml`, so tools used by
both contributors and CI fall outside those checks. For example, updating `jdx/mise-action` does not update the
`cargo-nextest` or `ruff` versions that mise installs.

## Goal

Use Renovate to propose routine dependency updates for Cargo, GitHub Actions and mise without duplicate pull requests or
a gap in existing coverage.

## Acceptance criteria

- Renovate runs on this repository and checks the Cargo workspace, both GitHub Actions workflows and the tools in
  `mise.toml`. Verify the tool names and versions it detects, including the `aqua:`, `cargo:` and `pypi:` entries.
- Routine updates retain the weekly Monday schedule and go through pull requests with the existing CI checks.
- Retire Dependabot version updates once Renovate coverage is confirmed. Keep GitHub vulnerability alerts enabled.
- Record whether Renovate covers `rust-toolchain.toml`, the dprint plugins and Hillclimb's uv dependencies. Document any
  gaps or intentional exclusions rather than assuming detection from the file name.

## Verification

1. Validate the Renovate configuration and compare a dry run or onboarding report with the actual manifests. Check
   individual dependencies, not just the list of files scanned.
2. Confirm Renovate can propose a mise tool update. If all pins are current, use an older pin in a disposable copy.
   Check that the proposed diff preserves the tool's backend and platform constraints.
3. Inspect a Renovate pull request for CI results and verify that Dependabot no longer proposes the same routine
   updates. Run `mise run hillclimb:gate` on the migration.

## References

- [Dependabot configuration before migration](https://github.com/A-Box-of-Scraps/netseek/blob/a435233f3eeeffe843c6eb105a94f835fa670124/.github/dependabot.yml)
- [Tool versions and checks](../../../mise.toml)
- [Renovate mise manager](https://docs.renovatebot.com/modules/manager/mise/)
