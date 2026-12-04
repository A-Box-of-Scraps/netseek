# netseek

[![GitHub repository](https://img.shields.io/badge/GitHub-netseek-BC602B?style=for-the-badge&labelColor=555555&logo=github)](https://github.com/A-Box-of-Scraps/netseek)
[![crates.io version](https://img.shields.io/crates/v/netseek?style=for-the-badge&labelColor=555555&logo=rust&color=387098&label=crates.io)](https://crates.io/crates/netseek)
[![MIT license](https://img.shields.io/badge/license-MIT-55AAFF?style=for-the-badge&labelColor=555555&logo=spdx)](https://github.com/A-Box-of-Scraps/netseek/blob/HEAD/LICENSE)
[![CI status](https://img.shields.io/github/actions/workflow/status/A-Box-of-Scraps/netseek/CI.yml?style=for-the-badge&labelColor=555555&logo=githubactions&label=CI)](https://github.com/A-Box-of-Scraps/netseek/actions/workflows/CI.yml)

netseek is a lightweight, agent-first web search CLI.

## Installation

To install netseek, run the following command:

```bash
cargo install netseek@1.1.1
# or from the project root:
# mise run install
# or
# cargo install --locked --path packages/netseek
```

> Make sure `$HOME/.cargo/bin` is in your `PATH`.

## Usage

Pass a query to search websites, or use `news` or `videos` to search for articles or videos. Quote queries that contain
multiple words.

```text
netseek [OPTIONS] <QUERY>
netseek news [OPTIONS] <QUERY>
netseek videos [OPTIONS] <QUERY>
```

| Option              | Description                                                                                   |
| ------------------- | --------------------------------------------------------------------------------------------- |
| `--no-ai`           | Search using `noai.duckduckgo.com`.                                                           |
| `--json`            | Print a JSON object with `results` and `next_url`.                                            |
| `--page <PAGE>`     | Select a results page (default: 1). Website searches support only page 1.                     |
| `--offset <OFFSET>` | Skip results within the selected batch (default: 0).                                          |
| `--limit <LIMIT>`   | Maximum number of results to print from the batch (default: 10).                              |
| `--since <SINCE>`   | Restrict results to the past `day`, `week`, or `month`. Website searches also support `year`. |
| `--region <REGION>` | Use a DuckDuckGo region code, such as `us-en` or `de-de`.                                     |
| `--safe <SAFE>`     | Set safe search to `strict`, `moderate`, or `off` (default: provider setting).                |
| `-h`, `--help`      | Show help for netseek or the selected subcommand.                                             |
| `-V`, `--version`   | Print the netseek version.                                                                    |

## Examples

```bash
# Find up to five websites about bike repair.
netseek --limit 5 "bike repair guide"

# Save this week's offshore wind news as JSON.
netseek news --since week --json "offshore wind" > news.json

# Find sourdough starter videos using the US English region.
netseek videos --region us-en "sourdough starter"
```

## Changelog

All notable changes to this crate are documented
[HERE](https://github.com/a-box-of-scraps/netseek/blob/HEAD/packages/netseek/CHANGELOG.md)!

## License

Licensed under the [MIT License](https://github.com/a-box-of-scraps/netseek/blob/HEAD/packages/netseek/LICENSE) by A Box
of Scraps.
