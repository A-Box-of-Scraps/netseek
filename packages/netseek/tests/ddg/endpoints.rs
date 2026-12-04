use super::Client;
use crate::Cli;
use anyhow::Result;
use clap::Parser;

#[test]
fn default_search_uses_standard_endpoints() -> Result<()> {
	let client: Client = Cli::try_parse_from(["netseek", "topic"])?.client()?;
	assert_eq!(client.web.as_str(), "https://html.duckduckgo.com/html/");
	assert_eq!(client.origin.as_str(), "https://duckduckgo.com/");
	Ok(())
}

#[test]
fn no_ai_selects_alternate_endpoints_across_search_modes() -> Result<()> {
	for args in [
		&["netseek", "--no-ai", "topic"][..],
		&["netseek", "--no-ai", "news", "topic"],
		&["netseek", "videos", "topic", "--no-ai"],
	] {
		let client: Client = Cli::try_parse_from(args)?.client()?;
		assert_eq!(client.web.as_str(), "https://noai.duckduckgo.com/html/");
		assert_eq!(client.origin.as_str(), "https://noai.duckduckgo.com/");
	}
	Ok(())
}
