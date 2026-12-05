use super::{Client, read_response};
use crate::search::{Batch, Metadata, Record, Request};
use anyhow::{Context, Result, ensure};
use scraper::{ElementRef, Html, Selector};
use std::sync::LazyLock;
use ureq::{Body, http::Response};
use url::Url;

fn selector(css: &str) -> Selector {
	Selector::parse(css).expect("valid result selector")
}

impl Client {
	pub(super) fn web(&self, request: &Request) -> Result<Batch> {
		let mut form: Vec<(&str, &str)> = vec![("q", &request.query)];
		if let Some(region) = &request.region {
			form.push(("kl", region));
		}
		if let Some(safe) = request.safe {
			form.push(("kp", safe.code()));
		}
		if let Some(since) = request.since {
			form.push(("df", since.code()));
		}
		let response: Response<Body> = self
			.agent
			.post(self.web.as_str())
			.send_form(form)
			.context("DuckDuckGo website search failed")?;
		parse(&read_response(response)?, &self.web, request)
	}
}

fn parse(html: &str, base: &Url, request: &Request) -> Result<Batch> {
	static CHALLENGE: LazyLock<Selector> = LazyLock::new(|| selector("#challenge-form"));
	static ROW: LazyLock<Selector> = LazyLock::new(|| selector(".result:not(.result--ad)"));
	static LINK: LazyLock<Selector> = LazyLock::new(|| selector(".result__a"));
	static SNIPPET: LazyLock<Selector> = LazyLock::new(|| selector(".result__snippet"));
	static EMPTY: LazyLock<Selector> = LazyLock::new(|| selector(".no-results, .result--no-result"));
	let page: Html = Html::parse_document(html);
	ensure!(
		page.select(&CHALLENGE).next().is_none(),
		"DuckDuckGo challenged the website search"
	);
	verify_filters(&page, request)?;
	let results: Vec<Record> = page
		.select(&ROW)
		.filter_map(|row| {
			let link: ElementRef<'_> = row.select(&LINK).next()?;
			Some(Record {
				title: Some(text(link)),
				url: link.attr("href").and_then(|href| destination(base, href)),
				snippet: row.select(&SNIPPET).next().map(text),
				metadata: Metadata::Web {},
			})
		})
		.collect();
	let recognized: bool = !results.is_empty() || page.select(&EMPTY).next().is_some();
	ensure!(recognized, "unrecognized DuckDuckGo website results");
	Ok(Batch {
		results,
		next_url: None,
	})
}

fn text(element: ElementRef<'_>) -> String {
	element.text().collect::<String>().trim().to_owned()
}

fn destination(base: &Url, href: &str) -> Option<String> {
	let url: Url = base.join(href).ok()?;
	let is_redirect: bool = url.path() == "/l/"
		&& matches!(
			url.host_str(),
			Some("duckduckgo.com" | "html.duckduckgo.com" | "noai.duckduckgo.com")
		);
	if is_redirect {
		return url
			.query_pairs()
			.find(|(key, _)| key == "uddg")
			.map(|(_, value)| value.into_owned());
	}
	Some(url.into())
}

fn verify_filters(page: &Html, request: &Request) -> Result<()> {
	static REGION: LazyLock<Selector> = LazyLock::new(|| selector("select[name=kl] option[selected]"));
	static TIME: LazyLock<Selector> = LazyLock::new(|| selector("select[name=df] option[selected]"));
	if let Some(region) = &request.region {
		let selected: &str = page
			.select(&REGION)
			.next()
			.and_then(|option| option.attr("value"))
			.unwrap_or("");
		let all_regions: bool = region == "wt-wt" && selected.is_empty();
		ensure!(
			all_regions || region == selected,
			"DuckDuckGo did not confirm the requested website region: {region}"
		);
	}
	if let Some(since) = request.since {
		let selected: Option<&str> = page.select(&TIME).next().and_then(|option| option.attr("value"));
		ensure!(
			selected == Some(since.code()),
			"DuckDuckGo did not confirm the requested website time filter"
		);
	}
	Ok(())
}

#[cfg(test)]
#[path = "../../tests/ddg/web.rs"]
mod tests;
