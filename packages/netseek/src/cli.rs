use crate::ddg::Client;
use crate::output;
use crate::search::{Batch, Mode, Request, Safe, Since};
use anyhow::{Result, bail, ensure};
use clap::{Parser, Subcommand, value_parser};
use std::io::Write;
use std::num::NonZeroU32;

#[allow(
	unknown_lints,
	explicit_binding_types,
	reason = "clap derive generates these bindings"
)]
mod args {
	use super::{NonZeroU32, Parser, Safe, Since, Subcommand, region, value_parser};
	use crate::output::Format;
	use clap::ArgAction;
	use clap::builder::{BoolValueParser, TypedValueParser};

	const MAX_LIMIT: i64 = 100;
	#[derive(Parser)]
	#[command(version, about, arg_required_else_help = true)]
	pub struct Cli {
		/// Website search query (quote multiple words).
		pub(super) query: Option<String>,
		#[command(subcommand)]
		pub(super) mode: Option<Command>,
		/// Search using noai.duckduckgo.com.
		#[arg(long, global = true)]
		pub(super) no_ai: bool,
		/// Print a JSON object with results and next_url.
		#[arg(
			long = "json",
			global = true,
			action = ArgAction::SetTrue,
			value_parser = BoolValueParser::new().map(|json| if json { Format::Json } else { Format::Text })
		)]
		pub(super) format: Format,
		/// Direct upstream page (website search supports only page 1).
		#[arg(long, global = true, default_value = "1")]
		pub(super) page: NonZeroU32,
		/// Skip this many results within the selected batch.
		#[arg(long, global = true, default_value = "0")]
		pub(super) offset: usize,
		/// Maximum records to print from this batch.
		#[arg(long, global = true, default_value = "10", value_parser = value_parser!(u8).range(1..=MAX_LIMIT))]
		pub(super) limit: u8,
		/// Restrict by recency (year is for websites only).
		#[arg(long, global = true)]
		pub(super) since: Option<Since>,
		/// DuckDuckGo region code, such as us-en or de-de.
		#[arg(long, global = true, value_parser = region)]
		pub(super) region: Option<String>,
		/// Set the safe-search level (default: provider setting).
		#[arg(long, global = true)]
		pub(super) safe: Option<Safe>,
	}

	#[derive(Subcommand)]
	pub(super) enum Command {
		/// Search for news articles.
		News { query: String },
		/// Search for videos.
		Videos { query: String },
	}
}
pub use args::Cli;
use args::Command;

impl Cli {
	pub fn client(&self) -> Result<Client> {
		if self.no_ai {
			Client::with_endpoints("https://noai.duckduckgo.com/html/", "https://noai.duckduckgo.com/")
		} else {
			Client::duckduckgo()
		}
	}

	pub fn run(self, client: &Client, writer: impl Write) -> Result<()> {
		let (mode, query): (Mode, String) = match (self.mode, self.query) {
			(None, Some(query)) => (Mode::Web, query),
			(Some(Command::News { query }), None) => (Mode::News, query),
			(Some(Command::Videos { query }), None) => (Mode::Videos, query),
			_ => bail!("expected one search query; see --help"),
		};
		ensure!(!query.trim().is_empty(), "query cannot be blank");
		if mode == Mode::Web {
			ensure!(
				self.page.get() == 1,
				"website search does not support direct page jumps"
			);
		} else {
			ensure!(
				self.since != Some(Since::Year),
				"--since year is supported only for websites"
			);
		}
		let request = Request {
			mode,
			query,
			page: self.page,
			region: self.region,
			safe: self.safe,
			since: self.since,
		};
		let mut batch: Batch = client.search(&request)?;
		batch.results = batch
			.results
			.into_iter()
			.skip(self.offset)
			.take(self.limit.into())
			.collect();
		output::write(writer, &batch, self.format)
	}
}

// Region codes listed by DuckDuckGo's URL settings and HTML region selector.
fn region(value: &str) -> Result<String, String> {
	const CODES: &[&str] = &[
		"ar-es", "au-en", "at-de", "be-fr", "be-nl", "br-pt", "bg-bg", "ca-en", "ca-fr", "ct-ca", "cl-es", "cn-zh",
		"co-es", "hr-hr", "cz-cs", "dk-da", "ee-et", "fi-fi", "fr-fr", "de-de", "gr-el", "hk-tzh", "hu-hu", "is-is",
		"in-en", "id-id", "id-en", "ie-en", "il-en", "il-he", "it-it", "jp-jp", "kr-kr", "lv-lv", "lt-lt", "xl-es",
		"my-en", "my-ms", "mx-es", "nl-nl", "nz-en", "no-no", "pk-en", "pe-es", "ph-en", "ph-tl", "pl-pl", "pt-pt",
		"ro-ro", "ru-ru", "xa-ar", "sg-en", "sk-sk", "sl-sl", "za-en", "es-ca", "es-es", "se-sv", "ch-de", "ch-fr",
		"ch-it", "tw-tzh", "th-en", "tr-tr", "us-en", "us-es", "ue-es", "ua-uk", "uk-en", "ve-es", "vn-en", "vn-vi",
		"wt-wt",
	];
	if CODES.contains(&value) {
		Ok(value.to_owned())
	} else {
		Err(format!("unknown DuckDuckGo region: {value}"))
	}
}
