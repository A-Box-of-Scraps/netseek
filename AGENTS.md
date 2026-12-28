# netseek

netseek is a lightweight, agent-first web search CLI.

## Project Structure

Here is an overview of the project:

```
.cargo/
.githooks/
.github/
.hillclimb/
packages/
scripts/
target/
.gitattributes
.gitignore
.jscpd.json
AGENTS.md
Cargo.lock
Cargo.toml
clippy.toml
dprint.json
LICENSE
mise.toml
README.md
ruff.toml
rust-toolchain.toml
rustfmt.toml
```

## Hillclimb

We use Hillclimb. Project knowledge and work records live in `.hillclimb/`. Use the `use-hillclimb` skill when working
on this project.

## Correctness by Construction

Design types and APIs so that invalid states are unrepresentable and invalid operations are uncallable. Prefer
compile-time guarantees over runtime checks whenever practical.

## Commits & Pull Requests

- Follow the Conventional Commits specification for commit messages.
- Pull request summaries should include the related issue(s), a brief description of the changes, and how the changes
  were tested.
