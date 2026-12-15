# netseek architecture

## Overview

The [netseek crate](../../packages/netseek) builds a CLI and exposes `Cli` and `Client` from its library.
[main.rs](../../packages/netseek/src/main.rs) parses arguments, builds a client and gives `Cli::run` a locked stdout
writer. Tests can pass a client pointed at a local server and a byte buffer instead.

## Structure

Paths below are relative to [packages/netseek/src](../../packages/netseek/src).

- `cli.rs` defines the command line, chooses endpoints and rejects unsupported combinations before searching. It builds
  a `Request`, calls `Client::search`, then applies the offset and limit to the returned `Batch`.
- `search.rs` defines requests, filter values and the result schema. A `Record` has common fields plus mode-specific
  `Metadata`, flattened into the same JSON object.
- `ddg/mod.rs` owns the HTTP client, routes requests by search mode and checks response status and challenge payloads.
- `output.rs` writes the whole batch as JSON or just the records as labeled text. Text output collapses whitespace and
  strips control characters from provider strings.

## Interactions

**Web:** [web.rs](../../packages/netseek/src/ddg/web.rs) posts a form, checks the selected region and time filter when
requested, skips ads and unwraps DuckDuckGo redirect links. An empty page needs a recognized no-results marker.

**News and videos:** The client first loads a search page for a query token.
[media.rs](../../packages/netseek/src/ddg/media.rs) uses it to request a JSON page. The `MediaRow` implementations in
`news.rs` and `videos.rs` supply the endpoint, page stride, time filter and conversion to a record. The shared code
checks the response, applies the requested date cutoff and retains only same-origin continuation links.

## Invariants

- A provider error is not an empty batch. A usable HTTP 202 response and a challenge can have the same status code.
- Slicing can leave zero records and a valid `next_url`. The client does not follow that link.

[Search tests](../../packages/netseek/tests/search.rs) exercise these cases through a
[local HTTP server](../../packages/netseek/tests/support/mod.rs) that records requests and supplies controlled replies.
[CLI tests](../../packages/netseek/tests/cli.rs) exercise the executable. The
[provider tests](../../packages/netseek/tests/ddg) are compiled into their corresponding modules. These checks do not
establish that the live provider still matches the fixtures.
