# Migrate from Dependabot to Renovate

- Status: resolved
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

## Resolution

Commit `132f387` replaced Dependabot version updates with Renovate and retained the Monday schedule. GitHub
vulnerability alerts remain enabled. No Dependabot PRs were open at verification. The onboarding report and local checks
below document coverage and known gaps.

Renovate PRs #8 through #17 landed on `main`. They updated mise tools, including cargo-nextest and the `aqua:`-prefixed
cargo-llvm-cov, both dprint plugins and `Cargo.lock`. [PR #16](https://github.com/A-Box-of-Scraps/netseek/pull/16)
updated both Dylint tools together, preserved their `cargo:` prefixes and passed the existing CI `check` job. The
maintainer confirmed the merged updates work.

## Log

### 2026-12-15

- Prepared the [Renovate configuration](../../../.github/renovate.json) and removal of Dependabot version updates on the
  issue branch. Do not merge until the Renovate GitHub App has access to this repository and its onboarding report
  confirms coverage. Leave the existing Dependabot schedule on `main` until then.
- Renovate 45.38.0 passed `renovate-config-validator --strict`. Compared `renovate --platform=local --dry-run=extract`
  with the manifests: 11 workspace crates and their lock entries, eight external action references across two workflows,
  all 12 mise tool names and versions, the Rust channel, and four Hillclimb requirements with `uv.lock`. The two dprint
  npm plugins required a custom matcher. The CI nightly date and Dylint metadata Git revision were not detected.
- The local lookup proposed both Dylint tools at 6.6.0 and updates for both dprint plugins. Tested Renovate's edits in a
  disposable copy: only the target versions changed, including for backend-prefixed tools and Linux-only `mold`.
  Verified the `cargo-nextest-` tag prefix against upstream.
- The unauthenticated local lookup skipped GitHub dependencies and hit a rate limit looking up Python. Checked the
  current upstream action and tool tags separately.
- Confirmed the Renovate GitHub App is installed for all repositories in the organization. GitHub's separate
  vulnerability alerts are now enabled on netseek.
- [Onboarding PR #6](https://github.com/A-Box-of-Scraps/netseek/pull/6) confirms that the hosted app detects both Cargo
  manifests, both workflows, mise, Hillclimb's Python manifest and the Rust toolchain. It previews seven mise updates,
  including cargo-llvm-cov, Ruff and uv. The default configuration does not detect the dprint plugins, proposes separate
  Dylint updates and schedules updates at any time. Use the project configuration instead of merging the default
  alongside it. Verify the first live update PR and CI after switching over.
