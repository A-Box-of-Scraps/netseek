# netseek

netseek is a lightweight, agent-first web search CLI.

## Purpose

Give an agent enough information to choose which sources to open next. One command returns a short list of web pages,
news articles or videos. A person can scan the labeled text in a terminal. A program can read the same records as JSON
without parsing a search results page.

## Boundaries

- netseek finds sources and returns links, snippets and metadata. Leave page retrieval, content extraction and answer
  synthesis to other tools.
- DuckDuckGo is the current provider, not a requirement. Other providers are in scope. Today, `--no-ai` selects
  DuckDuckGo's alternative host.
- One invocation selects one results batch. Web search supports only the first page. News and video searches can request
  a page directly. `--offset` and `--limit` slice that batch, never fetch more results.

## Principles

When goals compete, use this order:

1. **Search reliability and result correctness.** Keep requests and response parsing compatible with provider APIs.
   Distinguish a genuine empty search from a challenge or an unrecognized response. Check that filters affect the
   results the caller sees. For example, stale articles should not count toward the requested limit.
2. **Compact, agent-friendly output.** Give the caller enough information to choose a source without unnecessary text.
   Keep the JSON shape predictable: `results` is an array, `next_url` is a link or `null`, and missing values are
   `null`.
3. **Performance.** Avoid unnecessary requests and processing. Compare latency and request counts for the same query and
   options without sacrificing result quality.

## Further reading

- [Commands, options and examples](../../packages/netseek/README.md)
- [Request flow and tests](../arch/ARCH.md)
