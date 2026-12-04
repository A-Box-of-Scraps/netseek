mod media;
mod news;
mod videos;
mod web;

use crate::search::{Batch, Mode, Request};
use anyhow::{Context, Result, ensure};
use regex::{Captures, Regex};
use std::sync::LazyLock;
use std::time::Duration;
use ureq::http::{Response, StatusCode};
use ureq::{Agent, Body};
use url::Url;

pub struct Client {
	agent: Agent,
	web: Url,
	origin: Url,
}

impl Client {
	pub fn duckduckgo() -> Result<Self> {
		Self::with_endpoints("https://html.duckduckgo.com/html/", "https://duckduckgo.com/")
	}

	pub fn with_endpoints(web: &str, origin: &str) -> Result<Self> {
		const TIMEOUT_SECS: u64 = 15;
		let agent: Agent = Agent::config_builder()
			.timeout_global(Some(Duration::from_secs(TIMEOUT_SECS)))
			.http_status_as_error(false)
			.user_agent(
				"Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36",
			)
			.accept("*/*")
			.build()
			.into();
		Ok(Self {
			agent,
			web: Url::parse(web)?,
			origin: Url::parse(origin)?,
		})
	}

	pub(crate) fn search(&self, request: &Request) -> Result<Batch> {
		match request.mode {
			Mode::Web => self.web(request),
			Mode::News => self.media::<news::Article>(request),
			Mode::Videos => self.media::<videos::Video>(request),
		}
	}

	fn token(&self, query: &str) -> Result<String> {
		static TOKEN: LazyLock<Regex> =
			LazyLock::new(|| Regex::new(r#"\bvqd\s*=\s*["']([A-Za-z0-9_-]+)["']"#).expect("valid query token pattern"));
		let mut url: Url = self.origin.clone();
		url.query_pairs_mut().append_pair("q", query);
		let html: String = self.get(&url).context("could not load DuckDuckGo search page")?;
		let captures: Captures<'_> = TOKEN
			.captures(&html)
			.context("DuckDuckGo search page did not supply a query token")?;
		Ok(captures[1].to_owned())
	}

	fn get(&self, url: &Url) -> Result<String> {
		let response: Response<Body> = self
			.agent
			.get(url.as_str())
			.call()
			.context("DuckDuckGo request failed")?;
		read_response(response)
	}
}

fn read_response(mut response: Response<Body>) -> Result<String> {
	let status: StatusCode = response.status();
	ensure!(status.is_success(), "DuckDuckGo returned HTTP {status}");
	let body: String = response
		.body_mut()
		.read_to_string()
		.context("could not read DuckDuckGo response")?;
	// A 202 can carry a usable search page. Identify the challenge payload, not just its status.
	if status == StatusCode::ACCEPTED {
		let challenge: bool = body.contains("challenge-form") || body.contains("\"challenge\":");
		ensure!(!challenge, "DuckDuckGo returned a challenge (HTTP 202)");
	}
	Ok(body)
}

#[cfg(test)]
#[path = "../../tests/ddg/endpoints.rs"]
mod endpoints_tests;
